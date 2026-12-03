"""Publish and submission refusals and ambiguous write failures through the public SDK."""

from contextlib import ExitStack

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
        code = "synthetic-developer-code"
        app = create_app(studio, fixture_access={code: ("lab", "developer")})
        with TestClient(app) as transport:
            developer = Client(transport)
            developer.sign_in_fixture(code)
            spec = make_bundle().content.workflow.model_copy(update={"edges": []})
            draft = developer.save(spec, 0)

            with pytest.raises(StudioRequestError) as refused:
                developer.publish(spec.id, draft["revision"])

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


INACTIVE = "This version, or a version it uses, is not active. Ask a release owner to check it."


def _supplier_release(studio, stack):
    """Publish the supplier example without activating it; return its clients and release."""
    seed_demo(studio, "lab")
    codes = {role: f"synthetic-{role}-code" for role in ("developer", "release-owner", "requester")}
    app = create_app(studio, fixture_access={code: ("lab", role) for role, code in codes.items()})
    clients = {}
    for role, code in codes.items():
        client = Client(stack.enter_context(TestClient(app)))
        client.sign_in_fixture(code)
        clients[role] = client
    bundle = make_bundle()
    workflow = bundle.content.workflow
    draft = clients["developer"].import_bundle(bundle)
    for operation in bundle.content.operations:
        clients["release-owner"].approve(operation.id)
    release = clients["developer"].publish(workflow.id, draft["revision"])
    return clients, release["id"], workflow.example_input


def test_inactive_release_submission_names_the_problem_and_creates_no_run(tmp_path):
    studio = Studio(tmp_path / "inactive.sqlite")
    try:
        with ExitStack() as stack:
            clients, release_id, inputs = _supplier_release(studio, stack)

            with pytest.raises(StudioRequestError) as refused:
                clients["requester"].submit_run(release_id, inputs, key="inactive-release-0001")

        assert studio.items("run", "lab") == []
        assert (refused.value.code, refused.value.status_code) == ("release_inactive", 409)
        assert refused.value.outcome == "rejected"
        assert str(refused.value).startswith(INACTIVE)
    finally:
        studio.close()


def test_retry_after_suspension_returns_the_saved_run(tmp_path):
    """An accepted request key names its run even after the version is suspended."""
    studio = Studio(tmp_path / "suspended.sqlite")
    try:
        with ExitStack() as stack:
            clients, release_id, inputs = _supplier_release(studio, stack)
            clients["release-owner"].activate(release_id)
            accepted = clients["requester"].submit_run(release_id, inputs, key="accepted-key-0001")
            clients["release-owner"].quarantine(release_id)

            retried = clients["requester"].submit_run(release_id, inputs, key="accepted-key-0001")
            with pytest.raises(StudioRequestError) as refused:
                clients["requester"].submit_run(release_id, inputs, key="new-key-after-0001")

        assert retried.id == accepted.id
        assert [run["id"] for run in studio.items("run", "lab")] == [accepted.id]
        assert refused.value.code == "release_inactive"
        assert refused.value.outcome == "rejected"
    finally:
        studio.close()
