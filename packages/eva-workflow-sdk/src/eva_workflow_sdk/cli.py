"""Offline authoring commands. Files are JSON; no executable plugins are loaded."""

import argparse
import json
from pathlib import Path

from .bundles import BundleContent, WorkflowBundle, compatibility
from .contracts import Operation, loads_document


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser(
        "validate", help="Validate a portable workflow bundle without executing it"
    )
    validate.add_argument("bundle", type=Path)
    pack = commands.add_parser(
        "pack", help="Validate bundle content JSON and add its content digest"
    )
    pack.add_argument("content", type=Path)
    pack.add_argument("output", type=Path)
    compare = commands.add_parser("compare", help="Compare two operation contracts conservatively")
    compare.add_argument("before", type=Path)
    compare.add_argument("after", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            bundle = WorkflowBundle.load(args.bundle.read_bytes())
            result = {
                "valid": True,
                "workflow": bundle.content.workflow.id,
                "digest": bundle.digest,
                "operations": len(bundle.content.operations),
                "tests": len(bundle.content.tests),
                "executed": False,
            }
        elif args.command == "pack":
            content = BundleContent.model_validate(loads_document(args.content.read_bytes()))
            bundle = WorkflowBundle.build(content.workflow, content.operations, content.tests)
            with args.output.open("x", encoding="utf-8") as output:
                output.write(bundle.dumps())
            result = {"valid": True, "digest": bundle.digest, "executed": False}
        else:
            before = Operation.model_validate(loads_document(args.before.read_bytes()))
            after = Operation.model_validate(loads_document(args.after.read_bytes()))
            result = compatibility(before, after)
        print(json.dumps(result, sort_keys=True))
        return 0 if result.get("compatible", True) else 2
    except (OSError, ValueError, TypeError, RecursionError):
        print(
            json.dumps(
                {
                    "valid": False,
                    "code": "invalid_document",
                    "message": "Check the input JSON, contracts and digest. Output files must be new.",
                }
            )
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
