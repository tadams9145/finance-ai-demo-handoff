"""Verify local fixture release inputs. Printing a candidate never approves it."""

import argparse
import hashlib
import json
from pathlib import Path


def hashes(root: Path) -> dict[str, str]:
    paths = [root / name for name in ("uv.lock", "pyproject.toml", ".python-version")]
    for name in ("src", "tests", "qualification"):
        paths.extend(
            p
            for p in (root / name).rglob("*")
            if p.is_file()
            and p.suffix in (".py", ".sql", ".toml", ".json", ".typed")
            and p.name != "release_evidence.json"
        )
    return {
        str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(paths)
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", action="store_true", help="print hashes for review")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    actual = hashes(root)
    if args.candidate:
        print(json.dumps(actual, indent=2))
        return 0
    recorded = json.loads((root / "qualification/release_evidence.json").read_text())
    differences = sorted(
        name for name in set(recorded) | set(actual) if actual.get(name) != recorded.get(name)
    )
    if differences:
        print("Changed release inputs:", *differences, sep="\n")
        return 1
    print(f"{len(actual)} local release inputs match.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
