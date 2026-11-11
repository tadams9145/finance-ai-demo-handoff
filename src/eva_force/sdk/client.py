"""Worker's narrow request interface; implementations retain all authority."""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Literal, Protocol

from pydantic import TypeAdapter, ValidationError

from eva_force.contracts.inspection import EvidenceView, RunHistory
from eva_force.contracts.operations import ReadRequest
from eva_force.contracts.types import (
    Admission,
    DecisionRequest,
    DecisionResponse,
    Identifier,
    ReviewPacket,
    RunView,
    Start,
    Wire,
)

LOGICAL_READ_KEY = "bound-read"


class Capability(Protocol):
    """An attempt-scoped handle, never graph state or public API input."""

    def read(self, request: ReadRequest) -> str:
        """Request bound evidence and receive only an opaque receipt reference."""
        ...

    def calculate(self, receipt_ref: str) -> None:
        """Request trusted validation/calculation against a run-owned receipt."""
        ...

    def publish(self) -> None:
        """Request protected publication; trusted prerequisites still apply."""
        ...


@dataclass(frozen=True, slots=True)
class TransportResponse:
    status_code: int
    payload: object


class PublicTransport(Protocol):
    """Caller supplies authenticated transport; SDK never discovers credentials."""

    def request(
        self,
        method: Literal["GET", "POST"],
        path: str,
        *,
        body: Mapping[str, object] | None,
        headers: Mapping[str, str],
    ) -> TransportResponse: ...


class PublicAPIError(Exception):
    """Bounded code only; never preserve response bodies or transport exceptions."""

    def __init__(self, status_code: int, code: str):
        self.status_code = status_code
        self.code = code
        super().__init__(code)


_IDENTIFIER = TypeAdapter(Identifier)


def _identifier(value: str) -> str:
    try:
        return _IDENTIFIER.validate_python(value, strict=True)
    except ValidationError:
        pass
    raise PublicAPIError(422, "invalid_identifier")


def _plain_json(value: object) -> bool:
    remaining = 10_000

    def visit(item: object, depth: int) -> bool:
        nonlocal remaining
        remaining -= 1
        if remaining < 0 or depth > 20:
            return False
        if type(item) is dict:
            return all(type(key) is str and visit(child, depth + 1) for key, child in item.items())
        if type(item) is list:
            return all(visit(child, depth + 1) for child in item)
        return item is None or type(item) in (str, int, float, bool)

    return type(value) is dict and visit(value, 0)


def _response[T: Wire](
    response: object,
    response_type: type[T],
    expected_status: int,
    validate: Callable[[T], bool] | None,
) -> tuple[tuple[int, str] | None, T | None]:
    try:
        if type(response) is not TransportResponse or type(response.status_code) is not int:
            return (502, "invalid_response"), None
        if response.status_code != expected_status:
            if 200 <= response.status_code < 300:
                return (502, "invalid_response"), None
            code = {
                401: "authentication_required",
                403: "access_denied",
                404: "unavailable",
                409: "conflict",
                422: "invalid_request",
                503: "service_unavailable",
            }.get(response.status_code, "request_failed")
            return (response.status_code, code), None
        if not _plain_json(response.payload):
            return (502, "invalid_response"), None
        encoded = json.dumps(response.payload, allow_nan=False)
        result = response_type.model_validate_json(encoded, strict=True)
        if validate is not None and not validate(result):
            return (502, "invalid_response"), None
        return None, result
    except Exception:
        return (502, "invalid_response"), None


class PublicClient:
    def __init__(self, transport: PublicTransport):
        self._transport = transport

    def _exchange[T: Wire](
        self,
        response_type: type[T],
        method: Literal["GET", "POST"],
        path: str,
        *,
        body: Mapping[str, object] | None = None,
        headers: Mapping[str, str] | None = None,
        expected_status: int = 200,
        validate: Callable[[T], bool] | None = None,
    ) -> tuple[tuple[int, str] | None, T | None]:
        try:
            response = self._transport.request(method, path, body=body, headers=headers or {})
        except Exception:
            return (503, "transport_unavailable"), None
        return _response(response, response_type, expected_status, validate)

    def _request[T: Wire](
        self,
        response_type: type[T],
        method: Literal["GET", "POST"],
        path: str,
        *,
        body: Mapping[str, object] | None = None,
        headers: Mapping[str, str] | None = None,
        expected_status: int = 200,
        validate: Callable[[T], bool] | None = None,
    ) -> T:
        error, result = self._exchange(
            response_type,
            method,
            path,
            body=body,
            headers=headers,
            expected_status=expected_status,
            validate=validate,
        )
        if result is None:
            # Raw transport data is gone before an outward traceback can capture locals.
            raise PublicAPIError(*(error or (502, "invalid_response")))
        return result

    def start(self, start: Start, idempotency_key: str) -> Admission:
        key = _identifier(idempotency_key)
        return self._request(
            Admission,
            "POST",
            "/v1/runs",
            body=start.model_dump(mode="json", by_alias=True),
            headers={"Idempotency-Key": key},
            expected_status=202,
        )

    def status(self, run_id: str) -> RunView:
        return self._request(
            RunView,
            "GET",
            f"/v1/runs/{_identifier(run_id)}",
            validate=lambda view: (
                view.run_id == run_id and (view.result is None or view.result.run_id == run_id)
            ),
        )

    def cancel(self, run_id: str) -> RunView:
        return self._request(
            RunView,
            "POST",
            f"/v1/runs/{_identifier(run_id)}/cancel",
            validate=lambda view: (
                view.run_id == run_id and (view.result is None or view.result.run_id == run_id)
            ),
        )

    def evidence(self, run_id: str, receipt_ref: str) -> EvidenceView:
        return self._request(
            EvidenceView,
            "GET",
            f"/v1/runs/{_identifier(run_id)}/evidence/{_identifier(receipt_ref)}",
            validate=lambda evidence: (
                evidence.run_id == run_id and evidence.receipt_ref == receipt_ref
            ),
        )

    def history(self, run_id: str, *, after: int = 0, limit: int = 50) -> RunHistory:
        if (
            type(after) is not int
            or not 0 <= after <= 1_000_000
            or type(limit) is not int
            or not 1 <= limit <= 100
        ):
            raise PublicAPIError(422, "invalid_pagination")

        def valid(page: RunHistory) -> bool:
            return (
                page.run_id == run_id
                and len(page.steps) <= limit
                and all(step.sequence == after + index + 1 for index, step in enumerate(page.steps))
                and (
                    page.next_after is None
                    or (
                        len(page.steps) == limit
                        and page.next_after == after + limit
                        and page.next_after <= 1_000_000
                    )
                )
            )

        return self._request(
            RunHistory,
            "GET",
            f"/v1/runs/{_identifier(run_id)}/history?after={after}&limit={limit}",
            validate=valid,
        )

    def get_packet(self, run_id: str, version: int = 1) -> ReviewPacket:
        if isinstance(version, bool) or not isinstance(version, int) or version < 1:
            raise ValueError("invalid_packet_version")
        proposal = _identifier(run_id)
        return self._request(
            ReviewPacket, "GET", f"/v1/proposals/{proposal}/review-packets/{version}"
        )

    def decide(self, run_id: str, decision: DecisionRequest) -> DecisionResponse:
        proposal = _identifier(run_id)
        return self._request(
            DecisionResponse,
            "POST",
            f"/v1/proposals/{proposal}/decisions",
            body=decision.model_dump(mode="json", by_alias=True),
        )
