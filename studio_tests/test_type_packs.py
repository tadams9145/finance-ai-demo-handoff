"""The Studio offers each certified type as a pack; a workflow belongs to one type or to none."""

import pytest

from examples.supplier_approval.build_bundle import make_bundle
from studio_lab import pricing_demo, type_packs
from studio_lab.fixtures import template
from studio_tests import test_pricing_runtime as pricing_runtime


def test_the_pricing_review_is_a_certified_type_with_or_without_its_ai_summary():
    for include_summary in (True, False):
        spec = pricing_demo.workflow(include_summary=include_summary)
        assert type_packs.certified_type_of(spec) == "pricing-review"
        assert type_packs.for_workflow(spec) is type_packs.get("pricing-review")


def test_other_workflows_belong_to_no_certified_type():
    assert type_packs.certified_type_of(template()) is None
    assert type_packs.certified_type_of(make_bundle().content.workflow) is None


def test_every_pack_module_is_offered_once_and_an_unknown_type_is_not():
    offered = [pack.descriptor.id for pack in type_packs.packs()]
    assert offered == sorted(set(offered)) and "pricing-review" in offered
    with pytest.raises(KeyError):
        type_packs.get("no-such-type")


def test_the_pricing_pack_supplies_its_parts_cases_and_request_form():
    pack = type_packs.get("pricing-review")
    assert [op.id for op in pack.operations()] == [op.id for op in pricing_demo.operations()]
    variants = [pricing_demo.workflow(include_summary=flag) for flag in (True, False)]
    assert pack.descriptor.variants == variants

    cases = pack.example_cases()
    assert [(c.name, c.action, c.expected_outcome, c.expected) for c in cases] == [
        (c.name, c.action, c.expected_outcome, {"route": c.expected_route})
        for c in pricing_demo.example_cases()
    ]
    observed = {item.name for item in pack.observed}
    assert all(set(case.expected) <= observed for case in cases)

    assert [field.name for field in pack.form] == ["requested", "opa_status"]
    now = pricing_runtime.NOW
    built = pack.build_input({"requested": "105.00", "opa_status": "in_flight"}, now)
    pricing_demo.PricingInput.model_validate(built)
    dossier = built["dossier"]
    assert dossier["changes"][0]["requested"] == "105.00"
    assert (dossier["opa_status"], dossier["source_as_of"]) == ("in_flight", now)
    defaults = pack.build_input({field.name: field.default for field in pack.form}, now)
    assert defaults["dossier"]["opa_status"] == "none"

    later = "2026-12-03T15:10:00+00:00"
    assert pack.refresh_input(built, later)["dossier"]["source_as_of"] == later


def test_a_pack_reads_the_values_a_case_may_assert_on_from_the_review_packet():
    pack = type_packs.get("pricing-review")
    assert pack.observe({"route": {"action": "return", "role": "Demo sales admin"}}) == {
        "route": "return"
    }
    assert pack.observe({"route": "return"}) == {"route": None}
    assert pack.observe({}) == {"route": None}


def test_the_pricing_pack_prepares_a_request_so_that_it_can_be_submitted(tmp_path):
    service, release = pricing_runtime._studio(tmp_path)
    try:
        pack = type_packs.for_workflow(pricing_demo.workflow())
        assert pack is not None
        inputs = pack.build_input({"requested": "120.00", "opa_status": "none"}, service.clock())
        pack.before_submit(service, "lab", "requester", inputs)
        run = service.submit("lab", release["id"], inputs, "pack-submit-0001", actor="requester")
        assert service.work_next()
        assert service.view("lab", run["id"])["status"] == "awaiting_review"
    finally:
        service.close()
