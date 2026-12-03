"""Build local SDK artifacts with cached tools into a new directory, without network."""

import argparse
import ast
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def runtime_packages() -> list[Path]:
    """Every package of the runtime, so a new one is installed without being listed here."""
    runtime = ROOT / "studio_lab"
    return sorted(path.parent for path in runtime.rglob("__init__.py"))


def run(arguments: list[str], cwd: Path) -> None:
    subprocess.run(arguments, cwd=cwd, check=True, timeout=120)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ui-directory", required=True, type=Path)
    parser.add_argument(
        "--output", required=True, type=Path, help="A new, empty artifact directory"
    )
    args = parser.parse_args()
    ui = args.ui_directory.resolve()
    output = args.output.resolve()
    if not ui.is_relative_to(ROOT):
        parser.error("Use an isolated UI build inside this repository for source fingerprints.")
    if not (ui / "index.html").is_file():
        parser.error("Supply a completed local UI build.")
    if any(path.is_symlink() for path in ui.rglob("*")):
        parser.error("The UI build must not contain symlinks.")
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        parser.error("Choose a new or empty output directory; existing artifacts are preserved.")
    output.mkdir(parents=True, exist_ok=True)
    core = ROOT / "packages/eva-workflow-sdk"
    dev = ROOT / "packages/eva-workflow-dev"
    client = ROOT / "packages/eva-workflow-client"
    version = tomllib.loads((core / "pyproject.toml").read_text())["project"]["version"]
    if (
        tomllib.loads((dev / "pyproject.toml").read_text())["project"]["version"] != version
        or json.loads((client / "package.json").read_text())["version"] != version
    ):
        parser.error("All three package versions must match.")
    if tuple(int(part) for part in version.split(".")) >= (0, 7, 0):
        for source in (ROOT / "studio_lab/__init__.py", core / "src/eva_workflow_sdk/__init__.py"):
            declared = [
                node.value.value
                for node in ast.parse(source.read_text()).body
                if isinstance(node, ast.Assign)
                and isinstance(node.value, ast.Constant)
                and any(
                    isinstance(target, ast.Name) and target.id == "__version__"
                    for target in node.targets
                )
            ]
            if declared != [version]:
                parser.error(f"Source package version must match metadata: {source}")
        run(
            [
                sys.executable,
                str(ROOT / "scripts/build_api_docs.py"),
                "--output",
                str(ui / "api-docs"),
                "--check",
            ],
            ROOT,
        )
    manifest: dict[str, str] = {}
    ui_manifest: dict[str, str] = {}

    def record(source: Path) -> None:
        manifest[str(source.relative_to(ROOT))] = hashlib.sha256(source.read_bytes()).hexdigest()

    ui_sources = [path for path in (ROOT / "studio-ui/src").rglob("*") if path.is_file()]
    # Studio imports the release validator as executable code, not only SDK types.
    ui_sources.extend(path for path in (client / "src").rglob("*.ts") if path.is_file())
    ui_sources.append(client / "package.json")
    ui_sources.extend(
        ROOT / name
        for name in (
            "DESIGN.md",
            "UX-CONTRACT.md",
            "studio-ui/index.html",
            "studio-ui/package.json",
            "studio-ui/package-lock.json",
            "studio-ui/tsconfig.json",
            "studio-ui/vite.config.ts",
        )
    )
    ui_sources.extend(path for path in ui.rglob("*") if path.is_file())
    for source in sorted(ui_sources):
        record(source)
        ui_manifest[str(source.relative_to(ROOT))] = manifest[str(source.relative_to(ROOT))]

    with tempfile.TemporaryDirectory(prefix="eva-sdk-build-") as temporary:
        staging = Path(temporary)
        runtime = staging / "dev"
        package = runtime / "src/studio_lab"
        runtime_sources = ROOT / "studio_lab"
        for source_dir in runtime_packages():
            target_dir = package / source_dir.relative_to(runtime_sources)
            target_dir.mkdir(parents=True)
            for source in sorted(source_dir.glob("*.py")):
                if source.is_symlink() or not source.is_file():
                    parser.error(f"Supply regular Python sources: {source}")
                shutil.copyfile(source, target_dir / source.name)
                record(source)
        shutil.copytree(ui, package / "ui")
        for source in sorted(ui.rglob("*")):
            if source.is_file():
                record(source)
        for name in ("pyproject.toml", "README.md"):
            shutil.copyfile(dev / name, runtime / name)
            record(dev / name)
        for source in sorted(core.rglob("*")):
            if (
                source.is_file()
                and "__pycache__" not in source.parts
                and not any(part.endswith(".egg-info") for part in source.parts)
                and not {"dist", "build"}.intersection(source.relative_to(core).parts)
            ):
                record(source)
        # uv has a built-in backend matching this project's pinned version. --no-cache
        # leaves the workstation's cache untouched; --offline disallows resolution online.
        for project in (core, runtime):
            run(["uv", "build", "--offline", "--no-cache", "--out-dir", str(output)], project)
        # Compile/package in task-owned staging; preserve accepted dist directories.
        staged_client = staging / "client"
        staged_client.mkdir()
        for name in ("package.json", "README.md"):
            shutil.copyfile(client / name, staged_client / name)
        run(
            [
                str(ROOT / "studio-ui/node_modules/.bin/tsc"),
                "-p",
                str(client),
                "--noEmitOnError",
                "--outDir",
                str(staged_client / "dist"),
            ],
            ROOT,
        )
        for source in sorted(client.rglob("*")):
            if (
                source.is_file()
                and "dist" not in source.relative_to(client).parts
                and source.suffix in {".ts", ".js", ".json", ".md"}
            ):
                record(source)
        run(
            [
                "npm",
                "--cache",
                str(staging / "npm-cache"),
                "pack",
                "--offline",
                "--ignore-scripts",
                "--pack-destination",
                str(output),
            ],
            staged_client,
        )
    archives = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(output.iterdir())
        if path.is_file() and path.name.endswith((".whl", ".tar.gz", ".tgz"))
    }
    (output / "SHA256SUMS").write_text(
        "".join(f"{checksum}  {name}\n" for name, checksum in archives.items())
    )
    record(Path(__file__).resolve())
    if (ROOT / "scripts/build_api_docs.py").is_file():
        record(ROOT / "scripts/build_api_docs.py")
    (output / "ui-build-manifest.json").write_text(json.dumps(ui_manifest, indent=2) + "\n")
    (output / "build-manifest.json").write_text(
        json.dumps(
            {
                "version": version,
                "sources": manifest,
                "artifacts": archives,
                "network": "offline",
                "builder": "uv 0.11.16 built-in backend; local tsc and npm pack",
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
