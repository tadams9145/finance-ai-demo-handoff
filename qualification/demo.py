"""Run a synthetic report through the public API and optionally retain its local ledger."""

import argparse
import json
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from pydantic import TypeAdapter

from eva_force.contracts.types import Start
from eva_force.fixture import ANALYST, DEMO_SCOPE, DEMO_TIME, Fixture, demo_fixture


def _run_fixture(scenario: str, path: Path, inspect: bool) -> None:
    if scenario == "acr":
        request = {
            "workflow": "acr",
            "scope": DEMO_SCOPE,
            "period": "2026-10-01",
            "changeType": "pricing",
            "agreementSelection": "A",
        }
    else:
        example = Path(__file__).resolve().parents[1] / "tests/fixtures/dsr_example.json"
        request = json.loads(example.read_bytes())

    # In the stale case only the run clock advances. The source watermark remains observable
    # in the actual receipt, and the trusted rule applies its normal freshness policy.
    now = DEMO_TIME + timedelta(days=1) if scenario == "dsr-stale" else DEMO_TIME
    first = demo_fixture(path, clock=lambda: now)
    with first.public_session(ANALYST) as client:
        admission = client.start(TypeAdapter(Start).validate_python(request), "demo-report")

    reopened = Fixture(path, clock=lambda: now)
    if not reopened.run_one_pending():
        raise RuntimeError("The reopened fixture has no pending run.")
    with reopened.public_session(ANALYST) as client:
        report = client.status(admission.run_id)
        if inspect:
            inspection = {
                "run": report.model_dump(mode="json", by_alias=True),
                "evidence": [
                    client.evidence(report.run_id, ref).model_dump(mode="json", by_alias=True)
                    for ref in report.evidence_refs
                ],
                "history": client.history(report.run_id).model_dump(mode="json", by_alias=True),
            }

    print(
        json.dumps(inspection, indent=2)
        if inspect
        else report.model_dump_json(indent=2, by_alias=True)
    )
    print(f"Synthetic source reads: {len(first.source.reads) + len(reopened.source.reads)}")


def demonstrate(workflow: str, path: Path | None = None, *, inspect: bool = False) -> None:
    if path is not None:
        _run_fixture(workflow, path, inspect)
        return
    with TemporaryDirectory() as directory:
        _run_fixture(workflow, Path(directory) / "fixture.sqlite", inspect)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("scenario", choices=("dsr", "acr", "dsr-stale"))
    cli.add_argument("--database", type=Path, help="Keep the synthetic ledger at a new file path.")
    cli.add_argument(
        "--inspect",
        action="store_true",
        help="Trace evidence and history through the authenticated SDK.",
    )
    args = cli.parse_args()
    try:
        demonstrate(args.scenario, args.database, inspect=args.inspect)
    except FileExistsError:
        cli.error("The database already exists. Supply a new file path.")
