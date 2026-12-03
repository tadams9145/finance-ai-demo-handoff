"""Client responses and failures carry bounded status, never transport credentials or payloads."""

import pytest
from pydantic import SecretStr

from eva_force.contracts.operations import CapabilityDenied, ReadRequest
from eva_force.sdk.client import TransportResponse
from eva_force.sdk.worker import WorkerClient

CANARY = "PRIVATE_TRANSPORT_RESPONSE_CANARY"
TOKEN = SecretStr("synthetic-token-canary")


class Transport:
    def __init__(self, result):
        self.result = result
        self.calls = []

    def request(self, method, path, *, body, headers):
        self.calls.append((method, path, body, headers))
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


@pytest.mark.parametrize(
    "response,code",
    [
        (RuntimeError(CANARY), "transport_unavailable"),
        (
            TransportResponse(302, {"location": "https://unapproved.invalid", "secret": CANARY}),
            "request_failed",
        ),
        (TransportResponse(403, {"detail": CANARY}), "access_denied"),
        (TransportResponse(401, {"detail": CANARY}), "authentication_required"),
        ({"secret": CANARY}, "invalid_response"),
        (TransportResponse("200", {"secret": CANARY}), "invalid_response"),
        (TransportResponse(200, {"receiptRef": {"secret": CANARY}}), "invalid_response"),
        (TransportResponse(200, {"receiptRef": "receipt", "extra": CANARY}), "invalid_response"),
    ],
)
def test_worker_client_bounds_failures_and_never_retries(response, code):
    transport = Transport(response)
    worker = WorkerClient(transport, "run", TOKEN)
    with pytest.raises(CapabilityDenied) as error:
        worker.read(ReadRequest(operation="dsr.read.v1", logical_key="bound-read"))
    assert error.value.code == code
    assert error.value.__context__ is None and error.value.__cause__ is None
    assert CANARY not in repr(error.value)
    assert TOKEN.get_secret_value() not in repr(worker) + repr(TOKEN)
    assert len(transport.calls) == 1


@pytest.mark.parametrize(
    "run_id", ["../other", "https://unapproved.invalid", "run?token=leak", "x" * 129, None]
)
def test_worker_client_rejects_invalid_run_before_transport(run_id):
    transport = Transport(TransportResponse(200, {}))
    with pytest.raises(CapabilityDenied) as error:
        WorkerClient(transport, run_id, TOKEN)
    assert error.value.__context__ is None
    assert transport.calls == []


def test_operation_response_requires_explicit_acknowledgment():
    transport = Transport(TransportResponse(200, {}))
    worker = WorkerClient(transport, "run", TOKEN)
    with pytest.raises(CapabilityDenied, match="invalid_response"):
        worker.publish()
