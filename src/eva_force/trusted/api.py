"""In-process public fixture API with deny-by-default authentication."""

import sqlite3
from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.requests import Request
from starlette.responses import Response

from eva_force.contracts.inspection import EvidenceView, RunHistory
from eva_force.contracts.operations import CapabilityDenied
from eva_force.contracts.types import (
    Admission,
    DecisionRequest,
    DecisionResponse,
    Identifier,
    Principal,
    ReviewPacket,
    RunView,
    Start,
)
from eva_force.trusted.auth import Authentication, AuthenticationFailure
from eva_force.trusted.http import StrictJSONRoute
from eva_force.trusted.runtime import Runtime


def current_principal(request: Request) -> Principal:
    authentication = request.app.state.authentication
    if not isinstance(authentication, Authentication):
        raise HTTPException(status_code=401, detail="authentication_required")
    return authentication.public_principal(request)


def create_app(runtime: Runtime, authentication: Authentication | None = None) -> FastAPI:
    app = FastAPI(title="EVA Force synthetic fixture", version="1")
    app.state.authentication = authentication
    app.router.route_class = StrictJSONRoute

    @app.middleware("http")
    async def no_cache(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
        response.headers["Vary"] = "Authorization, X-EVA-Gateway-Authorization"
        return response

    def invoke[T](request: Request, operation: Callable[[], T]) -> T:
        # Legacy runtime tests can override the trusted authentication dependency explicitly.
        with runtime.store.authorized(getattr(request.state, "effect_guard", None)):
            return operation()

    def inspect[T](request: Request, operation: Callable[[], T]) -> T:
        status, code = 503, "inspection_unavailable"
        try:
            return invoke(request, operation)
        except AuthenticationFailure as error:
            status, code = error.status, error.code
        except CapabilityDenied:
            status, code = 403, "access_denied"
        except Exception:
            pass
        # Malformed retained content and provider/store errors never leave a private chain.
        raise HTTPException(status, code)

    @app.exception_handler(AuthenticationFailure)
    async def unauthenticated(_request: Request, error: AuthenticationFailure) -> JSONResponse:
        return JSONResponse(status_code=error.status, content={"detail": error.code})

    @app.exception_handler(CapabilityDenied)
    async def denied(_request: Request, error: CapabilityDenied) -> JSONResponse:
        status = 409 if error.code == "idempotency_conflict" else 403
        return JSONResponse(status_code=status, content={"detail": error.code})

    @app.exception_handler(RequestValidationError)
    async def invalid(_request: Request, _error: RequestValidationError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": "invalid_request"})

    @app.exception_handler(sqlite3.Error)
    async def unavailable(_request: Request, _error: sqlite3.Error) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": "store_unavailable"})

    @app.post("/v1/runs", status_code=202, response_model=Admission)
    def admit(
        request: Request,
        start: Start,
        principal: Annotated[Principal, Depends(current_principal)],
        idempotency_key: Annotated[str, Header(min_length=1, max_length=128)],
    ) -> Admission:
        return invoke(request, lambda: runtime.admit(principal, start, idempotency_key))

    @app.get("/v1/runs/{run_id}", response_model=RunView)
    def view(
        request: Request, run_id: str, principal: Annotated[Principal, Depends(current_principal)]
    ) -> RunView:
        return invoke(request, lambda: runtime.view(principal, run_id))

    @app.post("/v1/runs/{run_id}/cancel", response_model=RunView)
    def cancel(
        request: Request, run_id: str, principal: Annotated[Principal, Depends(current_principal)]
    ) -> RunView:
        return invoke(request, lambda: runtime.cancel(principal, run_id))

    @app.get("/v1/runs/{run_id}/evidence/{receipt_ref}", response_model=EvidenceView)
    def evidence(
        request: Request,
        run_id: Identifier,
        receipt_ref: Identifier,
        principal: Annotated[Principal, Depends(current_principal)],
    ) -> EvidenceView:
        return inspect(request, lambda: runtime.evidence(principal, run_id, receipt_ref))

    @app.get("/v1/runs/{run_id}/history", response_model=RunHistory)
    def history(
        request: Request,
        run_id: Identifier,
        principal: Annotated[Principal, Depends(current_principal)],
        after: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
    ) -> RunHistory:
        return inspect(request, lambda: runtime.history(principal, run_id, after, limit))

    @app.get("/v1/proposals/{run_id}/review-packets/{version}", response_model=ReviewPacket)
    def packet(
        request: Request,
        run_id: str,
        version: int,
        principal: Annotated[Principal, Depends(current_principal)],
    ) -> ReviewPacket:
        return invoke(request, lambda: runtime.get_packet(principal, run_id, version))

    @app.post("/v1/proposals/{run_id}/decisions", response_model=DecisionResponse)
    def decide(
        request: Request,
        run_id: str,
        decision: DecisionRequest,
        principal: Annotated[Principal, Depends(current_principal)],
    ) -> DecisionResponse:
        return invoke(request, lambda: runtime.decide(principal, run_id, decision))

    @app.post("/v1/proposals/{run_id}/review-packets/refresh", response_model=ReviewPacket)
    def refresh(
        request: Request, run_id: str, principal: Annotated[Principal, Depends(current_principal)]
    ) -> ReviewPacket:
        return invoke(request, lambda: runtime.refresh_packet(principal, run_id))

    return app
