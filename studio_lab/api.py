"""Synthetic same-origin API. Sessions are local demo credentials, not enterprise identity."""

import secrets
import threading
import time
from collections.abc import Awaitable, Callable
from typing import Annotated, Any, Literal

from eva_workflow_sdk.bundles import ConnectorPack, WorkflowBundle
from eva_workflow_sdk.event_models import EVENT_CURSOR_PATTERN, EventPage
from eva_workflow_sdk.logic_contract import FrozenLogic
from eva_workflow_sdk.models import Evidence, RunId, RunView
from eva_workflow_sdk.release_contract import ReleaseContract, ReleaseId, ReleaseRecord
from eva_workflow_sdk.reviews import DecisionRequest, ReviewRecord
from fastapi import Depends, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import Field

from . import (
    __version__,
    child_calls,
    custom_logic,
    extension_calls,
    finance,
    finance_events,
    governance,
    logic_assistance_api,
    pricing_cases,
    pricing_demo,
    reviews,
)
from .api_audit import AuditedAPI
from .api_models import (
    Capabilities,
    CatalogRecord,
    ConnectorRecord,
    DraftRecord,
    IdentityResponse,
    ImportPreviewRecord,
    IntegrationProjectResponse,
    OperationRecord,
    ReleaseSummary,
    RunSummary,
    SessionResponse,
    ValidationRecord,
    runtime_capabilities,
)
from .contracts import Denied, Name, Operation, RunRequest, Wire, Workflow, encoded, json_schema
from .finance_models import (
    CaseAssignment,
    CaseId,
    CaseList,
    CaseSnapshot,
    CaseUpdate,
    Claim,
    DownstreamAppend,
    DownstreamPage,
    DownstreamSnapshot,
    PolicyView,
    RequestIntent,
)
from .runtime import Studio
from .strict_json import BoundedBody, StrictJSONRoute
from .validation import validate


class SaveRequest(Wire):
    spec: Workflow
    revision: Annotated[int, Field(ge=0)]


class PublishRequest(Wire):
    revision: Annotated[int, Field(ge=1)]


class ImportRequest(Wire):
    document: Annotated[str, Field(min_length=2, max_length=65536)]


class FixtureSignIn(Wire):
    access_code: Annotated[str, Field(min_length=16, max_length=128)]


class Sessions:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.records: dict[str, dict[str, Any]] = {}

    def mint(self, team: str = "lab", subject: str = "anonymous") -> tuple[str, dict[str, Any]]:
        token = secrets.token_urlsafe(32)
        issued = time.monotonic()
        record = {
            "team": team,
            "subject": subject,
            "csrf": secrets.token_urlsafe(32),
            "expires": issued + 3600,
        }
        with self.lock:
            self.records = {k: v for k, v in self.records.items() if v["expires"] > issued}
            self.records[token] = record
        return token, record

    def lookup(self, token: str | None) -> dict[str, Any]:
        with self.lock:
            record = self.records.get(token or "")
        if record is None or record["expires"] <= time.monotonic():
            raise Denied(
                "session_expired",
                "The local demo session expired. Reload to start a new session.",
                401,
            )
        return record


def create_app(
    service: Studio, *, fixture_access: dict[str, tuple[str, str]] | None = None
) -> FastAPI:
    app = AuditedAPI(
        title="Workflow Studio · synthetic API",
        version=__version__,
        docs_url=None,
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.router.route_class = StrictJSONRoute
    sessions = Sessions()
    app.state.sessions = sessions

    @app.middleware("http")
    async def boundary(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        origin = request.headers.get("origin")
        if origin and origin != f"{request.url.scheme}://{request.url.netloc}":
            return JSONResponse(
                {"code": "origin_denied", "message": "Use this studio from its local address."},
                status_code=403,
            )
        try:
            response = await call_next(request)
        except Exception:
            response = JSONResponse(
                {
                    "code": "service_unavailable",
                    "message": "The local service could not complete this request. Your saved records remain available.",
                },
                status_code=500,
            )
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    app.add_middleware(BoundedBody)

    @app.exception_handler(Denied)
    async def denied(_request: Request, error: Denied) -> JSONResponse:
        body = {"code": error.code, "message": error.message}
        if isinstance(error, custom_logic.ValidationDenied):
            body.update(error.identifiers)
        return JSONResponse(body, status_code=error.status)

    @app.exception_handler(RequestValidationError)
    async def invalid(_request: Request, _error: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            {
                "code": "invalid_request",
                "message": "Check field names, value types, and required fields. Extra fields are not supported.",
            },
            status_code=422,
        )

    def principal(request: Request) -> str:
        record = sessions.lookup(request.cookies.get("studio_session"))
        token = request.headers.get("x-studio-csrf", "")
        if request.method != "GET" and (
            not token.isascii() or not secrets.compare_digest(token, record["csrf"])
        ):
            raise Denied("csrf_denied", "Reload the studio before submitting this change.", 403)
        if request.url.path == "/api/session/identity":
            return str(record["team"])
        with service.lock:
            reviews.authorize(service, record["team"], record["subject"], "read")
            if request.method != "GET" and request.url.path != "/api/session/identity":
                permission = (
                    "read"
                    if request.url.path == "/api/pricing-review/example-input"
                    else "approve_tool"
                    if request.url.path.startswith("/api/operations/")
                    and request.url.path.endswith("/approve")
                    else "activate"
                    if request.url.path.startswith("/api/releases/")
                    and request.url.path.endswith("/activate")
                    else "publish"
                    if request.url.path.endswith("/publish")
                    else "review"
                    if request.url.path.startswith("/api/reviews/")
                    else "finance_assign"
                    if request.url.path.startswith("/api/finance/")
                    and request.url.path.endswith("/assignment")
                    else "submit"
                    if request.url.path in ("/api/runs", "/api/submissions")
                    or request.url.path.startswith("/api/finance/")
                    else "author"
                )
                reviews.authorize(service, record["team"], record["subject"], permission)
        return str(record["team"])

    Team = Annotated[str, Depends(principal)]

    def subject(request: Request) -> str:
        return str(sessions.lookup(request.cookies.get("studio_session"))["subject"])

    def authorize_run_read(team: str, actor: str, run: dict[str, Any]) -> None:
        if run.get("_finance"):
            finance.authorize(service, team, actor, "read", finance.bound(run)["division"])

    def may_read_run(team: str, actor: str, run: dict[str, Any]) -> bool:
        try:
            authorize_run_read(team, actor, run)
        except Denied as error:
            if error.status != 403:
                raise
            return False
        return True

    @app.get("/api/session", response_model=SessionResponse)
    def session(request: Request) -> JSONResponse:
        token = request.cookies.get("studio_session")
        try:
            record = sessions.lookup(token)
        except Denied:
            token, record = sessions.mint()
        identity = service.get("principal", record["subject"], record["team"], required=False)
        response = JSONResponse(
            {
                "team": record["team"],
                "name": "Synthetic workspace",
                "csrf": record["csrf"],
                "mode": "offline",
                "subject": record["subject"],
                "permissions": identity["permissions"]
                if identity and identity.get("enabled")
                else [],
                "fixture_sign_in": bool(fixture_access),
            }
        )
        assert token is not None
        response.set_cookie("studio_session", token, httponly=True, samesite="strict", max_age=3600)
        return response

    @app.post("/api/session/identity", response_model=IdentityResponse)
    def fixture_sign_in(body: FixtureSignIn, request: Request, team: Team) -> JSONResponse:
        match = next(
            (
                identity
                for code, identity in (fixture_access or {}).items()
                if body.access_code.isascii() and secrets.compare_digest(code, body.access_code)
            ),
            None,
        )
        if match is None:
            raise Denied(
                "fixture_sign_in_denied",
                "Use a current local fixture access code from the server terminal.",
                403,
            )
        with service.lock:
            reviews.authorize(service, *match, "read")
            with sessions.lock:
                sessions.records.pop(request.cookies.get("studio_session", ""), None)
            token, record = sessions.mint(*match)
            response = JSONResponse(
                {"team": record["team"], "subject": record["subject"], "csrf": record["csrf"]}
            )
            response.set_cookie(
                "studio_session", token, httponly=True, samesite="strict", max_age=3600
            )
            return response

    @app.get("/api/capabilities")
    def capabilities(team: Team) -> Capabilities:
        return runtime_capabilities()

    @app.get("/api/reviews", response_model=list[ReviewRecord], response_model_exclude_unset=True)
    def review_inbox(request: Request, team: Team) -> list[dict[str, Any]]:
        with service.lock:
            actor = subject(request)
            reviews.authorize(service, team, actor, "read")
            visible = []
            for r in service.items("review", team):
                packet = r["packet"]
                if packet["workflow_id"] not in {
                    finance.WORKFLOW_ID,
                    pricing_demo.WORKFLOW_ID,
                } or may_read_run(team, actor, service.get("run", packet["run_id"], team)):
                    visible.append(reviews.record(service, team, packet["id"]))
            return visible

    @app.get(
        "/api/reviews/{review_id}", response_model=ReviewRecord, response_model_exclude_unset=True
    )
    def review_packet(review_id: str, request: Request, team: Team) -> dict[str, Any]:
        with service.lock:
            actor = subject(request)
            reviews.authorize(service, team, actor, "read")
            review = reviews.record(service, team, review_id)
            packet = review["packet"]
            if packet["workflow_id"] in {finance.WORKFLOW_ID, pricing_demo.WORKFLOW_ID}:
                authorize_run_read(team, actor, service.get("run", packet["run_id"], team))
            return review

    @app.post(
        "/api/reviews/{review_id}/decisions",
        response_model=ReviewRecord,
        response_model_exclude_unset=True,
    )
    def review_decision(
        review_id: str, body: DecisionRequest, request: Request, team: Team
    ) -> dict[str, Any]:
        actor = sessions.lookup(request.cookies.get("studio_session"))
        return reviews.decide(service, team, actor["subject"], review_id, body)

    @app.get("/api/pricing-review/blueprint", response_model=pricing_demo.PricingBlueprint)
    def pricing_blueprint(team: Team) -> dict[str, Any]:
        return {"workflow": pricing_demo.workflow(), "cases": pricing_demo.example_cases()}

    @app.post("/api/pricing-review/example-input", response_model=pricing_demo.PricingInput)
    def pricing_example(body: pricing_demo.RequestExample, team: Team) -> dict[str, Any]:
        return pricing_demo.fresh_input(
            service.clock(), requested=body.requested, opa_status=body.opa_status
        )

    @app.get("/api/catalog", response_model=list[CatalogRecord], response_model_exclude_unset=True)
    def catalog(team: Team) -> list[dict[str, Any]]:
        records = service.items("operation", team)
        for record in records:
            op = Operation.model_validate(record["operation"])
            record["request_schema"] = json_schema(op.inputs)
            record["response_schema"] = json_schema(op.outputs)
            record["endpoint"] = f"POST /synthetic/operations/{op.id}"
        return records

    @app.post("/api/operations", status_code=201, response_model=OperationRecord)
    def register(body: Operation, request: Request, team: Team) -> dict[str, Any]:
        return service.register(team, body, actor=subject(request))

    @app.post("/api/operations/{operation_id}/approve", response_model=OperationRecord)
    def approve(operation_id: str, request: Request, team: Team) -> dict[str, Any]:
        return service.approve(team, operation_id, actor=subject(request))

    @app.post("/api/connectors", status_code=201, response_model=ConnectorRecord)
    def connector(body: ConnectorPack, request: Request, team: Team) -> dict[str, Any]:
        return service.register_connector(team, body, actor=subject(request))

    @app.post("/api/imports/preview", response_model=ImportPreviewRecord)
    def import_preview(body: ImportRequest, team: Team) -> dict[str, Any]:
        return service.import_preview(team, body.document)

    @app.post("/api/imports", status_code=201, response_model=DraftRecord)
    def import_workflow(body: ImportRequest, request: Request, team: Team) -> dict[str, Any]:
        return service.import_workflow(team, body.document, actor=subject(request))

    @app.get("/api/workflows/{workflow_id}/bundle", response_model=WorkflowBundle)
    def export_bundle(workflow_id: str, request: Request, team: Team) -> dict[str, Any]:
        return service.export_bundle(team, workflow_id, actor=subject(request)).model_dump()

    def visible_draft(team: str, actor: str, record: dict[str, Any]) -> bool:
        try:
            spec = Workflow.model_validate(record["spec"])
            custom_logic.workflow_access(service, team, actor, spec)
            child_calls.verify_releases(service, team, spec, author=actor)
        except Denied as error:
            if error.status != 403:
                raise
            return False
        return True

    @app.get("/api/workflows", response_model=list[DraftRecord], response_model_exclude_unset=True)
    def workflows(request: Request, team: Team) -> list[dict[str, Any]]:
        with service.lock:
            records = [
                record
                for record in service.items("draft", team)
                if visible_draft(team, subject(request), record)
            ]
            custom_logic.require_size(records, 8 * 1024 * 1024)
            return records

    @app.get("/api/workflows/{workflow_id}")
    def workflow(workflow_id: str, request: Request, team: Team) -> DraftRecord:
        with service.lock:
            record = service.get("draft", workflow_id, team)
            if not visible_draft(team, subject(request), record):
                raise Denied("unavailable", "This workflow is not available.", 404)
            return DraftRecord.model_validate(record)

    @app.put("/api/workflows/{workflow_id}", response_model=DraftRecord)
    def save(workflow_id: str, body: SaveRequest, request: Request, team: Team) -> dict[str, Any]:
        if body.spec.schema_version == 4:
            raise Denied("logic_route_required", "Save schema 4 on the logic workflow route.")
        if workflow_id != body.spec.id:
            raise Denied("workflow_mismatch", "The workflow ID must match its address.")
        return service.save(team, body.spec, body.revision, actor=subject(request))

    @app.put("/api/logic/workflows/{workflow_id}", response_model=DraftRecord)
    def save_logic_workflow(
        workflow_id: str, body: SaveRequest, request: Request, team: Team
    ) -> dict[str, Any]:
        if body.spec.schema_version != 4 or workflow_id != body.spec.id:
            raise Denied("workflow_mismatch", "Supply schema 4 and match the workflow address.")
        return service.save(team, body.spec, body.revision, actor=subject(request))

    @app.post("/api/validate", response_model=ValidationRecord)
    def validation(body: Workflow, team: Team) -> dict[str, Any]:
        if body.schema_version == 4:
            raise Denied("logic_route_required", "Validate schema 4 on the logic validation route.")
        issues = validate(body, service.catalog(team))
        return {"valid": not issues, "issues": [i.model_dump() for i in issues]}

    @app.post("/api/logic/validate", response_model=ValidationRecord)
    def logic_validation(body: Workflow, request: Request, team: Team) -> dict[str, Any]:
        if body.schema_version != 4:
            raise Denied("logic_route_required", "Supply a schema 4 workflow.")
        with service.lock:
            actor = subject(request)
            custom_logic.workflow_access(service, team, actor, body)
            child_calls.verify_releases(service, team, body, author=actor)
            extension_calls.validate_extensions(body)
            issues = validate(body, service.catalog(team))
        return {"valid": not issues, "issues": [i.model_dump() for i in issues]}

    @app.post("/api/logic/parse", response_model=custom_logic.ParsedExpression)
    def parse_logic(body: custom_logic.ParseLogic, team: Team) -> dict[str, Any]:
        try:
            expr = custom_logic.logic_engine.parse_expression(body.source, id_prefix=body.id_prefix)
        except ValueError as error:
            raise Denied("invalid_expression", str(error)) from None
        return {"expr": expr}

    @app.get(
        "/api/logic/definitions",
        response_model=list[custom_logic.LogicIndex],
        response_model_exclude_unset=True,
    )
    def logic_drafts(request: Request, team: Team) -> list[dict[str, Any]]:
        return custom_logic.drafts(service, team, subject(request))

    @app.get("/api/logic/definitions/{logic_id}", response_model=custom_logic.LogicDraftRecord)
    def logic_draft(logic_id: Name, request: Request, team: Team) -> dict[str, Any]:
        return custom_logic.draft(service, team, subject(request), logic_id)

    @app.put("/api/logic/definitions/{logic_id}", response_model=custom_logic.LogicDraftRecord)
    def save_logic(
        logic_id: Name, body: custom_logic.SaveLogic, request: Request, team: Team
    ) -> dict[str, Any]:
        return custom_logic.save(service, team, subject(request), logic_id, body)

    @app.post("/api/logic/definitions/{logic_id}/test", response_model=custom_logic.LogicTestRecord)
    def test_logic(
        logic_id: Name, body: custom_logic.TestLogic, request: Request, team: Team
    ) -> dict[str, Any]:
        return custom_logic.test(service, team, subject(request), logic_id, body)

    @app.post("/api/logic/definitions/{logic_id}/publish", response_model=FrozenLogic)
    def publish_logic(
        logic_id: Name, body: custom_logic.PublishLogic, request: Request, team: Team
    ) -> dict[str, Any]:
        return custom_logic.publish(service, team, subject(request), logic_id, body)

    @app.get("/api/logic/definitions/{logic_id}/versions", response_model=list[FrozenLogic])
    def logic_versions(logic_id: Name, request: Request, team: Team) -> list[dict[str, Any]]:
        return custom_logic.versions(service, team, subject(request), logic_id)

    @app.get("/api/logic/definitions/{logic_id}/versions/{version}", response_model=FrozenLogic)
    def logic_version(logic_id: Name, version: int, request: Request, team: Team) -> dict[str, Any]:
        return custom_logic.version(service, team, subject(request), logic_id, version)

    @app.get(
        "/api/logic/definitions/{logic_id}/usage",
        response_model=list[custom_logic.LogicUsage],
        response_model_exclude_unset=True,
    )
    def logic_usage(logic_id: Name, request: Request, team: Team) -> list[dict[str, Any]]:
        return custom_logic.usage(service, team, subject(request), logic_id)

    @app.post("/api/logic/import/preview", response_model=ImportPreviewRecord)
    def logic_import_preview(
        body: custom_logic.LogicImport, request: Request, team: Team
    ) -> dict[str, Any]:
        custom_logic.require_size(body.document, 8 * 1024 * 1024)
        return service.import_preview(
            team, encoded(body.document), logic=True, actor=subject(request)
        )

    @app.post("/api/logic/import", status_code=201, response_model=DraftRecord)
    def logic_import(
        body: custom_logic.LogicImport, request: Request, team: Team
    ) -> dict[str, Any]:
        custom_logic.require_size(body.document, 8 * 1024 * 1024)
        return service.import_workflow(
            team,
            encoded(body.document),
            logic=True,
            actor=subject(request),
        )

    @app.get(
        "/api/logic/workflows/{workflow_id}/qualify", response_model=custom_logic.ImportComparisons
    )
    def compare_logic_import(workflow_id: Name, request: Request, team: Team) -> dict[str, Any]:
        return custom_logic.import_comparisons(service, team, subject(request), workflow_id)

    @app.post("/api/logic/workflows/{workflow_id}/qualify", response_model=list[FrozenLogic])
    def qualify_logic_import(
        workflow_id: Name, body: custom_logic.QualifyImport, request: Request, team: Team
    ) -> list[dict[str, Any]]:
        return custom_logic.qualify_import(service, team, subject(request), workflow_id, body)

    @app.get("/api/logic/runs/{run_id}/reconcile", response_model=extension_calls.ReconcileRecord)
    def inspect_effect(
        run_id: RunId, node_id: Name, request: Request, team: Team
    ) -> dict[str, Any]:
        return extension_calls.reconcile(
            service, team, subject(request), run_id, node_id, commit=False
        )

    @app.post("/api/logic/runs/{run_id}/reconcile", response_model=extension_calls.ReconcileRecord)
    def reconcile_effect(
        run_id: RunId, body: extension_calls.ReconcileRequest, request: Request, team: Team
    ) -> dict[str, Any]:
        return extension_calls.reconcile(
            service, team, subject(request), run_id, body.node_id, commit=True
        )

    @app.get("/api/workflows/{workflow_id}/pricing-cases", response_model=pricing_cases.CaseState)
    def pricing_case_panel(workflow_id: str, revision: int, request: Request, team: Team):
        return pricing_cases.state(service, team, subject(request), workflow_id, revision)

    @app.post(
        "/api/workflows/{workflow_id}/pricing-cases/test", response_model=pricing_cases.CaseState
    )
    def test_pricing_cases(
        workflow_id: str, body: pricing_cases.CaseRunRequest, request: Request, team: Team
    ):
        return pricing_cases.run_tests(service, team, subject(request), workflow_id, body)

    @app.post(
        "/api/workflows/{workflow_id}/pricing-cases/confirm", response_model=pricing_cases.CaseState
    )
    def confirm_pricing_summary(
        workflow_id: str, body: pricing_cases.ConfirmRequest, request: Request, team: Team
    ):
        return pricing_cases.confirm(service, team, subject(request), workflow_id, body)

    @app.get(
        "/api/releases/{release_id}/pricing-cases", response_model=pricing_cases.ReleaseEvidence
    )
    def pricing_release_evidence(release_id: ReleaseId, request: Request, team: Team):
        return pricing_cases.release_evidence(service, team, subject(request), release_id)

    @app.post("/api/workflows/{workflow_id}/publish", response_model=ReleaseRecord)
    def publish(
        workflow_id: str, body: PublishRequest, request: Request, team: Team
    ) -> JSONResponse:
        # Return the committed record exactly.
        return JSONResponse(
            service.publish(team, workflow_id, body.revision, actor=subject(request))
        )

    @app.post("/api/releases/{release_id}/activate", response_model=governance.ReleaseGovernance)
    def activate(release_id: ReleaseId, request: Request, team: Team) -> dict[str, Any]:
        return service.activate(team, release_id, actor=subject(request))

    @app.get("/api/releases/{release_id}/governance", response_model=governance.ReleaseGovernance)
    def release_governance(release_id: ReleaseId, team: Team) -> dict[str, Any]:
        return governance.state(service, team, release_id)

    @app.get("/api/releases", response_model=list[ReleaseSummary])
    def releases(team: Team) -> list[dict[str, Any]]:
        return [
            {k: v for k, v in r.items() if k != "material"} for r in service.items("release", team)
        ]

    def read_release_contract(release_id: str, request: Request, team: str) -> ReleaseContract:
        with service.lock:
            actor = sessions.lookup(request.cookies.get("studio_session"))["subject"]
            reviews.authorize(service, team, actor, "read")
            try:
                raw = service.release(team, release_id)
                spec = Workflow.model_validate(raw["material"]["spec"])
                custom_logic.workflow_access(service, team, actor, spec)
                child_calls.verify_releases(service, team, spec, author=actor)
                contract = ReleaseContract.model_validate(
                    {"schema_version": 2 if spec.schema_version == 4 else 1, "release": raw}
                )
                if contract.release.id != release_id:
                    raise ValueError("Release identity mismatch.")
            except (ValueError, TypeError, KeyError, RecursionError):
                raise Denied(
                    "release_integrity", "The published version failed its integrity check.", 409
                ) from None
            governance.require_active(service, team, release_id)
        return contract

    @app.get("/api/releases/{release_id}/contract")
    def release_contract(release_id: str, request: Request, team: Team) -> ReleaseContract:
        return read_release_contract(release_id, request, team)

    @app.get("/api/releases/{release_id}/integration")
    def release_integration(
        release_id: str,
        request: Request,
        team: Team,
        language: Literal["python", "typescript"] = "python",
    ) -> IntegrationProjectResponse:
        contract = read_release_contract(release_id, request, team)
        return IntegrationProjectResponse.model_validate(
            custom_logic.integration_project(contract, language)
        )

    @app.post(
        "/api/runs", status_code=201, response_model=RunView, response_model_exclude_unset=True
    )
    def run(body: RunRequest, request: Request, team: Team) -> dict[str, Any]:
        return service.run(
            team, body.release_id, body.inputs, body.idempotency_key, actor=subject(request)
        )

    @app.post(
        "/api/submissions",
        status_code=202,
        response_model=RunView,
        response_model_exclude_unset=True,
    )
    def submit(body: RunRequest, request: Request, team: Team) -> dict[str, Any]:
        return service.submit(
            team,
            body.release_id,
            body.inputs,
            body.idempotency_key,
            actor=sessions.lookup(request.cookies.get("studio_session"))["subject"],
        )

    @app.get("/api/runs", response_model=list[RunSummary])
    def runs(request: Request, team: Team) -> list[dict[str, Any]]:
        with service.lock:
            actor = subject(request)
            return [
                {
                    k: r[k]
                    for k in ("id", "workflow_name", "version", "status", "created_at", "reason")
                }
                for r in service.items("run", team)
                if may_read_run(team, actor, r)
            ]

    @app.get("/api/runs/{run_id}", response_model=RunView, response_model_exclude_unset=True)
    def view(run_id: str, request: Request, team: Team) -> dict[str, Any]:
        with service.lock:
            authorize_run_read(team, subject(request), service.get("run", run_id, team))
            return service.view(team, run_id)

    @app.get("/api/runs/{run_id}/children", response_model=list[child_calls.ChildRun])
    def run_children(run_id: str, request: Request, team: Team) -> list[dict[str, Any]]:
        with service.lock:
            actor = subject(request)
            reviews.authorize(service, team, actor, "read")
            run = service.get("run", run_id, team)
            authorize_run_read(team, actor, run)
            return child_calls.read_children(service, team, run)

    @app.get("/api/runs/{run_id}/events")
    def run_events(
        run_id: str,
        request: Request,
        team: Team,
        cursor: Annotated[
            str | None,
            Query(
                description="An opaque next_cursor from this run. Omit to start at retained events.",
                json_schema_extra={"pattern": EVENT_CURSOR_PATTERN},
            ),
        ] = None,
        limit: Annotated[int, Query(ge=1, le=100)] = 100,
    ) -> EventPage:
        with service.lock:
            actor = sessions.lookup(request.cookies.get("studio_session"))["subject"]
            reviews.authorize(service, team, actor, "read")
            authorize_run_read(team, actor, service.get("run", run_id, team))
            return service.events(team, run_id, cursor, limit)

    @app.get(
        "/api/runs/{run_id}/evidence/{receipt_id}",
        response_model=Evidence,
        response_model_exclude_unset=True,
    )
    def receipt(run_id: str, receipt_id: str, request: Request, team: Team) -> dict[str, Any]:
        with service.lock:
            authorize_run_read(team, subject(request), service.get("run", run_id, team))
            return service.receipt(team, run_id, receipt_id)

    @app.get("/api/finance/cases")
    def finance_cases(request: Request, team: Team) -> CaseList:
        return finance.list_cases(service, team, subject(request))

    @app.get("/api/finance/cases/{acr_id}")
    def finance_case(acr_id: CaseId, request: Request, team: Team) -> CaseSnapshot:
        return finance.read_case(service, team, subject(request), acr_id)

    @app.put("/api/finance/cases/{acr_id}")
    def finance_update(
        acr_id: CaseId, body: CaseUpdate, request: Request, team: Team
    ) -> CaseSnapshot:
        return finance.update_case(service, team, subject(request), acr_id, body)

    @app.post("/api/finance/runs/{run_id}/consume")
    def finance_consume(run_id: RunId, body: RequestIntent, request: Request, team: Team) -> Claim:
        return finance.consume(service, team, subject(request), run_id, body)

    @app.get("/api/finance/policy")
    def finance_policy(request: Request, team: Team) -> PolicyView:
        return finance.policy(service, team, subject(request))

    @app.post("/api/finance/cases/{acr_id}/events")
    def finance_event_append(
        acr_id: CaseId, body: DownstreamAppend, request: Request, team: Team
    ) -> DownstreamSnapshot:
        return finance_events.append(service, team, subject(request), acr_id, body)

    @app.get("/api/finance/cases/{acr_id}/events")
    def finance_event_page(
        acr_id: CaseId,
        request: Request,
        team: Team,
        cursor: Annotated[
            str | None,
            Query(
                max_length=128,
                description="Use a next_cursor issued for this case.",
                json_schema_extra={"pattern": EVENT_CURSOR_PATTERN},
            ),
        ] = None,
        limit: Annotated[int, Query(ge=1, le=100)] = 40,
    ) -> DownstreamPage:
        return finance_events.page(service, team, subject(request), acr_id, cursor, limit)

    @app.post("/api/finance/cases/{acr_id}/assignment")
    def finance_assign(
        acr_id: CaseId, body: CaseAssignment, request: Request, team: Team
    ) -> CaseSnapshot:
        return finance.assign(service, team, subject(request), acr_id, body)

    logic_assistance_api.register(app, Team)
    return app
