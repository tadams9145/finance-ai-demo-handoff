"""FastAPI entry point for the separately packaged synthetic Finance Desk."""

import re
import secrets
from collections.abc import AsyncIterator, Callable, Iterable, Mapping
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any, Literal

from eva_workflow_sdk import Client, DecisionRequest, ReleaseContract, StudioRequestError
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

from .service import Binder, Desk, require
from .session import COOKIE, SESSION_AGE, Identity, Session, Sessions
from .storage import Store
from .web import DeskBoundary, DeskError, studio_error, unavailable

_KEY = r"^[A-Za-z0-9_-]{8,80}$"
_ASSESSMENT = r"^asm_[a-f0-9]{32}$"
_TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")
type ACR = Annotated[str, Field(pattern=r"^ACR-[0-9]{1,24}$")]
type Agreement = Annotated[str, Field(pattern=r"^AGR-[0-9]{1,24}$")]
type RequestKey = Annotated[str, Field(pattern=_KEY)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class SignIn(Body):
    access_code: Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,256}$")]


class Assessment(Body):
    acr_id: ACR
    revision: Annotated[int, Field(ge=1, le=2**31 - 1)]
    agreement_id: Agreement
    request_key: RequestKey
    supersedes: Annotated[str, Field(pattern=_ASSESSMENT)] | None = None


class Decision(Body):
    packet_digest: str
    decision: Literal["approve", "reject"]
    reason: str
    request_key: RequestKey

    def to_sdk(self) -> DecisionRequest:
        try:
            return DecisionRequest(
                packet_digest=self.packet_digest,
                decision=self.decision,
                reason=self.reason,
                idempotency_key=self.request_key,
            )
        except ValidationError:
            raise DeskError(
                422, "invalid_request", "Check the packet, decision and reason."
            ) from None


class EventRequest(Body):
    limit: Annotated[int, Field(ge=1, le=100)] = 40


class ACRRecord(Body):
    acr_id: ACR
    revision: Annotated[int, Field(ge=1, le=2**31 - 1)]
    agreement_id: Agreement
    customer: Annotated[str, Field(min_length=1, max_length=120)]
    title: Annotated[str, Field(min_length=1, max_length=120)]
    source_as_of: Annotated[str, Field(min_length=1, max_length=64)]
    scenario: Annotated[str, Field(pattern=r"^(continue|return|stale_source|missing_agreement)$")]


def _token(request: Request) -> str | None:
    value = request.cookies.get(COOKIE, "")
    return value if _TOKEN.fullmatch(value) else None


def _csrf(request: Request, session: Session) -> None:
    token = request.headers.get("x-desk-csrf", "")
    if not _TOKEN.fullmatch(token) or not secrets.compare_digest(token, session.csrf):
        raise DeskError(403, "csrf_denied", "Reload the desk session before submitting a change.")


def _session_response(
    request: Request,
    session: Session,
    principal: Identity | None,
) -> JSONResponse:
    response = JSONResponse(
        {
            "authenticated": principal is not None,
            "subject": principal.subject if principal else None,
            "team": principal.team if principal else None,
            "permissions": list(principal.permissions) if principal else [],
            "csrf": session.csrf,
            "synthetic": True,
        }
    )
    response.set_cookie(
        COOKIE,
        session.token,
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https",
        max_age=SESSION_AGE,
        path="/desk",
    )
    return response


def create_app(
    *,
    client_factory: Callable[[], Client],
    bind_workflow: Binder,
    release_contract: ReleaseContract,
    queue_records: Iterable[Mapping[str, object]],
    db_path: str | Path,
    origin: str | None = None,
    adopt_release: bool = False,
    acknowledge_behavior_change: bool = False,
) -> FastAPI:
    """Create a same-origin desk with a trusted generated binder for the supplied contract."""
    contract = ReleaseContract.load(release_contract.dumps())
    release = contract.release
    if release.workflow_id != "finance-acr-review":
        raise ValueError("Bind the Finance Desk to a published ACR Finance workflow.")
    queue = tuple(ACRRecord.model_validate(dict(record)).model_dump() for record in queue_records)
    if len(queue) > 200 or len({(r["acr_id"], r["revision"]) for r in queue}) != len(queue):
        raise ValueError("Use a bounded queue with unique ACR revisions.")
    store = Store(
        db_path,
        contract,
        adopt_release=adopt_release,
        acknowledge_behavior_change=acknowledge_behavior_change,
    )
    desk = Desk(store, bind_workflow, release.workflow_id)
    sessions = Sessions(client_factory)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            sessions.close()

    app = FastAPI(
        title="Synthetic ACR Finance Review Desk",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        redirect_slashes=False,
    )
    app.add_middleware(DeskBoundary, origin=origin)

    @app.exception_handler(DeskError)
    async def desk_error(_request: Request, error: DeskError) -> JSONResponse:
        return error.response()

    @app.exception_handler(StudioRequestError)
    async def sdk_error(_request: Request, error: StudioRequestError) -> JSONResponse:
        return studio_error(error).response()

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, _error: RequestValidationError) -> JSONResponse:
        return DeskError(
            422, "invalid_request", "Check field names, types and required fields."
        ).response()

    @app.exception_handler(HTTPException)
    async def http_error(_request: Request, error: HTTPException) -> JSONResponse:
        return DeskError(
            error.status_code, "unavailable", "This desk endpoint is unavailable."
        ).response()

    @app.exception_handler(Exception)
    async def unknown_error(_request: Request, _error: Exception) -> JSONResponse:
        response = DeskError(
            500, "service_unavailable", "The local desk could not complete this request."
        ).response()
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.get("/desk/session")
    def session(request: Request) -> JSONResponse:
        with sessions.access(_token(request), create=True) as record:
            principal = None
            if record.client is not None:
                try:
                    _, principal = sessions.current(record)
                except DeskError as error:
                    if error.status not in (401, 403):
                        raise
            return _session_response(request, record, principal)

    @app.post("/desk/session/identity")
    def sign_in(request: Request, body: SignIn) -> JSONResponse:
        with sessions.access(_token(request)) as record:
            _csrf(request, record)
            principal = sessions.sign_in(record, body.access_code)
            return _session_response(request, record, principal)

    def current(
        request: Request,
        record: Session,
        permission: str = "read",
    ) -> tuple[Client, Identity]:
        if request.method != "GET":
            _csrf(request, record)
        client, principal = sessions.current(record)
        require(principal, permission)
        return client, principal

    def assessment_id(value: str) -> str:
        if not re.fullmatch(_ASSESSMENT, value):
            raise unavailable()
        return value

    @app.get("/desk/acrs")
    def acrs(request: Request) -> dict[str, Any]:
        with sessions.access(_token(request)) as record:
            current(request, record)
            return {"acrs": queue}

    @app.get("/desk/releases")
    def releases(request: Request) -> dict[str, Any]:
        with sessions.access(_token(request)) as record:
            _, principal = current(request, record)
            return store.releases(principal.team)

    @app.get("/desk/assessments")
    def assessments(request: Request) -> dict[str, Any]:
        with sessions.access(_token(request)) as record:
            client, principal = current(request, record)
            return {"assessments": desk.summaries(client, principal)}

    @app.post("/desk/assessments")
    def submit(request: Request, body: Assessment) -> dict[str, Any]:
        with sessions.access(_token(request)) as record:
            client, principal = current(request, record, "submit")
            inputs = body.model_dump(include={"acr_id", "revision", "agreement_id"})
            return desk.prepare(client, principal, body.request_key, inputs, body.supersedes)

    @app.get("/desk/assessments/{id}")
    def assessment(request: Request, id: str) -> dict[str, Any]:
        with sessions.access(_token(request)) as record:
            client, principal = current(request, record)
            return desk.view(client, principal, desk.get(principal, assessment_id(id)))

    @app.post("/desk/assessments/{id}/replay")
    def replay(request: Request, id: str) -> dict[str, Any]:
        with sessions.access(_token(request)) as record:
            client, principal = current(request, record, "submit")
            return desk.replay(client, principal, desk.get(principal, assessment_id(id)))

    @app.get("/desk/assessments/{id}/evidence")
    def evidence(request: Request, id: str) -> dict[str, Any]:
        with sessions.access(_token(request)) as record:
            client, principal = current(request, record)
            return desk.evidence(client, desk.get(principal, assessment_id(id)))

    @app.post("/desk/assessments/{id}/decisions")
    def decide(request: Request, id: str, body: Decision) -> dict[str, Any]:
        with sessions.access(_token(request)) as record:
            client, principal = current(request, record, "review")
            return desk.decide(
                client, principal, desk.get(principal, assessment_id(id)), body.to_sdk()
            )

    @app.post("/desk/assessments/{id}/consume")
    def consume(request: Request, id: str) -> dict[str, Any]:
        with sessions.access(_token(request)) as record:
            client, principal = current(request, record)

            def check_authority() -> None:
                current(request, record)

            return desk.consume(
                client, principal, desk.get(principal, assessment_id(id)), check_authority
            )

    @app.post("/desk/assessments/{id}/events")
    def events(request: Request, id: str, body: EventRequest | None = None) -> dict[str, Any]:
        with sessions.access(_token(request)) as record:
            client, principal = current(request, record)
            return desk.events(
                client,
                principal,
                desk.get(principal, assessment_id(id)),
                limit=body.limit if body else 40,
                reconcile=False,
            )

    @app.post("/desk/assessments/{id}/reconcile-events")
    def reconcile(request: Request, id: str, body: EventRequest | None = None) -> dict[str, Any]:
        with sessions.access(_token(request)) as record:
            client, principal = current(request, record)
            return desk.events(
                client,
                principal,
                desk.get(principal, assessment_id(id)),
                limit=body.limit if body else 40,
                reconcile=True,
            )

    return app
