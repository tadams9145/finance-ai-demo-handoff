"""The shipped offline reference is generated deterministically and detects drift."""

import json

import pytest

from scripts import build_api_docs


def test_reference_contains_actual_schema_without_remote_assets():
    generated = build_api_docs.documents()
    assert generated == build_api_docs.documents()
    schema = json.loads(generated["openapi.json"])
    assert "/api/releases/{release_id}/contract" in schema["paths"]
    assert "fetch(" not in generated["reference.js"]
    assert "textContent" in generated["reference.js"]
    assert "innerHTML" not in generated["reference.js"]
    assert 'src="http' not in generated["index.html"]
    assert 'href="http' not in generated["index.html"]


def test_reference_drift_check_is_read_only(tmp_path, monkeypatch):
    directory = tmp_path / "reference"
    monkeypatch.setattr("sys.argv", ["build_api_docs", "--output", str(directory)])
    build_api_docs.main()
    monkeypatch.setattr("sys.argv", ["build_api_docs", "--output", str(directory), "--check"])
    with pytest.raises(SystemExit) as success:
        build_api_docs.main()
    assert success.value.code == 0
    path = directory / "openapi.json"
    path.write_text("{}")
    with pytest.raises(SystemExit) as drift:
        build_api_docs.main()
    assert drift.value.code == 1
    assert path.read_text() == "{}"
