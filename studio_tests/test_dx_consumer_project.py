"""Portable integration exports retain exactly the selected immutable release."""

import json
from importlib.resources import files

import pytest
from eva_workflow_sdk import WorkflowBundle, __version__, generate_client
from eva_workflow_sdk.contracts import digest
from eva_workflow_sdk.integration import generate_integration_project, write_integration_project
from eva_workflow_sdk.release_contract import ReleaseContract


@pytest.fixture
def release():
    resource = files("eva_workflow_sdk").joinpath(
        "templates", "human-review", "workflow.bundle.json"
    )
    bundle = WorkflowBundle.load(resource.read_bytes()).content
    material = {
        "spec": bundle.workflow.model_dump(mode="json"),
        "operations": {
            operation.id: operation.model_dump(mode="json") for operation in bundle.operations
        },
        "team": "lab",
    }
    return ReleaseContract.model_validate(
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


@pytest.mark.parametrize(
    ("language", "module", "worker", "guard", "dependency"),
    [
        ("python", "workflow.py", "worker.py", "_REQUIRES_REVIEW = True", "requirements.txt"),
        ("typescript", "workflow.ts", "worker.mjs", "const requiresReview = true;", "package.json"),
    ],
)
def test_export_contains_exact_bound_module_and_review_policy(
    release, tmp_path, language, module, worker, guard, dependency
):
    destination = tmp_path / "integration"
    project = generate_integration_project(release, language)
    assert project[module] == generate_client(release, language)
    assert project["release-contract.json"] == release.dumps()
    assert json.loads(project["consumer-lock.json"]) == release.manifest(__version__)
    assert json.loads(project["example-input.json"]) == release.release.material.spec.example_input
    assert guard in project[worker]
    assert __version__ in project[dependency]
    assert write_integration_project(release, language, destination) == project
    assert {path.name: path.read_text() for path in destination.iterdir()} == project
    with pytest.raises(FileExistsError):
        write_integration_project(release, language, destination)


def test_writer_accepts_an_empty_directory_and_rejects_symlinks(release, tmp_path):
    destination = tmp_path / "empty"
    destination.mkdir()
    link = tmp_path / "link"
    link.symlink_to(destination)
    with pytest.raises(FileExistsError):
        write_integration_project(release, "python", link)
    assert list(destination.iterdir()) == []
    write_integration_project(release, "python", destination)
    assert (destination / "README.md").is_file()
