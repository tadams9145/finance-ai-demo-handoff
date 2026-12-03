#!/usr/bin/env python3
"""Run the pinned frontend-design-premium static audit with a cursor repair."""

from __future__ import annotations

import argparse
import hashlib
import io
import sys
from contextlib import redirect_stdout
from pathlib import Path
from types import ModuleType

UPSTREAM_VERSION = "1.4.0"
UPSTREAM_SHA256 = "67fd35597c85a2f37dd3c566f0bd79768cbe059114edcf28074fc5afa3e0ce68"
UPSTREAM_PATH = (
    Path.home()
    / ".codex/plugins/cache/openai-curated-remote/frontend-design-premium"
    / UPSTREAM_VERSION
    / "skills/frontend-design-premium/scripts/audit_project.py"
)
DEFAULT_CONFIG = (
    Path(__file__).resolve().parents[1] / "provenance/finance-acr-qualification/audit-config.json"
)


def load_auditor(path: Path) -> ModuleType:
    source = path.read_bytes()
    actual = hashlib.sha256(source).hexdigest()
    if actual != UPSTREAM_SHA256:
        raise ValueError(
            f"{path} has SHA-256 {actual}. Expected {UPSTREAM_SHA256} "
            f"for frontend-design-premium {UPSTREAM_VERSION}."
        )

    # Match the consuming branch's prefix. Otherwise the lookahead can return
    # the same slash that the consuming branch already rejected.
    source = source.replace(
        b"is_regex_literal_start(text, offset, start)",
        b"is_regex_literal_start(text, offset)",
        1,
    )
    auditor = ModuleType("_eva_frontend_audit_upstream")
    auditor.__file__ = str(path)
    sys.modules[auditor.__name__] = auditor
    exec(compile(source, str(path), "exec"), auditor.__dict__)
    return auditor


def audit_exit_code(result: object) -> int:
    if not isinstance(result, int):
        raise TypeError("The pinned audit returned a non-integer exit code.")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        usage="%(prog)s [--upstream FILE] PROJECT_ROOT --mode {strict,report} [audit options]",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--upstream",
        type=Path,
        default=UPSTREAM_PATH,
        metavar="FILE",
        help=f"local audit_project.py from frontend-design-premium {UPSTREAM_VERSION}",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG,
        metavar="FILE",
        help="audit manifest (default: Studio and Finance Review Desk qualification)",
    )
    parser.add_argument("--output", type=Path, metavar="FILE", help="also write a new report FILE")
    parser.add_argument("--no-write", action="store_true", help="print the report only (default)")
    args, audit_args = parser.parse_known_args(argv)
    output_path = None if args.no_write else args.output
    if output_path is not None and (output_path.is_symlink() or output_path.exists()):
        parser.error(f"Audit report path already exists: {output_path}")
    if not args.config.is_file():
        parser.error(f"Audit manifest is missing: {args.config}")
    try:
        auditor = load_auditor(args.upstream)
    except (OSError, ValueError) as error:
        parser.error(f"{error} Pass --upstream with the pinned local audit_project.py.")
    audit_args.extend(["--config", str(args.config), "--no-write"])
    if output_path is None:
        return audit_exit_code(auditor.main(audit_args))

    capture = io.StringIO()
    with redirect_stdout(capture):
        status = audit_exit_code(auditor.main(audit_args))
    report = capture.getvalue()
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("x", encoding="utf-8") as output:
            output.write(report)
    except OSError as error:
        parser.error(f"Cannot create audit report: {error}")
    sys.stdout.write(report)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
