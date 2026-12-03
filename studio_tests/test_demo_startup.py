"""The demo starts with independently approved synthetic parts and an empty pricing canvas."""

import sys

from eva_workflow_sdk.contracts import digest

from studio_lab import demo_identities, pricing_demo, server
from studio_lab.runtime import Studio


def test_demo_flag_seeds_parts_only(tmp_path, monkeypatch):
    args = {}
    monkeypatch.setattr(sys, "argv", ["studio", "--demo", "--no-worker"])
    monkeypatch.setattr(server, "run_server", lambda *pos, **kwargs: args.update(kwargs))
    server.main()
    assert args["demo"] and args["no_worker"]

    studio = Studio(tmp_path / "start.sqlite")
    try:
        demo_identities.seed_demo(studio, "lab")
        for part in pricing_demo.operations():
            assert digest(studio.catalog("lab")[part.id]) == digest(part)
            ownership = studio.get("operation_governance", part.id, "lab")
            assert ownership["approved_by"] == "release-owner"
            assert ownership["registered_by"] != ownership["approved_by"]
        assert studio.get("draft", pricing_demo.WORKFLOW_ID, "lab", required=False) is None
        assert not studio.items("release", "lab")
        before = studio.db.total_changes
        demo_identities.seed_demo(studio, "lab")
        assert studio.db.total_changes == before
    finally:
        studio.close()


def test_unknown_adapter_is_refused_before_the_listener_starts(tmp_path, monkeypatch):
    import pytest

    (tmp_path / "index.html").write_text("Workflow Studio")
    monkeypatch.setenv("STUDIO_MODEL_ADAPTER", "unknown-setting")
    monkeypatch.setattr(server, "ThreadingHTTPServer", lambda *a, **kw: pytest.fail("listener"))
    with pytest.raises(server.DevServerError, match="Unknown model adapter"):
        server.run_server(8787, tmp_path, None)
