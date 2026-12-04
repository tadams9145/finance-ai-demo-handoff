"""Check write refusal diagnostics through the public Python client."""

import json
from pathlib import Path

import pytest
from eva_workflow_sdk import Client, StudioRequestError
from eva_workflow_sdk.errors import _CODES_BY_STATUS, _REJECTED

from studio_tests.test_sdk05_python import Response, Transport

_ROWS = json.loads((Path(__file__).parent / "fixtures/refusal_outcomes.json").read_text())


def test_refusal_inventory_matches_fixture():
    by_status: dict[int, set[str]] = {}
    for code, row in _ROWS.items():
        for status in row["statuses"]:
            by_status.setdefault(status, set()).add(code)

    assert _CODES_BY_STATUS == by_status
    assert _REJECTED == {code for code, row in _ROWS.items() if row["outcome"] == "rejected"}


@pytest.mark.parametrize(
    "status,code,outcome",
    [(status, code, row["outcome"]) for code, row in _ROWS.items() for status in row["statuses"]],
)
def test_write_refusal_matches_fixture(status, code, outcome):
    client = Client(Transport(Response(status, {"code": code, "message": "Fixture refusal"})))

    with pytest.raises(StudioRequestError) as refused:
        client.publish("synthetic-workflow", 1)

    assert (refused.value.status_code, refused.value.code, refused.value.outcome) == (
        status,
        code,
        outcome,
    )
