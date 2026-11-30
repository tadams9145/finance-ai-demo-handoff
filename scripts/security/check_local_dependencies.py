"""Offline preflight: internal distributions must resolve only inside this checkout."""

import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INTERNAL = {
    "eva-workflow-sdk": "packages/eva-workflow-sdk",
    "eva-workflow-dev": "packages/eva-workflow-dev",
    "eva-finance-desk": "apps/finance-review-desk/backend",
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def check(root: Path = ROOT) -> None:
    config = tomllib.loads((root / "pyproject.toml").read_text())
    uv = config.get("tool", {}).get("uv", {})
    members = uv.get("workspace", {}).get("members", [])
    sources = uv.get("sources", {})
    for name, relative in INTERNAL.items():
        require(relative in members, f"{name}: missing local workspace member")
        require(sources.get(name) == {"workspace": True}, f"{name}: missing local source")
        require(
            (root / relative).resolve().is_relative_to(root.resolve()), "Source escapes checkout"
        )
    sdk = tomllib.loads((root / INTERNAL["eva-workflow-sdk"] / "pyproject.toml").read_text())
    finance = tomllib.loads((root / INTERNAL["eva-finance-desk"] / "pyproject.toml").read_text())
    require(
        f"eva-workflow-sdk=={sdk['project']['version']}" in finance["project"]["dependencies"],
        "Finance SDK pin does not match the local SDK",
    )
    lock = tomllib.loads((root / "uv.lock").read_text())
    locked = {p["name"]: p for p in lock["package"]}
    for name, relative in INTERNAL.items():
        require(
            locked.get(name, {}).get("source") == {"editable": relative},
            f"{name}: lock is missing a local editable source",
        )
    template = root / "packages/eva-workflow-sdk/src/eva_workflow_sdk/templates/integration"
    npm = json.loads((template / "typescript/package.json").read_text())
    require(
        npm["dependencies"]["@eva/workflow-client"].startswith("file:"),
        "TypeScript consumer can resolve internal package from a registry",
    )
    requirements = (template / "python/requirements.txt").read_text().splitlines()
    require("--no-index" in requirements, "Python consumer must forbid registry resolution")


if __name__ == "__main__":
    check()
    print("PASS: internal package sources are local; consumer installs fail closed")
