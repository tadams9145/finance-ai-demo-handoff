"""Emit a deterministic, local binding comparison report."""

import json
import sys
from subprocess import SubprocessError

from eva_workflow_sdk.authoring import AuthoringError

from .report import compare


def main() -> int:
    try:
        report = compare()
    except (AuthoringError, KeyError, OSError, RuntimeError, SubprocessError, ValueError) as exc:
        # Keep the offline diagnostic bounded and avoid disclosing adapter subprocess output.
        print(
            json.dumps(
                {
                    "error": "binding_evidence_unavailable",
                    "detail": type(exc).__name__,
                    "release_equivalence": "unqualified",
                }
            ),
            file=sys.stderr,
        )
        return 1
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
