"""Small HTTP SDK: the same API used by the visual studio. No credential discovery."""

import math
import re
import time
from typing import Any, Protocol
from uuid import uuid4

from .bundles import ConnectorPack, WorkflowBundle
from .contracts import Operation, Wire, Workflow, comparison_key
from .models import Evidence, RunView
from .reviews import DecisionRequest, ReviewRecord


class Transport(Protocol):
    def request(self, method: str, url: str, **kwargs: Any) -> Any: ...


class StudioRequestError(RuntimeError):
    """A bounded diagnostic. Request keys allow explicit replay after a lost response."""

    def __init__(self, message: str, *, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.request_key: str | None = None


class StudioWaitTimeout(TimeoutError):
    """Waiting stopped; the accepted run remains available and was not cancelled."""

    def __init__(self, run_id: str):
        super().__init__(
            "Waiting timed out. Inspect the existing run; do not submit a replacement."
        )
        self.run_id = run_id


def _identifier(value: Any, pattern: str = r"[a-z][a-z0-9_.-]{0,63}") -> str:
    if not isinstance(value, str) or re.fullmatch(pattern, value) is None:
        raise ValueError("Invalid Studio identifier.")
    return value


_DRAFT = {"spec": dict, "revision": int, "saved_at": str}
_OPERATION = {"operation": dict, "status": str}
_RELEASE = {"id": str, "workflow_id": str, "version": int, "digest": str}
_HISTORY = {"id": str, "status": str, "workflow_name": str}
Shape = dict[str, Any]


def _record(value: Any, shape: Shape) -> dict[str, Any]:
    if not isinstance(value, dict) or not all(
        key in value and type(value[key]) in (kind if isinstance(kind, tuple) else (kind,))
        for key, kind in shape.items()
    ):
        raise StudioRequestError("Invalid Studio response shape.")
    return value


def _expect_identity(record: dict[str, Any], key: str, expected: str) -> None:
    if record.get(key) != expected:
        raise StudioRequestError("The Studio response did not match the requested item.")


def _read_model[Model: Wire](model: type[Model], value: Any) -> Model:
    try:
        return model.model_validate(value)
    except (ValueError, TypeError, RecursionError):
        pass
    raise StudioRequestError("Invalid Studio response shape or state.")


def _request_inputs_key(inputs: dict[str, Any]) -> str:
    try:
        return comparison_key(inputs)
    except (ValueError, TypeError, RecursionError):
        pass
    raise StudioRequestError("Invalid Studio run inputs.")


class Client:
    def __init__(self, transport: Transport):
        self.transport = transport
        self.csrf = self._object("GET", "/api/session", {"csrf": str})["csrf"]
        if re.fullmatch(r"[A-Za-z0-9_-]{1,256}", self.csrf) is None:
            raise StudioRequestError("Invalid Studio session response.")

    def _call(self, method: str, path: str, body: Any = None) -> Any:
        failed = False
        value: Any = None
        status_code = None
        try:
            response = self.transport.request(
                method,
                path,
                json=body,
                headers={"x-studio-csrf": getattr(self, "csrf", "")},
                follow_redirects=False,
            )
            if type(response.status_code) is not int or not 100 <= response.status_code <= 599:
                failed = True
            elif not 200 <= response.status_code < 300:
                failed = True
                status_code = response.status_code
            else:
                value = response.json()
        except Exception:
            failed = True
        if failed:
            raise StudioRequestError(
                "Studio request failed. Inspect local history before retrying.",
                status_code=status_code,
            )
        return value

    def _object(self, method: str, path: str, shape: Shape, body: Any = None) -> dict[str, Any]:
        return _record(self._call(method, path, body), shape)

    def _list(self, path: str, shape: Shape) -> list[dict[str, Any]]:
        value = self._call("GET", path)
        if not isinstance(value, list):
            raise StudioRequestError("Invalid Studio response shape.")
        return [_record(item, shape) for item in value]

    def workflows(self) -> list[dict[str, Any]]:
        return self._list("/api/workflows", _DRAFT)

    def catalog(self) -> list[dict[str, Any]]:
        return self._list("/api/catalog", _OPERATION)

    def register(self, operation: dict[str, Any] | Operation) -> dict[str, Any]:
        if isinstance(operation, Operation):
            operation = operation.model_dump()
        operation_id = _identifier(operation.get("id"))
        record = self._object("POST", "/api/operations", _OPERATION, operation)
        _expect_identity(record["operation"], "id", operation_id)
        _expect_identity(record, "status", "draft")
        _read_model(Operation, record["operation"])
        return record

    def register_connector(self, pack: ConnectorPack) -> dict[str, Any]:
        record = self._object(
            "POST",
            "/api/connectors",
            {"id": str, "version": str, "operations": list, "status": str},
            pack.model_dump(),
        )
        _expect_identity(record, "id", pack.id)
        _expect_identity(record, "version", pack.version)
        if record["operations"] != [op.id for op in pack.operations] or record["status"] != "draft":
            raise StudioRequestError("Invalid Studio connector response.")
        return record

    def preview_import(self, document: str) -> dict[str, Any]:
        return self._object(
            "POST",
            "/api/imports/preview",
            {"workflow": dict, "operations": list, "valid": bool, "issues": list},
            {"document": document},
        )

    def import_bundle(self, bundle: WorkflowBundle) -> dict[str, Any]:
        record = self._object("POST", "/api/imports", _DRAFT, {"document": bundle.dumps()})
        _expect_identity(record["spec"], "id", bundle.content.workflow.id)
        if record["revision"] != 1:
            raise StudioRequestError("Invalid Studio draft revision.")
        return record

    def export_bundle(self, workflow_id: str) -> WorkflowBundle:
        workflow_id = _identifier(workflow_id)
        value = self._call("GET", f"/api/workflows/{workflow_id}/bundle")
        try:
            bundle = WorkflowBundle.model_validate(value)
            if bundle.content.workflow.id != workflow_id:
                raise ValueError("Mismatched workflow.")
            return bundle
        except (ValueError, TypeError, RecursionError):
            raise StudioRequestError("Invalid Studio bundle response.") from None

    def approve(self, operation_id: str) -> dict[str, Any]:
        operation_id = _identifier(operation_id)
        record = self._object("POST", f"/api/operations/{operation_id}/approve", _OPERATION, {})
        _expect_identity(record["operation"], "id", operation_id)
        _expect_identity(record, "status", "approved")
        _read_model(Operation, record["operation"])
        return record

    def history(self) -> list[dict[str, Any]]:
        return self._list("/api/runs", _HISTORY)

    def inspect(self, run_id: str) -> dict[str, Any]:
        return self._inspect(run_id)[0]

    def _inspect(self, run_id: str) -> tuple[dict[str, Any], RunView]:
        run_id = _identifier(run_id, r"run_[a-f0-9]{24}")
        run = self._call("GET", f"/api/runs/{run_id}")
        view = _read_model(RunView, run)
        _expect_identity(run, "id", run_id)
        return run, view

    def validate(self, spec: dict[str, Any] | Workflow) -> dict[str, Any]:
        if isinstance(spec, Workflow):
            spec = spec.model_dump()
        return self._object("POST", "/api/validate", {"valid": bool, "issues": list}, spec)

    def save(self, spec: dict[str, Any] | Workflow, revision: int) -> dict[str, Any]:
        if isinstance(spec, Workflow):
            spec = spec.model_dump()
        workflow_id = _identifier(spec.get("id"))
        draft = self._object(
            "PUT", f"/api/workflows/{workflow_id}", _DRAFT, {"spec": spec, "revision": revision}
        )
        _expect_identity(draft["spec"], "id", workflow_id)
        if draft["revision"] != revision + 1:
            raise StudioRequestError("Invalid Studio draft revision.")
        return draft

    def publish(self, workflow_id: str, revision: int) -> dict[str, Any]:
        workflow_id = _identifier(workflow_id)
        release = self._object(
            "POST", f"/api/workflows/{workflow_id}/publish", _RELEASE, {"revision": revision}
        )
        _expect_identity(release, "workflow_id", workflow_id)
        if (
            re.fullmatch(r"rel_[a-f0-9]{24}", release["id"]) is None
            or re.fullmatch(r"[a-f0-9]{64}", release["digest"]) is None
            or release["version"] < 1
        ):
            raise StudioRequestError("Invalid Studio release response.")
        return release

    def run(
        self, release_id: str, inputs: dict[str, Any], key: str | None = None
    ) -> dict[str, Any]:
        return self._start_run(release_id, inputs, key)[0]

    def _start_run(
        self, release_id: str, inputs: dict[str, Any], key: str | None, *, durable: bool = False
    ) -> tuple[dict[str, Any], RunView]:
        release_id = _identifier(release_id, r"rel_[a-f0-9]{24}")
        request_key = uuid4().hex if key is None else _identifier(key, r"[A-Za-z0-9_-]{8,80}")
        try:
            input_key = _request_inputs_key(inputs)
            run = self._call(
                "POST",
                "/api/submissions" if durable else "/api/runs",
                {"release_id": release_id, "inputs": inputs, "idempotency_key": request_key},
            )
            view = _read_model(RunView, run)
            _expect_identity(run, "release_id", release_id)
            if comparison_key(view.inputs) != input_key:
                raise StudioRequestError(
                    "The Studio run response did not match the request inputs."
                )
            return run, view
        except StudioRequestError as error:
            error.request_key = request_key
            raise

    def evidence(self, run_id: str, receipt_id: str) -> dict[str, Any]:
        return self._evidence(run_id, receipt_id)[0]

    def _evidence(self, run_id: str, receipt_id: str) -> tuple[dict[str, Any], Evidence]:
        run_id = _identifier(run_id, r"run_[a-f0-9]{24}")
        receipt_id = _identifier(receipt_id, r"rcp_[a-f0-9]{24}")
        receipt = self._call("GET", f"/api/runs/{run_id}/evidence/{receipt_id}")
        evidence = _read_model(Evidence, receipt)
        _expect_identity(receipt, "id", receipt_id)
        _expect_identity(receipt, "run_id", run_id)
        return receipt, evidence

    def start_run(self, release_id: str, inputs: dict[str, Any], key: str | None = None) -> RunView:
        return self._start_run(release_id, inputs, key)[1]

    def get_run(self, run_id: str) -> RunView:
        return self._inspect(run_id)[1]

    def get_evidence(self, run_id: str, receipt_id: str) -> Evidence:
        return self._evidence(run_id, receipt_id)[1]

    def submit_run(self, release_id: str, inputs: dict[str, Any], key: str) -> RunView:
        """Accept durably and return without waiting for execution. Explicit replay key required."""
        _identifier(key, r"[A-Za-z0-9_-]{8,80}")
        return self._start_run(release_id, inputs, key, durable=True)[1]

    def wait_for_run(self, run_id: str, *, timeout: float = 30, interval: float = 0.2) -> RunView:
        """Poll only. Timeout and transport failure never resubmit or cancel the run."""
        _identifier(run_id, r"run_[a-f0-9]{24}")
        if (
            not math.isfinite(timeout)
            or not 0 <= timeout <= 300
            or not math.isfinite(interval)
            or not 0.01 <= interval <= 5
        ):
            raise ValueError("Use a bounded wait timeout and polling interval.")
        deadline = time.monotonic() + timeout
        while True:
            run = self.get_run(run_id)
            if run.status in ("completed", "blocked", "rejected", "awaiting_review"):
                return run
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise StudioWaitTimeout(run_id)
            time.sleep(min(interval, remaining))

    def sign_in_fixture(self, access_code: str) -> None:
        """Local synthetic host opt-in only; never a production authentication flow."""
        record = self._object(
            "POST", "/api/session/identity", {"csrf": str}, {"access_code": access_code}
        )
        self.csrf = _identifier(record["csrf"], r"[A-Za-z0-9_-]{1,256}")

    def reviews(self) -> list[ReviewRecord]:
        value = self._call("GET", "/api/reviews")
        if not isinstance(value, list):
            raise StudioRequestError("Invalid Studio review list.")
        return [_read_model(ReviewRecord, item) for item in value]

    def get_review(self, review_id: str) -> ReviewRecord:
        review_id = _identifier(review_id, r"rev_[a-f0-9]{24}")
        value = _read_model(ReviewRecord, self._call("GET", f"/api/reviews/{review_id}"))
        if value.packet.id != review_id:
            raise StudioRequestError("Mismatched Studio review.")
        return value

    def decide_review(self, review_id: str, request: DecisionRequest) -> ReviewRecord:
        review_id = _identifier(review_id, r"rev_[a-f0-9]{24}")
        # Models are mutable. Revalidate and bind the response to the dispatched
        # snapshot, even if caller-owned code changes the original while sending.
        expected = _read_model(DecisionRequest, request).model_dump()
        try:
            value = _read_model(
                ReviewRecord,
                self._call("POST", f"/api/reviews/{review_id}/decisions", dict(expected)),
            )
            if (
                value.packet.id != review_id
                or value.packet_digest != expected["packet_digest"]
                or value.decision is None
                or any(getattr(value.decision, key) != item for key, item in expected.items())
            ):
                raise StudioRequestError("Mismatched Studio decision.")
            return value
        except StudioRequestError as error:
            error.request_key = expected["idempotency_key"]
            raise
