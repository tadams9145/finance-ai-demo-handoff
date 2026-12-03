"""Pricing-review cases through the trusted disposable rehearsal. Not an HTTP route.

`developer.run_bundle_tests` builds a throwaway store with its own key and fixture identities,
publishes the exact draft, has an independent identity activate it and submits every case. Its
`review` hook lets the rehearsal's own reviewer take each case's action; this module then reads
back what really happened. Pass or fail is derived here from the observed route and outcome; no
caller can supply it. Nothing leaves the disposable store except the judged results.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal, cast
from uuid import uuid4

from eva_workflow_sdk import Client, DecisionRequest, Scenario, WorkflowBundle
from eva_workflow_sdk.errors import StudioRequestError
from eva_workflow_sdk.models import RunView

from .contracts import Operation, Wire, Workflow
from .pricing_demo import PricingCase

_STEP_LIMIT = 20


class CaseResult(Wire):
    name: str
    passed: bool
    action: Literal["approve", "reject"]
    expected_route: Literal["route", "return"]
    expected_outcome: Literal["approved", "returned"]
    actual_route: Literal["route", "return"] | None
    actual_outcome: Literal["approved", "returned"] | None
    status: str
    failures: list[str]


@dataclass(frozen=True)
class Observed:
    status: str
    route: str | None
    saved: bool
    code: str | None = None


def judge(case: PricingCase, seen: Observed) -> CaseResult:
    outcome: Literal["approved", "returned"] | None = None
    if seen.status == "completed" and seen.saved:
        outcome = "approved"
    elif seen.status == "rejected" and not seen.saved:
        outcome = "returned"
    route = cast(
        Literal["route", "return"] | None, seen.route if seen.route in ("route", "return") else None
    )
    failures = []
    if outcome is None:
        why = f" ({seen.code})" if seen.code else ""
        failures.append(f"The run ended as {seen.status}{why} before a decision was recorded.")
    elif outcome != case.expected_outcome:
        failures.append(
            f"Expected the request to be {case.expected_outcome}, but it was {outcome}."
        )
    if route is None and outcome is not None:
        failures.append("The rules did not record a route.")
    elif route is not None and route != case.expected_route:
        failures.append(f"Expected the rules to {case.expected_route}, but they chose {route}.")
    return CaseResult(
        name=case.name,
        passed=not failures,
        action=case.action,
        expected_route=case.expected_route,
        expected_outcome=case.expected_outcome,
        actual_route=route,
        actual_outcome=outcome,
        status=seen.status,
        failures=failures,
    )


def _decide(
    actions: dict[str, PricingCase],
) -> Callable[[Scenario, RunView, Client, Client, Callable[[], bool]], dict[str, Any]]:
    def review(
        case: Scenario, run: RunView, reviewer: Client, submitter: Client, step: Callable[[], bool]
    ) -> dict[str, Any]:
        assert run.approval is not None
        record = reviewer.get_review(run.approval.review_id)
        field = record.packet.fields.get("route")
        route = field.get("action") if isinstance(field, dict) else None
        try:
            reviewer.decide_review(
                record.packet.id,
                DecisionRequest(
                    packet_digest=record.packet_digest,
                    decision=actions[case.name].action,
                    reason="Synthetic case decision in a disposable rehearsal.",
                    idempotency_key="case-" + uuid4().hex,
                ),
            )
        except StudioRequestError as error:
            seen = Observed(status="refused", route=route, saved=False, code=error.code)
            return judge(actions[case.name], seen).model_dump()
        for _ in range(_STEP_LIMIT):
            if not step():
                break
        final = submitter.get_run(run.id)
        code = final.reason.code if final.reason is not None else None
        seen = Observed(status=final.status, route=route, saved=final.result is not None, code=code)
        return judge(actions[case.name], seen).model_dump()

    return review


def run_cases(
    spec: Workflow, operations: list[Operation], cases: list[PricingCase]
) -> list[CaseResult]:
    from .developer import run_bundle_tests

    scenarios = [Scenario(name=c.name, inputs=c.inputs, status="awaiting_review") for c in cases]
    bundle = WorkflowBundle.build(spec, operations, scenarios)
    by_name = {case.name: case for case in cases}
    report = run_bundle_tests(bundle, review=_decide(by_name))
    results = []
    for case, line in zip(cases, cast(list[dict[str, Any]], report["cases"]), strict=True):
        if "actual_outcome" in line:
            results.append(CaseResult.model_validate({k: line[k] for k in CaseResult.model_fields}))
        else:  # The rehearsal stopped before review; report what it saw.
            results.append(
                judge(case, Observed(status=str(line["status"]), route=None, saved=False))
            )
    return results
