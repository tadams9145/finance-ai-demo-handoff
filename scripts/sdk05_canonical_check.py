"""Compare compiled TypeScript digest inputs with Python's canonical JSON offline."""

import argparse
import json
import math
import random
import struct
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CANONICAL = ROOT / "packages/eva-workflow-client/dist/canonical.js"
JAVASCRIPT = """
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
const { canonicalJson, parseWireJson } = await import(pathToFileURL(process.argv[1]).href);
process.stdout.write(canonicalJson(parseWireJson(readFileSync(0, "utf8"))));
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node", default="node", help="Node 22 or newer executable")
    parser.add_argument(
        "--canonical",
        type=Path,
        default=DEFAULT_CANONICAL,
        help="Compiled canonical.js, including from an installed package",
    )
    args = parser.parse_args()
    if not args.canonical.is_file():
        parser.error("Compile the TypeScript SDK before running this comparison.")

    values: list[int | float] = [
        0,
        -0.0,
        1,
        1.0,
        1e-4,
        1e-5,
        1e-6,
        1e-7,
        5e-324,
        9007199254740991.0,
    ]
    rng = random.Random(505)
    for _ in range(100000):
        number = struct.unpack(">d", rng.getrandbits(64).to_bytes(8, "big"))[0]
        if math.isfinite(number) and abs(number) <= 2**53 - 1:
            values.append(number)

    corpus = {
        "numbers": values,
        "unicode": {"10": "café\x7f🧪", "2": "\t\n\r", "\ue000": 1, "\U00010000": 1.0},
    }
    expected = json.dumps(corpus, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    actual = subprocess.check_output(
        [args.node, "--input-type=module", "-e", JAVASCRIPT, str(args.canonical.resolve())],
        input=expected,
        timeout=15,
    )
    if actual != expected:
        difference = next(
            (
                index
                for index, (left, right) in enumerate(zip(expected, actual, strict=False))
                if left != right
            ),
            min(len(expected), len(actual)),
        )
        raise SystemExit(f"Python and TypeScript canonical JSON differ at byte {difference}.")
    print(
        f"Python and TypeScript canonical JSON match for {len(values):,} numeric values and Unicode keys and strings."
    )


if __name__ == "__main__":
    main()
