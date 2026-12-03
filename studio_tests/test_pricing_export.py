"""The exported Python project for the active pricing review works as a caller, once."""

import importlib
import io
import json
import sqlite3
import sys
import unittest
from datetime import UTC, datetime
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

import pytest
from eva_workflow_sdk import Client, DecisionRequest
from eva_workflow_sdk.integration import generate_integration_project
from fastapi.testclient import TestClient

from scripts.pricing_export_check import external_hosts, extract_archive, write_project
from studio_lab import demo_identities, finance, pricing_demo
from studio_lab.api import create_app
from studio_lab.runtime import Studio
from studio_tests.pricing_fixtures import qualify_pricing_draft
from studio_tests.security_fixtures import enroll_test_principal

DEVELOPER = "synthetic-developer-access-code"
REVIEWER = "synthetic-reviewer-access-code"
KEY = "pricing-export-001"
GENERATED = ("worker", "store", "events", "workflow", "pricing_request", "test_worker")
BASE_FILES = {
    "workflow.py",
    "release-contract.json",
    "consumer-lock.json",
    "example-input.json",
    "worker.py",
    "store.py",
    "events.py",
    "test_worker.py",
    "requirements.txt",
    "BACKEND.md",
    "README.md",
    "store.sql",
    ".gitignore",
}


@pytest.fixture
def exported(tmp_path, monkeypatch):
    """Export the activated pricing review through the real app and unpack the download."""
    studio = Studio(tmp_path / "studio.sqlite")
    demo_identities.seed_demo(studio, "lab")
    app = create_app(
        studio, fixture_access={DEVELOPER: ("lab", "developer"), REVIEWER: ("lab", "reviewer")}
    )

    class Served(TestClient):
        """Runs queued work after each request, as the server's worker thread does."""

        def request(self, *args, **kwargs):
            response = super().request(*args, **kwargs)
            while studio.work_next():
                pass
            return response

    spec = pricing_demo.workflow()
    revision = studio.save("lab", spec, 0, actor="analyst")["revision"]
    qualify_pricing_draft(studio, revision)
    release = studio.publish("lab", spec.id, revision, actor="analyst")
    studio.activate("lab", release["id"], actor="release-owner")

    browser = TestClient(app)
    enroll_test_principal(browser, "developer")
    response = browser.get(f"/api/releases/{release['id']}/integration?language=python")
    assert response.status_code == 200
    files = response.json()["files"]

    # The UI stores the server's files unchanged in a ZIP; unpack that as an engineer would.
    archive = tmp_path / "download.zip"
    with ZipFile(archive, "w", ZIP_STORED) as bundle:
        for name, text in files.items():
            bundle.writestr(ZipInfo(name), text)
    project = tmp_path / "project"
    assert extract_archive(archive, project) == files

    monkeypatch.syspath_prepend(str(project))
    for name in GENERATED:
        sys.modules.pop(name, None)
    try:
        yield {
            "studio": studio,
            "release": release,
            "files": files,
            "project": project,
            "open": lambda origin: Client(Served(app)),
        }
    finally:
        for name in GENERATED:
            sys.modules.pop(name, None)
        studio.close()


def _command(exported, module, *arguments, code=DEVELOPER):
    database = str(exported["project"] / "worker.sqlite")
    return importlib.import_module(module).main(
        ["--origin", "http://127.0.0.1:8787", "--database", database, *arguments],
        identity=io.StringIO(code + "\n"),
        open_client=exported["open"],
    )


def _approve(exported, review_id):
    with exported["open"]("") as reviewer:
        reviewer.sign_in_fixture(REVIEWER)
        record = reviewer.get_review(review_id)
        assert record.packet.fields["ai_summary"] and record.status == "pending"
        return reviewer.decide_review(
            record.packet.id,
            DecisionRequest(
                packet_digest=record.packet_digest,
                decision="approve",
                reason="Checked the synthetic findings.",
                idempotency_key="export-decision-001",
            ),
        )


def _rows(exported, table):
    with sqlite3.connect(exported["project"] / "worker.sqlite") as db:
        return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_pricing_export_adds_only_a_fresh_request_command(exported):
    files, release = exported["files"], exported["release"]
    with exported["open"]("") as developer:
        developer.sign_in_fixture(DEVELOPER)
        contract = developer.get_release_contract(release["id"])
    assert files == generate_integration_project(contract, "python")
    assert set(files) == BASE_FILES | {"pricing_request.py"}
    assert "_REQUIRES_REVIEW = True" in files["worker.py"]
    assert "pricing_request.py" in files["README.md"]
    assert external_hosts(files) == set()
    assert not any(code in text for code in (DEVELOPER, REVIEWER) for text in files.values())
    suite = unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module("test_worker"))
    assert suite.countTestCases() == 2
    assert unittest.TextTestRunner(stream=io.StringIO()).run(suite).wasSuccessful()


def test_exported_worker_submits_fresh_request_and_consumes_the_approval_once(exported):
    studio, project = exported["studio"], exported["project"]
    started = datetime.now(UTC)
    waiting = _command(exported, "pricing_request", "--key", KEY)
    assert waiting["state"] == "awaiting_review" and not waiting["effect_recorded"]
    run_id, acr_id = waiting["run_id"], waiting["acr_id"]

    # The request and its citation were made at execution; the exported example stays static.
    static = json.loads(exported["files"]["example-input.json"])["dossier"]
    dossier = studio.view("lab", run_id)["inputs"]["dossier"]
    assert dossier["acr_id"] == acr_id != static["acr_id"]
    assert 0 <= (datetime.fromisoformat(dossier["source_as_of"]) - started).total_seconds() < 2
    header = dossier["documents"][0]["text"].split("\n")[0].split("|")
    assert header[1] == acr_id and header[5] == dossier["source_as_of"] != static["source_as_of"]
    case = finance.read_case(studio, "lab", "developer", acr_id)
    assert case.generation == 1 and case.source_fresh and case.dossier.model_dump() == dossier

    # A restarted process with the same key reopens the saved intent and admits nothing new.
    again = _command(exported, "pricing_request", "--key", KEY)
    assert (again["run_id"], again["acr_id"], again["state"]) == (run_id, acr_id, "awaiting_review")
    assert not _command(exported, "worker", "consume", "--key", KEY)["effect_recorded"]
    assert _rows(exported, "effects") == 0

    decided = _approve(exported, waiting["review_id"])
    assert decided.status == "approved" and decided.decision.reviewer == "reviewer"
    assert decided.packet.submitter == "developer"

    consumed = _command(exported, "worker", "consume", "--key", KEY)
    assert consumed["state"] == "completed" and consumed["approved"]
    assert consumed["effect_recorded"] and consumed["run_id"] == run_id
    for action in ("consume", "replay", "consume"):
        repeated = _command(exported, "worker", action, "--key", KEY)
        assert repeated["run_id"] == run_id and not repeated["effect_recorded"]
    assert _command(exported, "pricing_request", "--key", KEY)["run_id"] == run_id
    assert _rows(exported, "effects") == _rows(exported, "intents") == 1
    with sqlite3.connect(project / "worker.sqlite") as db:
        saved = json.loads(db.execute("SELECT fields FROM effects").fetchone()[0])
    result = studio.view("lab", run_id)["result"]
    assert saved == result["fields"] and "ai_summary" not in saved
    assert saved["route"]["action"] == "route"
    assert len(studio.items("run", "lab")) == len(studio.items("finance_disposition", "lab")) == 1
    assert len(studio.items("finance_case", "lab")) == 1

    for path in filter(Path.is_file, project.rglob("*")):
        content = path.read_bytes()
        assert DEVELOPER.encode() not in content and REVIEWER.encode() not in content


def test_interrupted_request_is_re_registered_and_replayed_without_a_duplicate(exported):
    studio = exported["studio"]
    request = importlib.import_module("pricing_request")
    store = importlib.import_module("store").Store(exported["project"] / "worker.sqlite")
    try:
        # The process stopped after saving its intent, before the case or the run existed.
        inputs = request.fresh_request(json.loads(exported["files"]["example-input.json"]))
        store.claim(KEY, inputs)
    finally:
        store.close()
    assert not studio.items("finance_case", "lab")

    unknown = _command(exported, "pricing_request", "--key", KEY)
    assert unknown == {
        "state": "unknown",
        "request_key": KEY,
        "acr_id": inputs["dossier"]["acr_id"],
    }
    assert len(studio.items("finance_case", "lab")) == 1 and not studio.items("run", "lab")

    replayed = _command(exported, "worker", "replay", "--key", KEY)
    assert replayed["state"] == "awaiting_review"
    assert _command(exported, "pricing_request", "--key", KEY)["run_id"] == replayed["run_id"]
    assert len(studio.items("run", "lab")) == len(studio.items("finance_case", "lab")) == 1
    assert studio.view("lab", replayed["run_id"])["inputs"] == inputs


def test_other_exports_keep_their_files(exported):
    from importlib.resources import files as resources

    from eva_workflow_sdk import WorkflowBundle
    from eva_workflow_sdk.contracts import digest
    from eva_workflow_sdk.release_contract import ReleaseContract

    bundle = WorkflowBundle.load(
        resources("eva_workflow_sdk")
        .joinpath("templates", "human-review", "workflow.bundle.json")
        .read_bytes()
    ).content
    material = {
        "spec": bundle.workflow.model_dump(mode="json"),
        "operations": {part.id: part.model_dump(mode="json") for part in bundle.operations},
        "team": "lab",
    }
    contract = ReleaseContract.model_validate(
        {
            "schema_version": 1,
            "release": {
                "id": "rel_" + "f" * 24,
                "workflow_id": bundle.workflow.id,
                "version": 2,
                "digest": digest(material),
                "material": material,
                "created_at": "2026-11-12T12:00:00Z",
            },
        }
    )
    other = generate_integration_project(contract, "python")
    assert set(other) == BASE_FILES
    common = resources("eva_workflow_sdk").joinpath("templates", "integration", "common")
    assert other["README.md"] == common.joinpath("README.md").read_text(encoding="utf-8")
    pricing = exported["files"]
    assert pricing["README.md"].startswith(other["README.md"])
    assert all(pricing[name] == other[name] for name in ("store.py", "events.py", "store.sql"))
    assert "pricing_request" not in "".join(generate_integration_project(contract, "typescript"))


@pytest.mark.parametrize(
    "name",
    ["../escape.py", "/absolute.py", "nested/../../escape.py", "worker.py/", "a\\b.py", "CON.py"],
)
def test_archive_entries_cannot_leave_the_project_folder(tmp_path, name):
    archive = tmp_path / "unsafe.zip"
    with ZipFile(archive, "w", ZIP_STORED) as bundle:
        bundle.writestr(ZipInfo("README.md"), "synthetic")
        bundle.writestr(ZipInfo(name), "synthetic")
    with pytest.raises(ValueError, match="invalid file entry"):
        extract_archive(archive, tmp_path / "project")
    assert not (tmp_path / "project").exists() and not (tmp_path / "escape.py").exists()


def test_archive_refuses_links_duplicates_and_occupied_folders(tmp_path):
    link = ZipInfo("link.py")
    link.external_attr = 0o120777 << 16
    for label, entries in (
        ("link", [(link, "worker.py")]),
        ("duplicate", [(ZipInfo("Worker.py"), "a"), (ZipInfo("worker.py"), "b")]),
        ("binary", [(ZipInfo("worker.py"), b"\xff\xfe")]),
    ):
        archive = tmp_path / f"{label}.zip"
        with ZipFile(archive, "w", ZIP_STORED) as bundle:
            for info, content in entries:
                bundle.writestr(info, content)
        with pytest.raises(ValueError, match="invalid file entry"):
            extract_archive(archive, tmp_path / label)
        assert not (tmp_path / label).exists()
    occupied = tmp_path / "occupied"
    occupied.mkdir()
    (occupied / "kept.txt").write_text("kept")
    with pytest.raises(FileExistsError):
        write_project({"README.md": "synthetic"}, occupied)
    assert [path.name for path in occupied.iterdir()] == ["kept.txt"]
