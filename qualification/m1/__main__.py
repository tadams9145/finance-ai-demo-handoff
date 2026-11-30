"""Run the local provisional scorecard from the candidate worktree."""

import argparse
import json

from .run import qualify


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--include-case-evidence",
        action="store_true",
        help="Include bounded per-case references and digests from this invocation.",
    )
    report = qualify(include_case_evidence=parser.parse_args().include_case_evidence)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["passes"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
