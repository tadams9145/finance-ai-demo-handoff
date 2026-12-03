"""Scaffold a local project from SDK-owned data resources."""

from importlib.resources import files
from pathlib import Path

from .bundles import WorkflowBundle

STARTER_BUNDLE = "workflow.bundle.json"
STARTER_REVIEW_CASES = "review-cases.json"
TEMPLATES = ("human-review", "pricing-review")


def init_project(destination: Path, template: str) -> WorkflowBundle:
    if template not in TEMPLATES:
        raise ValueError("Unknown starter template.")
    resources = files("eva_workflow_sdk").joinpath("templates", template)
    payloads = {
        resource.name: resource.read_bytes()
        for resource in resources.iterdir()
        if resource.is_file()
    }
    bundle = WorkflowBundle.load(payloads[STARTER_BUNDLE])
    # A destination can exist only if it is a real, empty directory.
    try:
        destination.mkdir()
    except FileExistsError:
        if destination.is_symlink() or not destination.is_dir() or any(destination.iterdir()):
            raise
    created: list[Path] = []
    try:
        for name, content in sorted(payloads.items()):
            path = destination / name
            with path.open("xb") as stream:
                created.append(path)
                stream.write(content)
    except OSError:
        for path in created:
            path.unlink(missing_ok=True)
        raise
    return bundle
