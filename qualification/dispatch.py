"""Rehearse worker launch and recovery with synthetic in-process delivery only."""

import argparse
import json
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from pydantic import TypeAdapter

from eva_force.contracts.launch import DispatchResult
from eva_force.contracts.operations import Operation, Profile, QueryParameters, SourceRecord
from eva_force.contracts.types import Start
from eva_force.fixture import ANALYST, DEMO_TIME, Fixture, demo_fixture, demo_source
from eva_force.trusted.audit import AuditEvent
from eva_force.trusted.connectors.fixture import FixtureSource
from eva_force.trusted.dispatch import InProcessLauncher

Case = Literal[
    "success", "rejected", "delayed", "expired", "lost-ack", "unknown-launch", "source-unknown"
]


class UncertainSource(FixtureSource):
    def read(self, parameters: QueryParameters, op: Operation, profile: Profile) -> SourceRecord:
        super().read(parameters, op, profile)
        raise RuntimeError("synthetic_private_source_error")


def _run(workflow: str, case: Case, path: Path) -> dict[str, object]:
    now = DEMO_TIME
    source = demo_source()
    if case == "source-unknown":
        source = UncertainSource(tuple(source.records.values()))
    fixture = demo_fixture(path, source=source, clock=lambda: now)
    body = (
        json.loads(
            (Path(__file__).resolve().parents[1] / "tests/fixtures/dsr_example.json").read_text()
        )
        if workflow == "dsr"
        else {
            "workflow": "acr",
            "scope": "DEMO-BUSINESS",
            "period": "2026-10-01",
            "agreementSelection": "A",
            "changeType": "pricing",
        }
    )
    with fixture.public_session(ANALYST) as client:
        run = client.start(TypeAdapter(Start).validate_python(body), "launch-rehearsal").run_id
    mode: Literal["success", "reject", "delayed", "lost_ack", "unknown"] = "success"
    if case == "rejected":
        mode = "reject"
    elif case in ("delayed", "expired"):
        mode = "delayed"
    elif case == "lost-ack":
        mode = "lost_ack"
    elif case == "unknown-launch":
        mode = "unknown"
    launcher = InProcessLauncher(mode)
    attempts: list[DispatchResult] = [fixture.dispatch_one(launcher)]
    delivery = None
    duplicate = None
    action = "Read saved business status; launcher acknowledgment is separate."
    if case == "delayed":
        delivery = launcher.deliver()
        duplicate = launcher.deliver()
        action = "Explicit delayed delivery ran once; duplicate delivery did no work."
    elif case in ("rejected", "expired", "unknown-launch", "source-unknown"):
        # A new dispatcher cannot reclaim an active lease merely due to missing acknowledgment.
        attempts.append(fixture.dispatch_one())
        now += timedelta(seconds=fixture.runtime.profile.lease_seconds + 1)
        fixture = Fixture(path, source=source, clock=lambda: now)
        attempts.append(fixture.dispatch_one())
        if case == "expired":
            delivery = launcher.deliver()
        action = (
            "Source outcome is unresolved. Keep the run blocked; do not repeat the read."
            if case == "source-unknown"
            else "Lease expired; a fresh fenced attempt completed. Old launch remains recorded."
        )
    elif case == "lost-ack":
        attempts.append(fixture.dispatch_one())
        duplicate = launcher.deliver()
        action = "Saved result proves completion. No replacement launch or source read was needed."
    with fixture.public_session(ANALYST) as client:
        saved = client.status(run)
        history = client.history(run)
    # Trusted rehearsal output exposes only opaque audit/launch links, never raw rows.
    with fixture.store.transaction() as connection:
        audit = [
            AuditEvent.model_validate_json(row[0])
            for row in connection.execute(
                "SELECT a.audit_json FROM audit_events a JOIN events e ON e.id=a.event_id "
                "WHERE e.run_id=? ORDER BY e.id",
                (run,),
            )
        ]
    return {
        "synthetic": True,
        "case": case,
        "operatorAction": action,
        "attempts": [a.model_dump(mode="json", by_alias=True) for a in attempts],
        "delayedDelivery": delivery,
        "duplicateDelivery": duplicate,
        "run": saved.model_dump(mode="json", by_alias=True),
        "history": history.model_dump(mode="json", by_alias=True),
        "auditLinks": [
            {
                "auditId": str(e.audit_id),
                "launchId": str(e.launch_id),
                "runId": str(e.run_id),
                "code": e.code,
            }
            for e in audit
            if e.launch_id is not None
        ],
        "sourceReads": len(source.reads),
    }


def demonstrate(
    workflow: str, case: Case = "success", path: Path | None = None
) -> dict[str, object]:
    if workflow not in ("dsr", "acr"):
        raise ValueError("unsupported_workflow")
    if path is not None:
        return _run(workflow, case, path)
    with TemporaryDirectory() as directory:
        return _run(workflow, case, Path(directory) / "fixture.sqlite")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("workflow", choices=("dsr", "acr"))
    cli.add_argument(
        "--case",
        choices=(
            "success",
            "rejected",
            "delayed",
            "expired",
            "lost-ack",
            "unknown-launch",
            "source-unknown",
        ),
        default="success",
    )
    cli.add_argument("--database", type=Path, help="Retain the ledger at a new local path.")
    args = cli.parse_args()
    try:
        print(json.dumps(demonstrate(args.workflow, args.case, args.database), indent=2))
    except FileExistsError:
        cli.error("The database already exists. Supply a new file path.")
