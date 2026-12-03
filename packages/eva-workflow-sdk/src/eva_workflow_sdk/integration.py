"""Export an offline worker project from an immutable release."""

import json
from importlib.resources import files
from pathlib import Path

from .codegen import TypeLanguage, generate_client
from .release_contract import ReleaseContract

_TEMPLATES = {
    "python": {
        "worker.py": "worker.py.txt",
        "store.py": "store.py.txt",
        "events.py": "events.py.txt",
        "test_worker.py": "test_worker.py.txt",
        "requirements.txt": "requirements.txt",
        "BACKEND.md": "BACKEND.md",
    },
    "typescript": {
        "worker.mjs": "worker.mjs",
        "store.mjs": "store.mjs",
        "events.mjs": "events.mjs",
        "worker.test.mjs": "worker.test.mjs",
        "check-release.mjs": "check-release.mjs",
        "package.json": "package.json",
        "BACKEND.md": "BACKEND.md",
    },
}
# The pricing review refuses a stale source, so its Python project makes each request fresh.
_PRICING_WORKFLOW_ID = "finance-acr-demo-v1"


def _pretty_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=True, indent=2, sort_keys=True, allow_nan=False) + "\n"


def generate_integration_project(
    contract: ReleaseContract, language: TypeLanguage
) -> dict[str, str]:
    """Return all project files as a flat path-to-text mapping."""
    if language not in _TEMPLATES:
        raise ValueError("Choose python or typescript.")
    from . import __version__

    root = files("eva_workflow_sdk").joinpath("templates", "integration")
    source = root.joinpath(language)
    manifest = contract.manifest(__version__)
    extension = "py" if language == "python" else "ts"
    project = {
        f"workflow.{extension}": generate_client(contract, language),
        "release-contract.json": contract.dumps(),
        "consumer-lock.json": _pretty_json(manifest),
        "example-input.json": _pretty_json(contract.release.material.spec.example_input),
    }
    requires_review = any(node.kind == "review" for node in contract.release.material.spec.nodes)
    for name, template in _TEMPLATES[language].items():
        content = source.joinpath(template).read_text(encoding="utf-8")
        project[name] = content.replace("@SDK_VERSION@", __version__)
    if language == "python":
        project["worker.py"] = project["worker.py"].replace(
            "_REQUIRES_REVIEW = False", f"_REQUIRES_REVIEW = {requires_review}"
        )
    else:
        project["worker.mjs"] = project["worker.mjs"].replace(
            "const requiresReview = false;",
            f"const requiresReview = {str(requires_review).lower()};",
        )
    for name, template in (
        ("README.md", "README.md"),
        ("store.sql", "store.sql"),
        (".gitignore", "gitignore.txt"),
    ):
        project[name] = root.joinpath("common", template).read_text(encoding="utf-8")
    if language == "python" and contract.release.workflow_id == _PRICING_WORKFLOW_ID:
        project["pricing_request.py"] = source.joinpath("pricing_request.py.txt").read_text(
            encoding="utf-8"
        )
        project["README.md"] += source.joinpath("PRICING.md").read_text(encoding="utf-8")
    return project


def write_integration_project(
    contract: ReleaseContract, language: TypeLanguage, destination: Path
) -> dict[str, str]:
    """Write the generated files to a new or empty destination."""
    project = generate_integration_project(contract, language)
    created_directory = False
    try:
        destination.mkdir()
        created_directory = True
    except FileExistsError:
        if destination.is_symlink() or not destination.is_dir() or any(destination.iterdir()):
            raise

    created: list[Path] = []
    try:
        for name, content in project.items():
            path = destination / name
            with path.open("x", encoding="utf-8", newline="\n") as stream:
                created.append(path)
                stream.write(content)
    except OSError:
        for path in created:
            path.unlink(missing_ok=True)
        if created_directory and not any(destination.iterdir()):
            destination.rmdir()
        raise
    return project
