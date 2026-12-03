"""Public inspection SDK consumes only bounded JSON envelopes and sends no implicit retries."""

from collections.abc import Mapping
from traceback import TracebackException

import pytest

from eva_force.contracts.inspection import EvidenceView
from eva_force.sdk.client import PublicAPIError, PublicClient, TransportResponse

CANARY = "PRIVATE_INSPECTION_RESPONSE_CANARY"


class Transport:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def request(self, method, path, **kwargs):
        self.calls.append((method, path, kwargs))
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


class BadMapping(Mapping):
    def __getitem__(self, key):
        raise RuntimeError(CANARY)

    def __iter__(self):
        raise RuntimeError(CANARY)

    def __len__(self):
        raise RuntimeError(CANARY)


@pytest.mark.parametrize("method", ["evidence", "history"])
@pytest.mark.parametrize(
    "response,status,code",
    [
        (RuntimeError(CANARY), 503, "transport_unavailable"),
        (TransportResponse(302, {"location": CANARY}), 302, "request_failed"),
        (TransportResponse(403, {"detail": CANARY}), 403, "access_denied"),
        (TransportResponse(503, {"detail": CANARY}), 503, "service_unavailable"),
        (TransportResponse("200", {}), 502, "invalid_response"),
        (TransportResponse(True, {}), 502, "invalid_response"),
        (TransportResponse(204, {}), 502, "invalid_response"),
        (TransportResponse(200, BadMapping()), 502, "invalid_response"),
        (TransportResponse(200, {"private": CANARY}), 502, "invalid_response"),
        (
            TransportResponse(200, EvidenceView.model_construct(run_id=CANARY)),
            502,
            "invalid_response",
        ),
        ({"private": CANARY}, 502, "invalid_response"),
    ],
)
def test_inspection_sdk_bounds_malformed_responses(method, response, status, code):
    transport = Transport(response)
    client = PublicClient(transport)
    with pytest.raises(PublicAPIError) as error:
        if method == "evidence":
            client.evidence("run", "receipt")
        else:
            client.history("run")
    assert (error.value.status_code, error.value.code) == (status, code)
    assert error.value.__context__ is None and error.value.__cause__ is None
    assert CANARY not in str(error.value)
    assert len(transport.calls) == 1


def test_rejected_response_is_absent_from_sdk_traceback_locals():
    client = PublicClient(Transport(TransportResponse(200, {"private": CANARY})))
    with pytest.raises(PublicAPIError) as error:
        client.evidence("run", "receipt")
    trace = "".join(TracebackException.from_exception(error.value, capture_locals=True).format())
    assert CANARY not in trace


@pytest.mark.parametrize(
    "identifier", ["../other", "run?grant=other", "https://unapproved.invalid", "x" * 129, None]
)
def test_inspection_sdk_rejects_invalid_path_parts_before_transport(identifier):
    transport = Transport(TransportResponse(200, {}))
    client = PublicClient(transport)
    for call in (
        lambda: client.evidence(identifier, "receipt"),
        lambda: client.evidence("run", identifier),
        lambda: client.history(identifier),
    ):
        with pytest.raises(PublicAPIError, match="invalid_identifier"):
            call()
    assert not transport.calls


@pytest.mark.parametrize(
    "pagination",
    [
        {"after": -1},
        {"after": True},
        {"after": "1"},
        {"after": 1000001},
        {"limit": 0},
        {"limit": 101},
        {"limit": False},
    ],
)
def test_inspection_sdk_bounds_pagination_before_transport(pagination):
    transport = Transport(TransportResponse(200, {}))
    with pytest.raises(PublicAPIError, match="invalid_pagination"):
        PublicClient(transport).history("run", **pagination)
    assert not transport.calls
