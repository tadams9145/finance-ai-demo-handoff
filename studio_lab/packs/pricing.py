"""The pricing review as a certified type: its blocks, accepted graphs, cases and request form.

Its two Finance operations accept one workflow ID only, so the type reserves that ID.
"""

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from eva_workflow_sdk.certified_types import CertifiedType, TypeRole

from .. import finance_domain, pricing_demo
from ..type_packs import Choice, ExampleCase, FormField, ObservedField, TypePack

if TYPE_CHECKING:
    from ..runtime import Studio

ROLES = [
    TypeRole(
        role="condition",
        node="opa",
        label="Condition",
        detail="Checks whether a price change is already in flight.",
        kind="condition",
        connect=(
            "Connect its Yes exit to the In-flight check and its No exit to the Finance rules."
        ),
        draft_use="decide a condition",
    ),
    TypeRole(
        role="in_flight",
        node="opa-in-flight",
        label="In-flight check",
        detail="Holds changes that overlap an open price change.",
        kind="operation",
        operation=finance_domain.OPA_OPERATION,
        connect="Connect it to the Finance rules only.",
        draft_use="feed the in-flight check",
    ),
    TypeRole(
        role="rules",
        node="assess",
        label="Finance rules",
        detail="Applies the pricing rules and proposes a route.",
        kind="operation",
        operation=finance_domain.ASSESS_OPERATION,
        connect=(
            "Connect it to the AI summary, or straight to the Review when there is no AI summary."
        ),
        draft_use="feed the Finance rules",
    ),
    TypeRole(
        role="summary",
        node="summary",
        label="AI summary",
        detail="Optional. Drafts a summary for the reviewer only.",
        kind="operation",
        operation=pricing_demo.MODEL_OPERATION,
        required=False,
        ai_draft=True,
        connect="Connect it to the Review only.",
        draft_use="feed another AI summary",
    ),
    TypeRole(
        role="review",
        node="review",
        label="Review",
        detail="A reviewer approves or returns the proposal.",
        kind="review",
        connect="Connect its Approved exit to the Save result only.",
        draft_use="be mapped into the review as a fact",
    ),
    TypeRole(
        role="save",
        node="publish",
        label="Save result",
        detail="Saves the approved proposal.",
        kind="publish",
        connect="Remove the connections that leave it, because a saved result ends the workflow.",
        draft_use="be saved in the result",
    ),
]

DESCRIPTOR = CertifiedType(
    id="pricing-review",
    version=1,
    label="Pricing change review",
    noun="pricing review",
    description="Evaluate a synthetic price request and send the findings for independent review.",
    workflow_id=pricing_demo.WORKFLOW_ID,
    code_prefix="pricing",
    roles=ROLES,
    variants=[
        pricing_demo.workflow(include_summary=True),
        pricing_demo.workflow(include_summary=False),
    ],
)


def _read_form(inputs: dict[str, Any]) -> dict[str, str]:
    """The form values of a one-line request; a request the form cannot express is refused."""
    dossier = inputs["dossier"]
    if len(dossier["changes"]) != 1:
        raise ValueError("The request form describes a single price change.")
    return {"requested": dossier["changes"][0]["requested"], "opa_status": dossier["opa_status"]}


CASES = tuple(
    ExampleCase(
        name=case.name,
        form=_read_form(case.inputs),
        action=case.action,
        expected_outcome=case.expected_outcome,
        expected={"route": case.expected_route},
    )
    for case in pricing_demo.example_cases()
)


def _build_input(form: Mapping[str, str], now: str) -> dict[str, Any]:
    request = pricing_demo.RequestExample.model_validate(dict(form))
    return pricing_demo.fresh_input(now, requested=request.requested, opa_status=request.opa_status)


def _register_source(service: "Studio", team: str, actor: str, inputs: dict[str, Any]) -> None:
    """Register a new request's cited source as its Finance case, as the requester."""
    from .. import finance
    from ..finance_models import CaseUpdate

    dossier = inputs["dossier"]
    finance.update_case(
        service,
        team,
        actor,
        dossier["acr_id"],
        CaseUpdate(dossier=dossier, expected_generation=0, request_key=f"src-{dossier['acr_id']}"),
    )


def _authorize(service: "Studio", team: str, actor: str, permission: str) -> None:
    """Cases and requests carry Finance dossiers, so the Finance grant applies as well."""
    from .. import finance

    finance.authorize(service, team, actor, permission)


PACK = TypePack(
    descriptor=DESCRIPTOR,
    operations=tuple(pricing_demo.operations()),
    cases=CASES,
    form=(
        FormField(name="requested", label="Requested price", kind="decimal", default="120.00"),
        FormField(
            name="opa_status",
            label="OPA in flight",
            kind="choice",
            default="none",
            choices=[Choice(value="none", label="No"), Choice(value="in_flight", label="Yes")],
        ),
    ),
    observed=(
        ObservedField(
            name="route",
            label="Rule route",
            path=["route", "action"],
            choices=[
                Choice(value="route", label="Send to review"),
                Choice(value="return", label="Return"),
            ],
        ),
    ),
    build_input=_build_input,
    read_form=_read_form,
    refresh_input=pricing_demo.refresh_test_input,
    before_submit=_register_source,
    authorize=_authorize,
    access_notes=("Reviewers need the review permission and the pricing approval level.",),
)
