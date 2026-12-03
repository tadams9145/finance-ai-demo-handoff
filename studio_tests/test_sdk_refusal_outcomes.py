"""Publish refusals and ambiguous write failures through the public SDK."""

import pytest
from eva_workflow_sdk import Client, StudioRequestError
from fastapi.testclient import TestClient

from examples.supplier_approval.build_bundle import make_bundle
from studio_lab.api import create_app
from studio_lab.demo_identities import seed_demo
from studio_lab.runtime import Studio
from studio_tests.test_sdk05_python import Transport


def test_invalid_workflow_publish_is_rejected_without_creating_release(tmp_path):
    studio = Studio(tmp_path / "refusals.sqlite")
    try:
        seed_demo(studio, "lab")
        code = "synthetic-analyst-code"
        app = create_app(studio, fixture_access={code: ("lab", "analyst")})
        with TestClient(app) as transport:
            analyst = Client(transport)
            analyst.sign_in_fixture(code)
            spec = make_bundle().content.workflow.model_copy(update={"edges": []})
            draft = analyst.save(spec, 0)

            with pytest.raises(StudioRequestError) as refused:
                analyst.publish(spec.id, draft["revision"])

        assert studio.items("release", "lab") == []
        assert (refused.value.code, refused.value.status_code) == ("invalid_workflow", 422)
        assert refused.value.outcome == "rejected"
    finally:
        studio.close()


def test_write_transport_failure_still_has_unknown_outcome():
    client = Client(Transport(OSError("synthetic transport failure")))

    with pytest.raises(StudioRequestError) as failure:
        client.publish("synthetic-workflow", 1)

    assert failure.value.code == "transport_error"
    assert failure.value.outcome == "unknown"
