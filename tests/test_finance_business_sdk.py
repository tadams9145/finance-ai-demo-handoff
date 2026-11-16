"""Public Finance client keeps uncertainty and original keys across invalid acknowledgements."""

from typing import Any

import pytest
from eva_workflow_sdk import Client, FinanceClient, StudioRequestError


class Reply:
    def __init__(self, value: Any, status: int = 200):
        self.status_code = status
        self.value = value

    def json(self) -> Any:
        return self.value


class Transport:
    def __init__(self, response: Any, status: int = 200):
        self.response = response
        self.status = status
        self.calls: list[tuple[str, str, Any]] = []

    def request(self, method: str, url: str, *, json: Any, **kwargs: Any) -> Reply:
        if url == "/api/session":
            return Reply({"csrf": "fixture"})
        self.calls.append((method, url, json))
        return Reply(self.response, self.status)


@pytest.mark.parametrize("response", [{}, {"acr_id": "ACR-999", "generation": 1}])
def test_malformed_write_retains_unknown_and_original_key(response: Any) -> None:
    transport = Transport(response)
    finance = FinanceClient(Client(transport))
    with pytest.raises(StudioRequestError) as caught:
        finance.update_case("ACR-5101", {}, expected_generation=0, request_key="source-intent-001")
    assert caught.value.outcome == "unknown"
    assert caught.value.request_key == "source-intent-001"
    assert len(transport.calls) == 1


def test_superseded_is_definitive_denial_without_echoing_source_text() -> None:
    transport = Transport({"code": "finance_case_superseded", "message": "PRIVATE DOCUMENT"}, 409)
    finance = FinanceClient(Client(transport))
    with pytest.raises(StudioRequestError) as caught:
        finance.consume("run_" + "1" * 24, request_key="consume-intent-001")
    assert caught.value.code == "finance_case_superseded"
    assert caught.value.outcome == "rejected"
    assert caught.value.request_key == "consume-intent-001"
    assert "PRIVATE DOCUMENT" not in str(caught.value)


def test_event_read_does_not_write_or_reconcile() -> None:
    transport = Transport({"events": [], "next_cursor": "cursor_001", "snapshot": None})
    finance = FinanceClient(Client(transport))
    assert finance.events("ACR-5101", cursor="cursor_001", limit=2)["events"] == []
    assert transport.calls == [
        ("GET", "/api/finance/cases/ACR-5101/events?limit=2&cursor=cursor_001", None)
    ]
