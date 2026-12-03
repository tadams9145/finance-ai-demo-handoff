"""Typed private API client. Caller injects transport and one ephemeral run credential."""

from collections.abc import Mapping
from typing import Literal, Protocol

from pydantic import SecretStr, TypeAdapter, ValidationError

from eva_force.contracts.operations import CapabilityDenied, ReadRequest
from eva_force.contracts.types import Identifier, Wire
from eva_force.contracts.worker import (
    CalculateRequest,
    OperationAccepted,
    PublishRequest,
    ReceiptReference,
)
from eva_force.sdk.client import TransportResponse


class WorkerTransport(Protocol):
    def request(
        self,
        method: Literal["GET", "POST"],
        path: str,
        *,
        body: Mapping[str, object] | None,
        headers: Mapping[str, str],
    ) -> TransportResponse:
        """Use only the fixed private endpoint. Never follow redirects or retry implicitly."""
        ...


def _response[T: Wire](response: object, response_type: type[T]) -> tuple[str | None, T | None]:
    """Consume untrusted data in a frame that never raises or reaches outward tracebacks."""
    try:
        if type(response) is not TransportResponse or type(response.status_code) is not int:
            return "invalid_response", None
        if response.status_code != 200:
            return {
                401: "authentication_required",
                403: "access_denied",
                409: "conflict",
                422: "invalid_request",
                503: "service_unavailable",
            }.get(response.status_code, "request_failed"), None
        # These envelopes contain strings only. Models, custom mappings and subclasses
        # are not decoded JSON and must never bypass validation or execute access hooks.
        payload = response.payload
        if type(payload) is not dict or any(
            type(key) is not str or type(value) is not str for key, value in payload.items()
        ):
            return "invalid_response", None
        return None, response_type.model_validate(payload, strict=True)
    except Exception:
        return "invalid_response", None


class WorkerClient:
    def __init__(self, transport: WorkerTransport, run_id: str, credential: SecretStr) -> None:
        valid = None
        try:
            valid = TypeAdapter(Identifier).validate_python(run_id, strict=True)
        except ValidationError:
            pass
        if valid is None:
            raise CapabilityDenied("invalid_request")
        self._transport = transport
        self._run_id = valid
        self._credential = credential

    def _exchange[T: Wire](
        self, action: str, body: Wire, response_type: type[T]
    ) -> tuple[str | None, T | None]:
        try:
            response = self._transport.request(
                "POST",
                f"/private/v1/runs/{self._run_id}/{action}",
                body=body.model_dump(mode="json", by_alias=True, warnings=False),
                headers={"Authorization": f"Bearer {self._credential.get_secret_value()}"},
            )
        except Exception:
            return "transport_unavailable", None
        return _response(response, response_type)

    def _request[T: Wire](self, action: str, body: Wire, response_type: type[T]) -> T:
        # Raw transport failures and response bodies are gone before an outward error is
        # raised, including when the caller records traceback locals for diagnostics.
        code, result = self._exchange(action, body, response_type)
        if result is None:
            raise CapabilityDenied(code or "invalid_response")
        return result

    def read(self, request: ReadRequest) -> str:
        return self._request("read", request, ReceiptReference).receipt_ref

    def calculate(self, receipt_ref: str) -> None:
        body = None
        try:
            body = CalculateRequest(receipt_ref=receipt_ref)
        except ValidationError:
            pass
        if body is None:
            raise CapabilityDenied("invalid_request")
        self._request("calculate", body, OperationAccepted)

    def publish(self) -> None:
        self._request("publish", PublishRequest(), OperationAccepted)
