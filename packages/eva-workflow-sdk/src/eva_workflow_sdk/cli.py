"""Author, inspect, and rehearse synthetic EVA workflows locally."""

import argparse
import json
from importlib.util import find_spec
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import __version__
from .bundles import BundleContent, WorkflowBundle, compatibility
from .contracts import Operation, loads_document
from .starter import STARTER_BUNDLE, STARTER_REVIEW_CASES, TEMPLATES, init_project
from .testkit import ReviewSuite

_RUNTIME_INSTALL = "Install the matching eva-workflow-dev wheel in this Python environment."
_RUNTIME_DEPENDENCIES = (
    "studio_lab",
    "fastapi",
    "httpx",
    "langgraph",
    "langchain_core",
    "langsmith",
)


class _CommandError(Exception):
    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message


def _read(path: Path) -> bytes:
    try:
        with path.open("rb") as stream:
            return stream.read(65537)
    except OSError:
        raise _CommandError("input_unreadable", "Use an existing, readable input file.") from None


def _bundle(path: Path) -> WorkflowBundle:
    try:
        return WorkflowBundle.load(_read(path))
    except ValueError:
        raise _CommandError(
            "invalid_bundle",
            "Check the bundle's workflow, operation contracts, tests and content digest. "
            "Use eva-workflow pack to recompute the digest after editing bundle content.",
        ) from None


def _write(path: Path, content: str) -> None:
    try:
        with path.open("x", encoding="utf-8") as output:
            output.write(content)
    except FileExistsError:
        raise _CommandError("output_exists", "Choose a new output file.") from None


def _runtime_status() -> tuple[list[str], Path | None]:
    missing = [module for module in _RUNTIME_DEPENDENCIES if find_spec(module) is None]
    spec = find_spec("studio_lab")
    if spec is None or spec.origin is None:
        return missing, None
    package = Path(spec.origin).parent
    for candidate in (package / "ui", package.parent / "studio-ui" / "dist"):
        if (candidate / "index.html").is_file():
            return missing, candidate
    return missing, None


def _doctor() -> dict[str, Any]:
    missing, ui = _runtime_status()
    return {
        "sdk_version": __version__,
        "authoring": "ready",
        "test": "unavailable" if missing else "ready",
        "dev": "ready" if not missing and ui else "unavailable",
        "missing_runtime_modules": missing,
        "ui_available": ui is not None,
        "next_steps": (
            [_RUNTIME_INSTALL]
            if missing
            else ([] if ui else ["Pass --ui-directory with a compatible Studio UI build."])
        ),
    }


def _require_runtime() -> Path | None:
    missing, ui = _runtime_status()
    if missing:
        raise _CommandError("runtime_unavailable", _RUNTIME_INSTALL)
    return ui


def _test(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    bundle = _bundle(args.bundle)
    suite = None
    suite_path = args.review_cases
    if suite_path is None and args.bundle.name == STARTER_BUNDLE:
        companion = args.bundle.with_name(STARTER_REVIEW_CASES)
        if companion.is_file():
            suite_path = companion
    if suite_path:
        try:
            suite = ReviewSuite.load(_read(suite_path), bundle)
        except (ValueError, TypeError, RecursionError):
            raise _CommandError(
                "invalid_review_cases",
                "Check review case names, inputs and outcomes. Stale-evidence cases require "
                "an operation and an evidence age limit shorter than the review expiry.",
            ) from None
    _require_runtime()
    try:
        from studio_lab.offline import offline_guard

        with offline_guard() as attempts:
            from studio_lab.developer_tools import run_rehearsal

            report = run_rehearsal(bundle, suite)
            report["forbidden_attempts"] = len(attempts)
            report["passed"] = report["passed"] and not attempts
    except ImportError:
        raise _CommandError("runtime_unavailable", _RUNTIME_INSTALL) from None
    except Exception:
        raise _CommandError(
            "rehearsal_failed",
            "Check the bundle's operation IDs and fixtures against the local runtime.",
        ) from None
    return report, 0 if report["passed"] else 1


def _dev(args: argparse.Namespace) -> None:
    if not 1024 <= args.port <= 65535:
        raise _CommandError("invalid_port", "Choose a loopback port between 1024 and 65535.")
    default_ui = _require_runtime()
    ui = args.ui_directory or default_ui
    if ui is None or not (ui / "index.html").is_file():
        raise _CommandError(
            "ui_unavailable", "Pass --ui-directory with a compatible Studio UI build."
        )
    bundle_path = args.bundle
    if bundle_path is None and Path(STARTER_BUNDLE).is_file():
        bundle_path = Path(STARTER_BUNDLE)
    bundle = _bundle(bundle_path) if bundle_path is not None else None
    try:
        from studio_lab.server import DevServerError, run_server
    except ImportError:
        raise _CommandError("runtime_unavailable", _RUNTIME_INSTALL) from None
    try:
        run_server(
            args.port, ui, args.database, review_fixtures=True, new_database=True, bundle=bundle
        )
    except DevServerError as error:
        raise _CommandError(error.code, error.message) from None


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate", help="Validate a bundle without executing it")
    validate.add_argument("bundle", type=Path)
    pack = commands.add_parser("pack", help="Validate bundle content and add its digest")
    pack.add_argument("content", type=Path)
    pack.add_argument("output", type=Path)
    compare = commands.add_parser("compare", help="Compare two operation contracts conservatively")
    compare.add_argument("before", type=Path)
    compare.add_argument("after", type=Path)
    diff = commands.add_parser("diff", help="Describe the differences between two workflow bundles")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    diff.add_argument("--json", action="store_true", help="Emit structured changes")
    generate = commands.add_parser("generate-types", help="Generate Python or TypeScript SDK types")
    generate.add_argument("bundle", type=Path)
    generate.add_argument("--language", choices=("python", "typescript"), required=True)
    generate.add_argument("--output", type=Path, help="Write a new file instead of stdout")
    init = commands.add_parser("init", help="Create a synthetic starter in an empty directory")
    init.add_argument("path", type=Path)
    init.add_argument("--template", choices=TEMPLATES, default="human-review")
    commands.add_parser("doctor", help="Report the local SDK, runtime and Studio UI readiness")
    test = commands.add_parser(
        "test", help="Run deterministic synthetic rehearsals without a listener"
    )
    test.add_argument("bundle", type=Path, nargs="?", default=Path(STARTER_BUNDLE))
    test.add_argument("--review-cases", type=Path)
    dev = commands.add_parser("dev", help="Run a synthetic foreground Studio on 127.0.0.1")
    dev.add_argument("--port", type=int, required=True)
    dev.add_argument("--ui-directory", type=Path)
    dev.add_argument("--database", type=Path, help="New database file; default is temporary")
    dev.add_argument("--bundle", type=Path, help="Bundle to import as a draft on startup")
    return parser


def _authoring(args: argparse.Namespace) -> dict[str, Any]:
    if args.command == "validate":
        bundle = _bundle(args.bundle)
        return {
            "valid": True,
            "workflow": bundle.content.workflow.id,
            "digest": bundle.digest,
            "operations": len(bundle.content.operations),
            "tests": len(bundle.content.tests),
            "executed": False,
        }
    if args.command == "pack":
        content = BundleContent.model_validate(loads_document(_read(args.content)))
        bundle = WorkflowBundle.build(content.workflow, content.operations, content.tests)
        _write(args.output, bundle.dumps())
        return {"valid": True, "digest": bundle.digest, "executed": False}
    if args.command == "compare":
        before = Operation.model_validate(loads_document(_read(args.before)))
        after = Operation.model_validate(loads_document(_read(args.after)))
        return compatibility(before, after)
    if args.command == "init":
        try:
            bundle = init_project(args.path, args.template)
        except FileExistsError:
            raise _CommandError(
                "destination_exists", "Choose a new or empty starter directory."
            ) from None
        return {"created": True, "template": args.template, "workflow": bundle.content.workflow.id}
    return _doctor()


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "diff":
            from .workflow_diff import compare_workflows, format_workflow_diff

            diff = compare_workflows(_bundle(args.before), _bundle(args.after))
            if args.json:
                print(diff.model_dump_json())
            else:
                print(format_workflow_diff(diff))
            return 0
        if args.command == "generate-types":
            from .codegen import generate_types

            generated = generate_types(_bundle(args.bundle), args.language)
            if args.output is None:
                print(generated, end="")
            else:
                _write(args.output, generated)
            return 0
        if args.command == "dev":
            _dev(args)
            return 0
        if args.command == "test":
            report, code = _test(args)
            print(json.dumps(report, sort_keys=True))
            return code
        result = _authoring(args)
        print(json.dumps(result, sort_keys=True))
        return 0 if result.get("compatible", True) else 2
    except _CommandError as error:
        report = {"valid": False, "code": error.code, "message": error.message}
    except ValidationError as error:
        report = {
            "valid": False,
            "code": "invalid_document",
            "message": "Check the required fields, field types and graph in the input JSON.",
            "error_count": error.error_count(),
        }
    except OSError:
        report = {
            "valid": False,
            "code": "local_io_failed",
            "message": "Check local file permissions, parent directories and port availability.",
        }
    except (ValueError, TypeError, RecursionError):
        report = {
            "valid": False,
            "code": "invalid_document",
            "message": "Check JSON size, contracts and digest.",
        }
    print(json.dumps(report, sort_keys=True))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
