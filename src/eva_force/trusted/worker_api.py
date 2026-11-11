"""Private, run-scoped operations. Never mounted under the public application."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.requests import Request

from eva_force.contracts.auth import WorkerAction, WorkerIdentity
from eva_force.contracts.operations import CapabilityDenied
from eva_force.contracts.types import Identifier
from eva_force.contracts.worker import (
    CalculateRequest,
    OperationAccepted,
    PrivateReadRequest,
    PublishRequest,
    ReceiptReference,
)
from eva_force.trusted.auth import Authentication, AuthenticationFailure
from eva_force.trusted.http import StrictJSONRoute
from eva_force.trusted.runtime import Runtime


def _invoke[T](runtime: Runtime, request: Request, operation: Callable[[], T]) -> T:
    status, code = 503, "service_unavailable"
    try:
        with runtime.store.authorized(request.state.effect_guard):
            return operation()
    except AuthenticationFailure as error:
        status, code = error.status, error.code
    except CapabilityDenied as error:
        status, code = (
            (409, "conflict") if error.code == "idempotency_conflict" else (403, "access_denied")
        )
    except Exception:
        pass
    # Raise after the handler so secrets cannot reach server logs through an exception chain.
    raise HTTPException(status, code)


def create_worker_app(runtime: Runtime, authentication: Authentication) -> FastAPI:
    app = FastAPI(
        title="EVA Force private fixture API", openapi_url=None, docs_url=None, redoc_url=None
    )
    app.router.route_class = StrictJSONRoute

    @app.exception_handler(AuthenticationFailure)
    async def unauthenticated(_request: Request, error: AuthenticationFailure) -> JSONResponse:
        return JSONResponse(status_code=error.status, content={"detail": error.code})

    @app.exception_handler(RequestValidationError)
    async def invalid(_request: Request, _error: RequestValidationError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": "invalid_request"})

    def worker_for(action: WorkerAction) -> Callable[[Request, str], WorkerIdentity]:
        def authorize(request: Request, run_id: Identifier) -> WorkerIdentity:
            return authentication.worker_identity(request, run_id, action)

        return authorize

    @app.post("/private/v1/runs/{run_id}/read", response_model=ReceiptReference)
    def read(
        request: Request,
        run_id: Identifier,
        body: PrivateReadRequest,
        identity: Annotated[WorkerIdentity, Depends(worker_for("read"))],
    ) -> ReceiptReference:
        return _invoke(
            runtime,
            request,
            lambda: ReceiptReference(receipt_ref=runtime.read(run_id, identity.epoch, body)),
        )

    @app.post("/private/v1/runs/{run_id}/calculate", response_model=OperationAccepted)
    def calculate(
        request: Request,
        run_id: Identifier,
        body: CalculateRequest,
        identity: Annotated[WorkerIdentity, Depends(worker_for("calculate"))],
    ) -> OperationAccepted:
        _invoke(
            runtime, request, lambda: runtime.calculate(run_id, identity.epoch, body.receipt_ref)
        )
        return OperationAccepted(status="ok")

    @app.post("/private/v1/runs/{run_id}/publish", response_model=OperationAccepted)
    def publish(
        request: Request,
        run_id: Identifier,
        body: PublishRequest,
        identity: Annotated[WorkerIdentity, Depends(worker_for("publish"))],
    ) -> OperationAccepted:
        _invoke(runtime, request, lambda: runtime.publish(run_id, identity.epoch))
        return OperationAccepted(status="ok")

    return app
