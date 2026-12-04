"""Write the certified types that reserve a workflow ID into the SDK as package data.

A workflow with a reserved ID is governed by its type wherever it is checked, so the SDK
ships those definitions and needs no Studio to read them. The Studio's type packs are the
source. Run this after a pack changes; never edit the shipped file by hand.
"""

import argparse
import json
from pathlib import Path

from studio_lab import type_packs

ROOT = Path(__file__).resolve().parents[1]
SHIPPED = ROOT / "packages/eva-workflow-sdk/src/eva_workflow_sdk/certified_types.json"


def shipped_text() -> str:
    """The exact text of the shipped file, from the types this Studio offers now."""
    reserving = [
        pack.descriptor.document() for pack in type_packs.packs() if pack.descriptor.workflow_id
    ]
    document = {"generated_by": "scripts/build_certified_types.py", "types": reserving}
    return json.dumps(document, ensure_ascii=True, indent=2, sort_keys=True, allow_nan=False) + "\n"


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=SHIPPED)
    parser.add_argument(
        "--check", action="store_true", help="Fail if the file differs; write nothing"
    )
    args = parser.parse_args(arguments)
    expected = shipped_text()
    if args.check:
        current = args.output.read_text(encoding="utf-8") if args.output.is_file() else None
        drift = [args.output.name] if current != expected else []
        print(json.dumps({"schema_version": 1, "drift": drift}))
        return int(bool(drift))
    args.output.write_text(expected, encoding="utf-8", newline="\n")
    print(json.dumps({"output": str(args.output), "types": len(json.loads(expected)["types"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
