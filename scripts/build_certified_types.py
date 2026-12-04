"""Write the certified types that reserve a workflow ID into the SDK as package data.

A workflow with a reserved ID is governed by its type wherever it is checked, so the SDK
ships those definitions and needs no Studio to read them. The Studio's type packs are the
source. Run this after a pack changes; never edit the shipped file by hand.
"""

import argparse
import json
from importlib import import_module
from pathlib import Path
from pkgutil import iter_modules

from eva_workflow_sdk.certified_types import CertifiedType

from studio_lab import packs

ROOT = Path(__file__).resolve().parents[1]
SHIPPED = ROOT / "packages/eva-workflow-sdk/src/eva_workflow_sdk/certified_types.json"


def reserving() -> list[CertifiedType]:
    """Each pack's type that reserves a workflow ID, in the order the Studio offers them.

    The pack modules are read directly. `type_packs.packs()` holds every pack to the SDK's
    check, which reads the shipped file, so a pack whose graphs have moved on from that file
    is refused there before this script could rewrite it.
    """
    names = sorted(module.name for module in iter_modules(packs.__path__))
    found = [import_module(f"{packs.__name__}.{name}").PACK.descriptor for name in names]
    return [kind for kind in found if kind.workflow_id is not None]


def shipped_text() -> str:
    """The exact text of the shipped file, from the types this Studio offers now."""
    definitions = [kind.document() for kind in reserving()]
    document = {"generated_by": "scripts/build_certified_types.py", "types": definitions}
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
