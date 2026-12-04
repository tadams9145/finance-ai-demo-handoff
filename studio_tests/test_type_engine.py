"""The server applies a certified type by reading it, never by a workflow's ID."""

import inspect

from eva_workflow_sdk import validation as sdk_validation

from studio_lab import pricing_demo, pricing_validation, type_packs
from studio_lab import validation as server_validation
from studio_lab.packs import pricing as pricing_pack
from studio_tests import sample_type
from studio_tests import test_pricing_validation as pricing_tests


def _dumped(issues):
    return [issue.model_dump() for issue in issues]


def test_the_server_check_is_the_sdk_check_with_the_same_signature():
    server = inspect.signature(server_validation.validate)
    assert server == inspect.signature(sdk_validation.validate)
    model = pricing_tests.CATALOG["model.summary.v1"]
    plain = model.model_copy(update={"connection": "snowflake-fixture"})
    catalog = {**pricing_tests.CATALOG, model.id: plain}
    spec = pricing_demo.workflow()
    # The server once left this to the release pin; it now answers as the SDK does.
    found = server_validation.validate(spec, catalog)
    assert _dumped(found) == _dumped(sdk_validation.validate(spec, catalog))
    assert [issue.code for issue in found] == ["pricing_part_origin"]


def test_the_server_check_applies_the_types_and_rule_approvals_it_is_given():
    spec = sample_type.workflow(version=2).model_copy(
        update={"certified_type": sample_type.TYPE.pin()}
    )
    catalog = {sample_type.MODEL.id: sample_type.MODEL}
    unknown = server_validation.validate(spec, catalog)
    assert [issue.code for issue in unknown] == ["certified_type_unavailable"]
    approved = {(sample_type.RULE_ID, 1): sample_type.rule(1).digest}
    found = server_validation.validate(
        spec, catalog, types=[sample_type.TYPE], approved_rules=approved
    )
    assert [issue.code for issue in found] == ["rule_unapproved"]
    assert server_validation.validate(spec, catalog, types=[sample_type.TYPE]) == []


def test_the_pricing_pack_reads_its_wording_from_the_pricing_tables():
    roles = {role.role: role for role in pricing_pack.DESCRIPTOR.roles}
    assert {name: role.label for name, role in roles.items()} == pricing_validation._PLAIN
    assert {name: role.node for name, role in roles.items()} == pricing_validation._BLUEPRINT_IDS
    assert {name: role.connect for name, role in roles.items()} == pricing_validation._CONNECT
    assert {
        name: role.draft_use for name, role in roles.items()
    } == pricing_validation._DRAFT_TARGET
    assert type_packs.get("pricing-review").descriptor is pricing_pack.DESCRIPTOR
