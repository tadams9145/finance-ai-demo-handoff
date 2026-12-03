"""Print local synthetic DSR reconciliation evidence without a server or live source."""

import argparse
import json
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Never

from fastapi.testclient import TestClient
from pydantic import TypeAdapter, ValidationError

from eva_force.contracts.operations import Operation, SourceRecord
from eva_force.contracts.types import (
    Admission,
    DSRStart,
    Money,
    ReportResult,
    RunView,
    TypedAdjustment,
)
from eva_force.fixture import ANALYST, Fixture, demo_fixture, demo_profile

MATCH = 0
HOLD = 1
INVALID = 2
TECHNICAL_FAILURE = 3


class ConfigurationError(ValueError):
    """The rehearsal input or committed fixture configuration is invalid."""


class ControlFailure(RuntimeError):
    """An observed technical control failed; no Finance decision is available."""


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> Never:
        raise ConfigurationError("required command options are missing or invalid")


def money(value: str, *, tolerance: bool = False) -> Decimal:
    """Accept only the existing fixed-scale money contract, without rounding."""
    try:
        validated = TypeAdapter(Money).validate_python(value, strict=True)
    except ValidationError as error:
        raise ConfigurationError("amounts require fixed two-place decimal strings") from error
    amount = Decimal(validated)
    if tolerance and amount < 0:
        raise ConfigurationError("tolerance must be nonnegative")
    return amount


def require(condition: bool, message: str) -> None:
    # Controls must execute even with Python optimization enabled.
    if not condition:
        raise ControlFailure(message)


@dataclass(frozen=True)
class Observation:
    reads: int
    receipts: int
    results: int
    dispatches: int
    intents: int
    retained: tuple[tuple[tuple[object, ...], ...], ...]


def observe(fixtures: list[Fixture], run_id: str) -> Observation:
    store = fixtures[-1].store
    with store.transaction() as connection:
        retained = tuple(
            tuple(tuple(row) for row in connection.execute(query, (run_id,)))
            for query in (
                "SELECT * FROM results WHERE run_id=? ORDER BY run_id",
                "SELECT * FROM receipts WHERE run_id=? ORDER BY id",
                "SELECT * FROM events WHERE run_id=? ORDER BY id",
            )
        )
    return Observation(
        reads=sum(len(fixture.source.reads) for fixture in fixtures),
        receipts=store.count("receipts"),
        results=store.count("results"),
        dispatches=store.count("invocations"),
        intents=store.count("dispatch_intents"),
        retained=retained,
    )


def authenticated(fixture: Fixture) -> TestClient:
    fixture.app.dependency_overrides[fixture.principal] = lambda: ANALYST
    return TestClient(fixture.app)


def saved(client: TestClient, url: str) -> RunView:
    response = client.get(url)
    require(response.status_code == 200, f"saved-view HTTP status was {response.status_code}")
    return RunView.model_validate(response.json())


def rehearse(lines: list[str]) -> ReportResult:
    """Run the committed fixture; Finance expectations never enter this function."""
    example = Path(__file__).resolve().parents[1] / "tests/fixtures/dsr_example.json"
    try:
        request = DSRStart.model_validate(json.loads(example.read_bytes()))
        profile = demo_profile()
    except (OSError, ValueError) as error:
        raise ConfigurationError(
            "committed fixture configuration is unavailable or invalid"
        ) from error
    if not isinstance(request.adjustment, TypedAdjustment):
        raise ConfigurationError("this rehearsal requires the committed typed adjustment fixture")
    if profile.currency != "USD":
        raise ConfigurationError("this rehearsal requires the USD fixture profile")
    with TemporaryDirectory(prefix="dsr-rehearsal-") as directory:
        database = Path(directory) / "fixture.sqlite"
        first = demo_fixture(database, profile=profile)
        with authenticated(first) as client:
            response = client.post(
                "/v1/runs",
                headers={"Idempotency-Key": "synthetic-finance-rehearsal"},
                json=request.model_dump(mode="json", by_alias=True),
            )
            require(response.status_code == 202, f"registration HTTP {response.status_code}")
            admission = Admission.model_validate(response.json())
        initial = observe([first], admission.run_id)
        require(
            (initial.reads, initial.receipts, initial.results, initial.dispatches) == (0, 0, 0, 0),
            "registration performed work before explicit worker dispatch",
        )
        worker = Fixture(database)
        fixtures = [first, worker]
        require(worker.run_one_pending(), "worker did not claim the pending run")
        require(not worker.run_one_pending(), "worker dispatched the completed run again")
        with authenticated(worker) as client:
            original = saved(client, admission.status_url)
        require(original.run_id == admission.run_id, "saved run identity changed")
        require(
            original.lifecycle == "completed"
            and original.business_outcome == "validated_result"
            and original.approval_state == "not_required",
            "run did not produce a completed validated DSR result",
        )
        result = original.result
        if result is None:
            raise ControlFailure("completed run has no committed result")
        require(
            original.events
            == [
                "accepted",
                "claimed",
                "read_dispatched",
                "evidence_retained",
                "calculated",
                "published",
            ],
            "saved run has missing or unexpected recorded steps",
        )
        require(
            result.workflow == "dsr"
            and result.run_id == admission.run_id
            and result.subject == request.report_id
            and result.period == request.period
            and result.currency == "USD"
            and result.scale == 2
            and result.amount is not None,
            "committed result has unexpected DSR identity, period, currency or scale",
        )
        with worker.store.transaction() as connection:
            persisted = connection.execute(
                "SELECT result_json,receipt_id FROM results WHERE run_id=?", (admission.run_id,)
            ).fetchone()
            if persisted is None:
                raise ControlFailure("committed result was not persisted")
            require(
                ReportResult.model_validate_json(persisted["result_json"]) == result,
                "saved view differs from the authoritative committed result",
            )
            receipt = connection.execute(
                "SELECT * FROM receipts WHERE id=? AND run_id=?",
                (persisted["receipt_id"], admission.run_id),
            ).fetchone()
            if receipt is None:
                raise ControlFailure("committed result has no persisted receipt")
            record: SourceRecord = worker.runtime.broker.verified_receipt(
                connection, admission.run_id, request, receipt
            )
            require(
                receipt["operation"] == Operation.DSR_READ
                and Operation.DSR_READ in worker.runtime.profile.operations,
                "receipt operation is not the approved DSR read",
            )
            require(original.evidence_refs == [receipt["id"]], "saved receipt reference changed")
            lines.extend(
                [
                    "## Committed synthetic evidence",
                    "",
                    "| Evidence | Recorded value |",
                    "| --- | --- |",
                    f"| Report and scope | `{result.subject}` · `{request.scope}` |",
                    f"| Reporting period | {result.period} ({request.timezone}) |",
                    f"| Inputs | USD {record.base_amount} base plus USD {request.adjustment.amount} adjustment |",
                    f"| Revisions | Rule `{result.rule_version}`, source `{result.source_version}`, adjustment `{result.adjustment_revision}` |",
                    f"| Source as of | {result.source_as_of.isoformat()} |",
                    f"| Report generated at | {result.generated_at.isoformat()} |",
                    f"| Receipt captured at | {receipt['captured_at']} |",
                    f"| Run ID | `{result.run_id}` |",
                    f"| Receipt ID | `{receipt['id']}` |",
                    f"| Approved fixture operation | `{receipt['operation']}` |",
                    f"| Fixture identity | `{record.effective_identity}` |",
                    f"| Fixture execution ID | `{record.execution_id}` |",
                    f"| Release | `{worker.runtime.profile.release_id}` |",
                    f"| Release profile digest | `{receipt['profile_digest']}` |",
                    "",
                    "**Recorded steps**  " + " → ".join(f"`{event}`" for event in original.events),
                    "",
                    "## Observed technical controls",
                    "",
                    "| Action | Total fixture reads | Added reads | Observation |",
                    "| --- | ---: | ---: | --- |",
                    f"| Register report | {initial.reads} | 0 | HTTP 202. Reopened the database before starting the worker. |",
                ]
            )
        baseline = observe(fixtures, admission.run_id)
        require(
            (
                baseline.reads,
                baseline.receipts,
                baseline.results,
                baseline.dispatches,
                baseline.intents,
            )
            == (1, 1, 1, 1, 1),
            "expected exactly one synthetic read, receipt, result, dispatch and intent",
        )
        lines.append(
            f"| Run worker and read report | {baseline.reads} | {baseline.reads - initial.reads} | One dispatch, one stored receipt and one result. |"
        )
        reopened = Fixture(database)
        fixtures.append(reopened)
        with authenticated(reopened) as client:
            for action in ("poll saved view", "reopen saved view", "read recorded steps"):
                retrieved = saved(client, admission.status_url)
                require(retrieved == original, f"{action}: saved view or recorded steps changed")
                observed = observe(fixtures, admission.run_id)
                require(observed == baseline, f"{action}: work changed")
                lines.append(
                    f"| {action.capitalize()} | {observed.reads} | {observed.reads - baseline.reads} | Same saved result and recorded steps. |"
                )
            reopened.revoke_viewer()
            denied = client.get(admission.status_url)
            require(denied.status_code == 403, f"revoked viewer received HTTP {denied.status_code}")
            denied_body = denied.json()
            require(
                denied_body == {"detail": "access_denied"},
                "denied response exposed unexpected fields",
            )
            require(not reopened.run_one_pending(), "viewer revocation caused an extra dispatch")
            after_denial = observe(fixtures, admission.run_id)
            require(
                after_denial == baseline, "revoked-viewer read changed retained evidence or work"
            )
            lines.append(
                f"| Read after revoking viewer access | {after_denial.reads} | {after_denial.reads - baseline.reads} | HTTP 403. The API returned only the access denial. |"
            )
            lines.extend(
                [
                    "",
                    "All observed technical controls passed. The saved reads and the denied request added zero dispatches.",
                ]
            )
        return result


def main(argv: Sequence[str] | None = None) -> int:
    parser = Parser(description=__doc__)
    parser.add_argument(
        "--expected", required=True, help="supplied expected USD amount, e.g. 97.50"
    )
    parser.add_argument("--tolerance", required=True, help="nonnegative USD tolerance, e.g. 0.00")
    lines = [
        "# DSR Finance reconciliation rehearsal",
        "",
        "Local synthetic evidence only. This rehearsal used an in-process API and a temporary SQLite database.",
        "",
    ]
    try:
        args = parser.parse_args(argv)
        expected = money(args.expected)
        tolerance = money(args.tolerance, tolerance=True)
        evidence: list[str] = []
        result = rehearse(evidence)
        if result.amount is None:
            raise ControlFailure("no committed actual amount")
        actual = Decimal(TypeAdapter(Money).validate_python(result.amount, strict=True))
        with localcontext(Context(prec=22)):
            difference = actual - expected
            matches = abs(difference) <= tolerance
        status = "MATCH" if matches else "HOLD"
        lines.extend(
            [
                f"**{status}** — The absolute difference "
                f"{'is within' if matches else 'exceeds'} the inclusive tolerance.",
                "",
                "| Actual (USD) | Supplied expectation (USD) | Tolerance (USD) | Signed actual minus expected (USD) |",
                "| ---: | ---: | ---: | ---: |",
                f"| {actual:.2f} | {expected:.2f} | {tolerance:.2f} | {difference:+.2f} |",
                "",
                "The operator supplied the expectation and tolerance before execution. The comparison uses the saved report. Finance supplies its own reference figure for a connected proof.",
                "",
            ]
        )
        lines.extend(evidence)
        code = MATCH if matches else HOLD
    except ConfigurationError:
        lines.extend(
            [
                "**INVALID / CONFIGURATION ERROR**: invalid options, fixed-scale amounts, "
                "or committed fixture configuration.",
                "No Finance decision.",
            ]
        )
        code = INVALID
    except Exception:
        lines.extend(
            [
                "",
                "**TECHNICAL CONTROL FAILURE**: the rehearsal did not establish all required "
                "technical controls. Runtime details are omitted from this shareable report.",
                "No Finance decision; MATCH/HOLD was not established.",
            ]
        )
        code = TECHNICAL_FAILURE
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
