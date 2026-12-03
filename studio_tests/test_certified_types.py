"""A certified type is portable data, and one generic check enforces every type."""

import re
from pathlib import Path
from typing import Any

import pytest
from eva_workflow_sdk import certified_types as types
from eva_workflow_sdk import validation as sdk_validation
from eva_workflow_sdk.bundles import BundleContent
from eva_workflow_sdk.certified_types import CertifiedType, TypePin, TypeUnavailable
from eva_workflow_sdk.contracts import ReleaseMaterial, Workflow

from examples.supplier_approval.build_bundle import make_bundle
from studio_lab import pricing_demo, pricing_validation, type_packs
from studio_tests import test_pricing_validation as pricing_tests

PRICING = type_packs.get("pricing-review").descriptor
ROOT = Path(__file__).resolve().parents[1]


def _dumped(issues: list[Any]) -> list[dict[str, Any]]:
    return [issue.model_dump() for issue in issues]


def _supplier_type() -> CertifiedType:
    """A second type with no reserved workflow ID, built from the supplier approval example."""

    def role(name: str, label: str, kind: str, **more: Any) -> dict[str, Any]:
        return {
            "role": name,
            "node": name,
            "label": label,
            "detail": f"The {label} block.",
            "kind": kind,
            "connect": f"Connect the {label} block as the template shows.",
            "draft_use": "feed another block",
            **more,
        }

    return CertifiedType.model_validate(
        {
            "id": "supplier-approval",
            "version": 1,
            "label": "Supplier approval",
            "noun": "supplier approval",
            "roles": [
                role("lookup", "Supplier profile", "operation", operation="supplier.lookup.v1"),
                role("policy", "Regional checklist", "operation", operation="supplier.policy.v1"),
                role("review", "Review", "review"),
                role("save", "Save result", "publish"),
            ],
            "variants": [make_bundle().content.workflow.model_dump(mode="json")],
        }
    )


@pytest.mark.parametrize("include_summary", [True, False])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_the_pricing_review_fits_its_type_with_arbitrary_block_ids(include_summary, seed):
    data = pricing_tests._renamed(pricing_demo.workflow(include_summary=include_summary), seed)
    assert types.structure(Workflow.model_validate(data), PRICING) == []


def _changed(name: str, include_summary: bool) -> dict[str, Any] | None:
    """One refused change applied to a pricing review, or None when it needs an absent block."""
    data = pricing_tests._renamed(pricing_demo.workflow(include_summary=include_summary), len(name))
    try:
        pricing_tests.REFUSALS[name][0](data)
    except StopIteration:
        return None
    return data


_REFUSED = [
    (name, include_summary)
    for name in sorted(pricing_tests.REFUSALS)
    for include_summary in (True, False)
    if _changed(name, include_summary) is not None
]


@pytest.mark.parametrize(("name", "include_summary"), _REFUSED)
def test_the_generic_check_agrees_exactly_with_the_pricing_check(name, include_summary):
    data = _changed(name, include_summary)
    assert data is not None
    spec = Workflow.model_validate(data)
    expected = _dumped(pricing_validation.structure(spec))
    assert expected and _dumped(types.structure(spec, PRICING)) == expected


@pytest.mark.parametrize("kind", ["logic", "subworkflow", "extension"])
def test_custom_blocks_are_refused_exactly_as_the_pricing_check_refuses_them(kind):
    extra = pricing_demo.Node.model_construct(**pricing_tests._extra_block(kind)["nodes"][-1])
    base = pricing_demo.workflow()
    spec = Workflow.model_construct(**{**base.__dict__, "nodes": [*base.nodes, extra]})
    found = _dumped(types.structure(spec, PRICING))
    assert found == _dumped(pricing_validation.structure(spec))
    assert [item["code"] for item in found if item["node_id"] == "extra"] == [
        "pricing_block_forbidden"
    ]


@pytest.mark.parametrize("include_summary", [True, False])
def test_the_ai_draft_rules_agree_with_the_pricing_rules(include_summary):
    spec = pricing_demo.workflow(include_summary=include_summary)
    assert types.annotation_source(spec, PRICING) == sdk_validation.review_annotation(spec)
    review = next(node for node in spec.nodes if node.kind == "review")
    reviewed = {name: {"value": name} for name in review.bindings}
    origins = dict.fromkeys(reviewed, "derived")
    packets = [
        (reviewed, origins),
        ({**reviewed, "ai_summary": "A draft."}, {**origins, "ai_summary": "ai_draft"}),
        ({**reviewed, "ai_summary": 7}, {**origins, "ai_summary": "ai_draft"}),
        ({**reviewed, "other": "text"}, {**origins, "other": "ai_draft"}),
        (reviewed, {**origins, next(iter(origins)): "ai_draft"}),
        (reviewed, {}),
    ]
    for fields, sources in packets:
        try:
            expected: Any = sdk_validation.approved_result(spec, fields, sources)
        except ValueError:
            expected = ValueError
        try:
            actual: Any = types.saved_fields(spec, PRICING, fields, sources)
        except ValueError:
            actual = ValueError
        assert actual == expected
    drafted = ({**reviewed, "ai_summary": "A draft."}, {**origins, "ai_summary": "ai_draft"})
    if include_summary:
        assert types.saved_fields(spec, PRICING, *drafted) == (reviewed, origins)
    else:
        with pytest.raises(ValueError):
            types.saved_fields(spec, PRICING, *drafted)


def test_a_second_type_is_enforced_by_the_same_check_under_any_workflow_id():
    supplier = _supplier_type()
    data = pricing_tests._renamed(make_bundle().content.workflow, seed=5)
    data["id"] = "supplier-approval-emea"
    spec = Workflow.model_validate(data)
    assert types.structure(spec, supplier) == []

    pricing_tests._remove(kind="review")(data)
    missing = types.structure(Workflow.model_validate(data), supplier)
    assert "type_block_missing" in {issue.code for issue in missing}
    assert any("This supplier approval has no Review block." in i.message for i in missing)

    data = pricing_tests._renamed(make_bundle().content.workflow, seed=6)
    data["id"] = "vendor-checks-emea"
    stranger = pricing_tests._node(data, operation="supplier.policy.v1")
    stranger.update(operation="customer.lookup.v1", label="Something else")
    found = types.structure(Workflow.model_validate(data), supplier)
    (refused,) = [issue for issue in found if issue.code == "type_operation_forbidden"]
    assert refused.node_id == stranger["id"] and "'Something else'" in refused.message
    assert "the Supplier profile or the Regional checklist" in refused.message
    identifiers = {node["id"] for node in data["nodes"]} | {data["id"], "supplier.lookup.v1"}
    assert not any(name in issue.message for issue in found for name in identifiers)


def _pricing_data() -> dict[str, Any]:
    return PRICING.model_dump(mode="json")


def _second_condition(data: dict[str, Any]) -> None:
    data["roles"].append({**data["roles"][0], "role": "again", "node": "again"})


def _no_review_role(data: dict[str, Any]) -> None:
    data["roles"] = [role for role in data["roles"] if role["kind"] != "review"]


def _draft_read_by_a_block(data: dict[str, Any]) -> None:
    review = next(node for node in data["variants"][0]["nodes"] if node["kind"] == "review")
    review["bindings"]["ai_summary"] = {"source": "summary", "field": "summary", "path": []}


def _draft_not_before_the_review(data: dict[str, Any]) -> None:
    for edge in data["variants"][0]["edges"]:
        if edge["target"] == "summary":
            edge["target"] = "review"


def _approval_leads_elsewhere(data: dict[str, Any]) -> None:
    data["variants"][1]["edges"] = [
        edge for edge in data["variants"][1]["edges"] if edge["port"] != "approved"
    ]


def _different_request_fields(data: dict[str, Any]) -> None:
    data["variants"][1]["inputs"][0]["required"] = False


def _another_workflow_id(data: dict[str, Any]) -> None:
    data["variants"][1]["id"] = "some-other-workflow"


def _optional_review(data: dict[str, Any]) -> None:
    next(role for role in data["roles"] if role["kind"] == "review")["required"] = False


@pytest.mark.parametrize(
    "change",
    [
        _second_condition,
        _no_review_role,
        _draft_read_by_a_block,
        _draft_not_before_the_review,
        _approval_leads_elsewhere,
        _different_request_fields,
        _another_workflow_id,
        _optional_review,
    ],
)
def test_a_type_that_breaks_the_certified_policy_cannot_be_defined(change):
    data = _pricing_data()
    assert CertifiedType.model_validate(data).pin() == PRICING.pin()
    change(data)
    with pytest.raises(ValueError):
        CertifiedType.model_validate(data)


def test_a_type_s_pin_changes_with_any_part_of_its_definition():
    data = _pricing_data()
    data["roles"][0]["connect"] = "Connect it differently."
    changed = CertifiedType.model_validate(data).pin()
    assert (changed.id, changed.version) == (PRICING.pin().id, PRICING.pin().version)
    assert changed.digest != PRICING.pin().digest


class _Pinned(Workflow):
    """The field a workflow will carry; used here to state how a pin is resolved."""

    certified_type: TypePin | None = None


def test_a_workflow_belongs_to_a_type_by_its_pin_or_by_a_reserved_id():
    supplier = _supplier_type()
    known = [PRICING, supplier]
    plain = make_bundle().content.workflow
    assert types.applicable(plain, known) is None
    assert types.applicable(pricing_demo.workflow(), known) is PRICING

    pinned = _Pinned.model_validate(
        {**plain.model_dump(mode="json"), "certified_type": supplier.pin().model_dump()}
    )
    assert types.applicable(pinned, known) is supplier
    with pytest.raises(TypeUnavailable):
        types.applicable(pinned, [PRICING])  # an unknown type is refused, never ignored

    stale = supplier.pin().model_copy(update={"digest": "0" * 64})
    with pytest.raises(TypeUnavailable):
        types.applicable(pinned.model_copy(update={"certified_type": stale}), known)

    mislabelled = _Pinned.model_validate(
        {
            **pricing_demo.workflow().model_dump(mode="json"),
            "certified_type": supplier.pin().model_dump(),
        }
    )
    with pytest.raises(TypeUnavailable):
        types.applicable(mislabelled, known)  # the reserved ID belongs to another type

    elsewhere = _Pinned.model_validate(
        {**plain.model_dump(mode="json"), "certified_type": PRICING.pin().model_dump()}
    )
    with pytest.raises(TypeUnavailable):
        types.applicable(elsewhere, known)  # the pricing type accepts one workflow ID only


# What the rest of the product still has to do with these interfaces. Each test below
# states one requirement and is expected to fail until it is met.


@pytest.mark.xfail(strict=True, reason="The workflow format has no certified_type field yet.")
def test_a_workflow_carries_an_optional_type_pin_and_omits_it_when_unset():
    plain = make_bundle().content.workflow
    assert "certified_type" not in plain.model_dump(mode="json")
    pin = _supplier_type().pin()
    pinned = Workflow.model_validate(
        {**plain.model_dump(mode="json"), "certified_type": pin.model_dump()}
    )
    assert pinned.certified_type == pin  # type: ignore[attr-defined]


@pytest.mark.xfail(strict=True, reason="The SDK check does not apply a certified type's rules yet.")
def test_the_sdk_check_and_the_server_check_refuse_the_same_certified_workflows():
    from studio_lab.validation import validate as server_validate

    for name in sorted(pricing_tests.REFUSALS):
        data = pricing_tests._renamed(pricing_demo.workflow(), len(name))
        pricing_tests.REFUSALS[name][0](data)
        spec = Workflow.model_validate(data)
        catalog = pricing_tests.CATALOG
        assert _dumped(sdk_validation.validate(spec, catalog)) == _dumped(
            server_validate(spec, catalog)
        ), name


@pytest.mark.xfail(strict=True, reason="The SDK does not ship the reserved types yet.")
def test_the_sdk_ships_every_type_that_reserves_a_workflow_id():
    shipped = types.builtin()  # type: ignore[attr-defined]
    offered = [pack.descriptor for pack in type_packs.packs() if pack.descriptor.workflow_id]
    assert [kind.pin() for kind in shipped] == [kind.pin() for kind in offered]


@pytest.mark.xfail(strict=True, reason="Bundles and releases cannot carry a certified type yet.")
def test_a_bundle_and_a_release_carry_the_type_of_a_pinned_workflow():
    supplier = _supplier_type()
    bundle = make_bundle().content
    workflow = {**bundle.workflow.model_dump(mode="json"), "certified_type": supplier.pin()}
    operations = [operation.model_dump(mode="json") for operation in bundle.operations]
    carried = supplier.model_dump(mode="json")
    BundleContent.model_validate(
        {"workflow": workflow, "operations": operations, "certified_type": carried}
    )
    ReleaseMaterial.model_validate(
        {
            "spec": workflow,
            "operations": {operation["id"]: operation for operation in operations},
            "team": "lab",
            "certified_type": carried,
        }
    )


_TYPE_NAMES = re.compile(
    r"finance-acr-demo-v1|DEMO_WORKFLOW_ID|PRICING_REVIEW_ID|PRICING_WORKFLOW_ID"
    r"|pricingWorkflowId|pricing_demo\.WORKFLOW_ID"
)
_SHARED_SOURCE = (
    ("studio_lab", "*.py"),
    ("packages/eva-workflow-sdk/src/eva_workflow_sdk", "*.py"),
    ("packages/eva-workflow-client/src", "*.ts"),
    ("studio-ui/src", "*.ts"),
    ("studio-ui/src", "*.tsx"),
)
# A type's own pack, its blueprint data, and the Finance domain may name its workflow.
_MAY_NAME_A_TYPE = re.compile(
    r"^studio_lab/(packs/|pricing_demo\.py|finance|m1_)"
    r"|/(finance|finance_models|finance-models)\.(py|ts)$"
    r"|^studio-ui/src/AcrBusinessEvidence\.tsx$"
)


@pytest.mark.xfail(strict=True, reason="Shared modules still select behaviour by workflow ID.")
def test_only_a_type_s_pack_and_the_finance_domain_name_its_workflow():
    naming = []
    for folder, pattern in _SHARED_SOURCE:
        for path in sorted((ROOT / folder).rglob(pattern)):
            relative = path.relative_to(ROOT).as_posix()
            if _MAY_NAME_A_TYPE.search(relative) or "/dist/" in relative:
                continue
            if _TYPE_NAMES.search(path.read_text(encoding="utf-8")):
                naming.append(relative)
    assert naming == []
