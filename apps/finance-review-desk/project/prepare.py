"""Generate a Finance consumer from an explicit immutable Studio release."""

import argparse
import json
import sys
from pathlib import Path

from eva_workflow_sdk import Client, ReleaseContract, generate_client
from eva_workflow_sdk.release_comparison import compare_releases


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True)
    parser.add_argument("--release", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--acknowledge-behavior-change", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    if args.output.exists() or args.output.is_symlink():
        parser.error("Use a new output directory; existing pinned clients are preserved.")
    code = sys.stdin.readline(513).strip()
    if not code or len(code) > 512:
        parser.error("Supply one current Studio fixture access code on standard input.")
    with Client.loopback(args.origin) as client:
        client.sign_in_fixture(code)
        contract = client.get_release_contract(args.release)
    baseline = ReleaseContract.load((root / "generated/release.contract.json").read_text())
    comparison = compare_releases(baseline, contract)
    if comparison.status == "breaking":
        parser.error(
            "This release changes the Finance consumer contract; update and test the application first."
        )
    if comparison.status == "review_required" and not args.acknowledge_behavior_change:
        parser.error(
            "Review the release behavior and rehearse affected paths; then explicitly acknowledge adoption."
        )
    args.output.mkdir(parents=True)
    (args.output / "workflow.py").write_text(generate_client(contract, "python"))
    (args.output / "release.contract.json").write_text(contract.dumps())
    (args.output / "compatibility.json").write_text(comparison.model_dump_json(indent=2) + "\n")
    print(
        json.dumps(
            {
                "release_id": contract.release.id,
                "release_digest": contract.release.digest,
                "output": str(args.output),
            }
        )
    )


if __name__ == "__main__":
    main()
