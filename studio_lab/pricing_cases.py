"""Example cases, summary confirmation and the submission gate for the demo pricing review.

Cases live in their own record per workspace and workflow and are bound to a draft revision.
Results come only from the trusted disposable rehearsal (`pricing_case_runner`). A confirmation
is bound to one revision, one result set and one summary. `require_submission` and
`snapshot_release` are called by `Studio.publish` under its lock, so no caller can bypass them.
"""

from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Annotated, Any

from eva_workflow_sdk.errors import StudioRequestError
from pydantic import Field

from . import finance, pricing_demo, reviews
from .contracts import Denied, Operation, Wire, Workflow, digest
from .pricing_case_runner import CaseResult, run_cases
from .pricing_demo import PricingCase
from .pricing_summary import Hex, PricingSummary, summarize
from .validation import validate

if TYPE_CHECKING:
    from .runtime import Studio

KIND = "pricing_cases"  # key "<workflow id>@<draft revision>"
EVIDENCE = "pricing_release_evidence"
Runner = Callable[[Workflow, list[Operation], list[PricingCase]], list[CaseResult]]
Cases = Annotated[list[PricingCase], Field(min_length=3, max_length=12)]


class CaseRunRequest(Wire):
    revision: Annotated[int, Field(ge=1)]
    cases: Cases


class ConfirmRequest(Wire):
    revision: Annotated[int, Field(ge=1)]
    results_digest: Hex
    summary_digest: Hex


class CaseRun(Wire):
    mode: str = "synthetic/offline"
    revision: int
    spec_digest: Hex
    operations_digest: Hex
    cases_digest: Hex
    results: list[CaseResult]
    results_digest: Hex
    ran_by: str
    ran_at: str


class Confirmation(Wire):
    revision: int
    results_digest: Hex
    summary_digest: Hex
    confirmed_by: str
    confirmed_at: str


class CaseState(Wire):
    workflow_id: str
    revision: int
    cases: list[PricingCase]
    edited_by: str | None
    edited_at: str | None
    run: CaseRun | None
    confirmation: Confirmation | None
    summary: PricingSummary
    can_confirm: bool
    ready: bool
    blockers: list[str]


class ReleaseEvidence(Wire):
    release_id: str
    workflow_id: str
    version: int
    release_digest: Hex
    revision: int
    cases: list[PricingCase]
    run: CaseRun
    confirmation: Confirmation
    summary: PricingSummary
    access: list[str]
    recorded_at: str


def _draft(s: "Studio", team: str, workflow_id: str, revision: int) -> tuple[Workflow, str]:
    draft = s.get("draft", workflow_id, team)
    if draft["revision"] != revision:
        raise Denied("draft_conflict", "Reload the latest draft before working with cases.", 409)
    spec = Workflow.model_validate(draft["spec"])
    if spec.id != pricing_demo.WORKFLOW_ID:
        raise Denied("pricing_cases_unavailable", "Cases apply to the pricing review only.", 404)
    return spec, digest(spec)


def _operations(s: "Studio", team: str, spec: Workflow) -> list[Operation]:
    catalog = s.catalog(team)
    used = sorted({n.operation for n in spec.nodes if n.operation})
    missing = [op for op in used if op not in catalog]
    if missing:
        raise Denied("invalid_workflow", "Use only approved operations before running cases.")
    return [catalog[op] for op in used]


def operations_digest(operations: Mapping[str, Any]) -> str:
    """The exact operation models, in the same shape as a release's pinned material."""
    return digest(
        {
            key: op.model_dump() if isinstance(op, Operation) else op
            for key, op in operations.items()
        }
    )


def result_blockers(run: CaseRun | None) -> list[str]:
    """The S3 threshold, the single source for confirmation and submission. Failing cases beyond
    it stay visible but do not block."""
    if run is None:
        return ["Run the example cases for this version of the draft."]
    passing = [r for r in run.results if r.passed]
    blockers = []
    if len(passing) < 3:
        blockers.append("At least three cases must pass.")
    if not any(r.actual_outcome == "approved" for r in passing):
        blockers.append("At least one passing case must end in approval.")
    if not any(r.actual_outcome == "returned" for r in passing):
        blockers.append("At least one passing case must end in a return.")
    return blockers


def _blockers(
    s: "Studio", team: str, spec: Workflow, run: CaseRun | None, ok: Confirmation | None
) -> tuple[list[str], PricingSummary]:
    summary = summarize(spec, {op.id: op for op in _operations(s, team, spec)})
    blockers = [issue.message for issue in validate(spec, s.catalog(team))]
    blockers += result_blockers(run)
    if (
        ok is None
        or run is None
        or ok.results_digest != run.results_digest
        or ok.summary_digest != summary.digest
        or ok.revision != run.revision
    ):
        blockers.append("Read and confirm the summary for these results.")
    return blockers, summary


def _current(
    record: dict[str, Any] | None, revision: int, spec_digest: str, ops_digest: str
) -> tuple[CaseRun | None, Confirmation | None]:
    if not record or not record.get("run"):
        return None, None
    run = CaseRun.model_validate(record["run"])
    if (
        run.revision != revision
        or run.spec_digest != spec_digest
        or run.operations_digest != ops_digest
        or run.cases_digest != digest([c.model_dump() for c in _cases(record)])
    ):
        return None, None
    ok = record.get("confirmation")
    return run, Confirmation.model_validate(ok) if ok else None


def _key(workflow_id: str, revision: int) -> str:
    return f"{workflow_id}@{revision}"


def _cases(record: dict[str, Any] | None) -> list[PricingCase]:
    if not record:
        return pricing_demo.example_cases()
    return [PricingCase.model_validate(c) for c in record["cases"]]


def _inherited(s: "Studio", team: str, workflow_id: str, revision: int) -> list[PricingCase]:
    """Definitions only, from the latest earlier revision. Results and confirmation stay behind."""
    earlier = [
        r
        for r in s.items(KIND, team, -1)
        if r["workflow_id"] == workflow_id and r["revision"] < revision
    ]
    return _cases(max(earlier, key=lambda r: r["revision"]) if earlier else None)


def _state(
    s: "Studio", team: str, workflow_id: str, revision: int
) -> tuple[CaseState, dict[str, Any] | None]:
    spec, spec_digest = _draft(s, team, workflow_id, revision)
    record = s.get(KIND, _key(workflow_id, revision), team, required=False)
    ops = {op.id: op for op in _operations(s, team, spec)}
    run, ok = _current(record, revision, spec_digest, operations_digest(ops))
    blockers, summary = _blockers(s, team, spec, run, ok)
    view = CaseState(
        workflow_id=workflow_id,
        revision=revision,
        cases=_cases(record) if record else _inherited(s, team, workflow_id, revision),
        edited_by=record["edited_by"] if record else None,
        edited_at=record["edited_at"] if record else None,
        run=run,
        confirmation=ok,
        summary=summary,
        can_confirm=run is not None and not result_blockers(run),
        ready=not blockers,
        blockers=blockers,
    )
    return view, record


def state(s: "Studio", team: str, actor: str, workflow_id: str, revision: int) -> CaseState:
    """GET /api/workflows/{id}/pricing-cases?revision=N"""
    with s.lock:
        finance.authorize(s, team, actor, "read")  # cases carry Finance dossiers
        return _state(s, team, workflow_id, revision)[0]


def run_tests(
    s: "Studio",
    team: str,
    actor: str,
    workflow_id: str,
    body: CaseRunRequest,
    runner: Runner = run_cases,
) -> CaseState:
    """POST /api/workflows/{id}/pricing-cases/test. The runner is trusted code, never input."""
    with s.lock:
        reviews.authorize(s, team, actor, "author")
        finance.authorize(s, team, actor, "author")
        spec, spec_digest = _draft(s, team, workflow_id, body.revision)
        operations = _operations(s, team, spec)
        if validate(spec, s.catalog(team)):
            raise Denied("invalid_workflow", "Fix the workflow's errors before running cases.")
    if len({c.name for c in body.cases}) != len(body.cases):
        raise Denied("invalid_cases", "Give every case its own name.")
    for case in body.cases:
        try:
            pricing_demo.PricingInput.model_validate(case.inputs)
        except ValueError:
            raise Denied("invalid_cases", f"Case “{case.name}” needs a complete request.") from None
    # The rehearsal runs in its own disposable store, outside this store's lock.
    try:
        results = runner(spec, operations, body.cases)
    except StudioRequestError as error:
        raise Denied(
            "pricing_rehearsal_failed",
            f"The case rehearsal could not run this draft ({error.code}). Check the workflow.",
            409,
        ) from None
    cases = [c.model_dump() for c in body.cases]
    material = {
        "revision": body.revision,
        "spec_digest": spec_digest,
        "operations_digest": operations_digest({op.id: op for op in operations}),
        "cases_digest": digest(cases),
        "results": [r.model_dump() for r in results],
    }
    with finance.transaction(s):
        reviews.authorize(s, team, actor, "author")
        finance.authorize(s, team, actor, "author")
        _draft(s, team, workflow_id, body.revision)
        if (
            operations_digest({op.id: op for op in _operations(s, team, spec)})
            != material["operations_digest"]
        ):
            raise Denied(
                "operation_revoked", "An operation changed during the run. Run again.", 409
            )
        key = _key(workflow_id, body.revision)
        old = s.get(KIND, key, team, required=False) or {}
        run = {**material, "results_digest": digest(material), "ran_by": actor, "ran_at": s.clock()}
        kept = old.get("confirmation")
        if not kept or kept["results_digest"] != run["results_digest"]:
            kept = None
        finance.write(
            s,
            team,
            KIND,
            key,
            {
                "workflow_id": workflow_id,
                "revision": body.revision,
                "cases": cases,
                "edited_by": actor,
                "edited_at": s.clock(),
                "run": CaseRun.model_validate(run).model_dump(),
                "confirmation": kept,
            },
        )
        return _state(s, team, workflow_id, body.revision)[0]


def confirm(
    s: "Studio", team: str, actor: str, workflow_id: str, body: ConfirmRequest
) -> CaseState:
    """POST /api/workflows/{id}/pricing-cases/confirm"""
    with finance.transaction(s):
        reviews.authorize(s, team, actor, "author")
        finance.authorize(s, team, actor, "author")
        view, record = _state(s, team, workflow_id, body.revision)
        if view.run is None or view.run.results_digest != body.results_digest:
            raise Denied(
                "pricing_results_changed", "The case results changed. Review them again.", 409
            )
        if view.summary.digest != body.summary_digest:
            raise Denied("pricing_summary_changed", "The summary changed. Read it again.", 409)
        if not view.can_confirm:
            raise Denied("pricing_cases_failing", " ".join(result_blockers(view.run)), 409)
        assert record is not None
        record["confirmation"] = Confirmation(
            revision=body.revision,
            results_digest=body.results_digest,
            summary_digest=body.summary_digest,
            confirmed_by=actor,
            confirmed_at=s.clock(),
        ).model_dump()
        finance.write(s, team, KIND, _key(workflow_id, body.revision), record)
        return _state(s, team, workflow_id, body.revision)[0]


def require_submission(
    s: "Studio", team: str, workflow_id: str, revision: int
) -> Confirmation | None:
    """Call inside Studio.publish, under its lock, before any release is written."""
    if workflow_id != pricing_demo.WORKFLOW_ID:
        return None
    view = _state(s, team, workflow_id, revision)[0]
    if not view.ready or view.confirmation is None:
        raise Denied("pricing_cases_required", " ".join(view.blockers), 409)
    return view.confirmation


def snapshot_release(s: "Studio", team: str, record: dict[str, Any], revision: int) -> None:
    """Call inside the publish transaction after the release row. Inserts once; never replaces."""
    if record["workflow_id"] != pricing_demo.WORKFLOW_ID:
        return
    view = _state(s, team, record["workflow_id"], revision)[0]
    if not view.ready or view.run is None or view.confirmation is None:
        raise Denied("pricing_cases_required", " ".join(view.blockers), 409)
    material = record["material"]
    if view.run.spec_digest != digest(
        Workflow.model_validate(material["spec"])
    ) or view.run.operations_digest != operations_digest(material["operations"]):
        raise Denied(
            "pricing_cases_required",
            "The cases were run against different steps or operations. Run them again.",
            409,
        )
    s._insert(
        EVIDENCE,
        record["id"],
        team,
        ReleaseEvidence(
            release_id=record["id"],
            workflow_id=record["workflow_id"],
            version=record["version"],
            release_digest=record["digest"],
            revision=revision,
            cases=view.cases,
            run=view.run,
            confirmation=view.confirmation,
            summary=view.summary,
            access=view.summary.access,
            recorded_at=s.clock(),
        ).model_dump(),
    )


def release_evidence(s: "Studio", team: str, actor: str, release_id: str) -> ReleaseEvidence:
    """GET /api/releases/{id}/pricing-cases: the immutable evidence for this exact release."""
    with s.lock:
        finance.authorize(s, team, actor, "read")  # evidence carries Finance dossiers
        release = s.release(team, release_id)
        raw = s.get(EVIDENCE, release_id, team, required=False)
        evidence = ReleaseEvidence.model_validate(raw) if raw else None
        if evidence is None or evidence.release_digest != release["digest"]:
            raise Denied(
                "pricing_evidence_unavailable",
                "This release has no case evidence. Submit it again from the case panel.",
                404,
            )
        return evidence
