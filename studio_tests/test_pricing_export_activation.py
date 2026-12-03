"""A draft remains downloadable while release exports require current activation."""

from fastapi.testclient import TestClient

from studio_lab import demo_identities, pricing_demo
from studio_lab.api import create_app
from studio_lab.runtime import Studio
from studio_tests.pricing_fixtures import qualify_pricing_draft
from studio_tests.security_fixtures import enroll_test_principal


def test_contract_and_both_export_languages_follow_current_release_status(tmp_path):
    studio = Studio(tmp_path / "exports.sqlite")
    try:
        demo_identities.seed_demo(studio, "lab")
        spec = pricing_demo.workflow()
        revision = studio.save("lab", spec, 0, actor="analyst")["revision"]
        qualify_pricing_draft(studio, revision)
        release = studio.publish("lab", spec.id, revision, actor="analyst")
        base = f"/api/releases/{release['id']}"
        with TestClient(create_app(studio)) as client:
            enroll_test_principal(client, "developer")
            paths = [
                base + suffix
                for suffix in (
                    "/contract",
                    "/integration",
                    "/integration?language=python",
                    "/integration?language=typescript",
                )
            ]
            for path in paths:
                refused = client.get(path)
                assert refused.status_code == 409 and refused.json()["code"] == "release_inactive"
            studio.activate("lab", release["id"], actor="release-owner")
            for path in paths:
                assert client.get(path).is_success
            studio.quarantine("lab", release["id"], actor="publisher")
            for path in paths:
                assert client.get(path).status_code == 409
        with TestClient(create_app(studio)) as client:
            enroll_test_principal(client, "analyst")
            assert client.get(f"/api/workflows/{spec.id}/bundle").is_success
    finally:
        studio.close()
