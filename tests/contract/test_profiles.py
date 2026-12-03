import ast
from pathlib import Path

import pytest
from pydantic import ValidationError

from eva_force.contracts.operations import Profile, ReadRequest
from eva_force.contracts.types import DSRStart
from eva_force.fixture import demo_profile

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    "fields",
    [
        {"operations": ["arbitrary.sql"]},
        {"operations": ["dsr.read.v1"]},
        {"post_to_sap": True},
        {"shared_read_limit": True},
        {"run_seconds": 0},
        {"currency": "USDX"},
        {"authority": "latest_rows"},
        {"zero_rows_mean_absence": "false"},
    ],
)
def test_invalid_release_profiles(fields: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Profile.model_validate(demo_profile().model_dump() | fields)


def test_worker_request_is_bounded() -> None:
    for field, value in (
        ("operation", "DELETE"),
        ("logical_key", "x" * 129),
        ("url", "https://example.invalid"),
        ("actor", "admin"),
    ):
        with pytest.raises(ValidationError):
            ReadRequest.model_validate(
                {"operation": "acr.read.v1", "logical_key": "bound-read", field: value}
            )


@pytest.mark.parametrize(
    "field,value",
    [
        ("period", 0),
        ("period", "2026-10-01T00:00:00Z"),
        ("amount", 1.5),
        ("amount", "NaN"),
        ("amount", "0.123"),
        ("schemaVersion", True),
        ("schemaVersion", 1.0),
    ],
)
def test_strict_financial_wire(field: str, value: object) -> None:
    import json

    body = json.loads((ROOT / "tests/fixtures/dsr_example.json").read_bytes())
    target = body if field == "period" else body["adjustment"]
    target[field] = value
    with pytest.raises(ValidationError):
        DSRStart.model_validate(body)


def test_worker_import_direction() -> None:
    forbidden = {
        "sqlite3",
        "psycopg",
        "snowflake",
        "databricks",
        "azure",
        "openai",
        "fastapi",
        "eva_force.fixture",
        "eva_force.trusted",
    }
    package = ROOT / "src/eva_force"
    for subpackage in ("sdk", "workflows", "worker", "contracts"):
        for path in (package / subpackage).rglob("*.py"):
            modules = []
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.ImportFrom):
                    assert node.level < 2, path
                    modules.append(node.module or "")
                if isinstance(node, ast.Import):
                    modules.extend(alias.name for alias in node.names)
            for module in modules:
                assert not any(
                    module == prefix or module.startswith(prefix + ".") for prefix in forbidden
                ), (path, module)


def test_bound_query_never_forwards_user_adjustment_or_document() -> None:
    import json

    from eva_force.contracts.operations import bind_query
    from eva_force.contracts.types import ACRStart

    example = DSRStart.model_validate_json((ROOT / "tests/fixtures/dsr_example.json").read_bytes())
    agreement = ACRStart(
        workflow="acr",
        agreement_selection="A",
        period=example.period,
        scope=example.scope,
        change_type="pricing",
        input_ref="secret-marker",
    )
    for start in (example, agreement):
        parameters = bind_query(start).model_dump_json(exclude_none=True)
        assert set(json.loads(parameters)) == {"scope", "subject", "period"}
        assert "-2.50" not in parameters and "secret-marker" not in parameters
