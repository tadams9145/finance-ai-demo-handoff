"""A workflow belongs to a certified type or to none."""

from examples.supplier_approval.build_bundle import make_bundle
from studio_lab import pricing_demo, type_packs
from studio_lab.fixtures import template


def test_the_pricing_review_is_a_certified_type_with_or_without_its_ai_summary():
    for include_summary in (True, False):
        spec = pricing_demo.workflow(include_summary=include_summary)
        assert type_packs.certified_type_of(spec) == "pricing-review"


def test_other_workflows_belong_to_no_certified_type():
    assert type_packs.certified_type_of(template()) is None
    assert type_packs.certified_type_of(make_bundle().content.workflow) is None
