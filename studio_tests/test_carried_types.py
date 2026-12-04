"""A workflow names its certified type; a bundle or a release carries that exact definition."""

import json
from typing import Any

import pytest
from eva_workflow_sdk import certified_types as types
from eva_workflow_sdk.contracts import TypePin, Workflow, digest

from examples.supplier_approval.build_bundle import make_bundle
from studio_lab import fixtures, pricing_demo, type_packs
from studio_tests import sample_type

PRICING = type_packs.get("pricing-review").descriptor
TICKETS = sample_type.TYPE
PIN = TICKETS.pin().model_dump()


def _at_version(schema_version: int) -> dict[str, Any]:
    """A valid workflow document of each schema version the format has."""
    if schema_version in (1, 2):
        return {**fixtures.template().model_dump(mode="json"), "schema_version": schema_version}
    if schema_version == 3:
        return make_bundle().content.workflow.model_dump(mode="json")
    return sample_type.workflow().model_dump(mode="json")


@pytest.mark.parametrize("schema_version", [1, 2, 3, 4])
def test_an_unpinned_workflow_is_stored_exactly_as_it_was(schema_version):
    document = _at_version(schema_version)
    spec = Workflow.model_validate(document)
    assert spec.schema_version == schema_version and spec.certified_type is None
    forms = [spec.model_dump(), spec.model_dump(mode="json"), json.loads(spec.model_dump_json())]
    assert all("certified_type" not in form for form in forms)
    assert spec.model_dump(mode="json") == document and digest(spec) == digest(document)
    # Naming no type in so many words is the same workflow, stored without the entry.
    explicit = Workflow.model_validate({**document, "certified_type": None})
    assert explicit.model_dump(mode="json") == document and digest(explicit) == digest(document)
    assert "certified_type" not in spec.model_copy(deep=True).model_dump(mode="json")


@pytest.mark.parametrize("schema_version", [1, 2, 3, 4])
def test_a_pin_survives_every_round_trip_at_every_schema_version(schema_version):
    document = {**_at_version(schema_version), "certified_type": PIN}
    spec = Workflow.model_validate(document)
    assert spec.certified_type == TICKETS.pin() and isinstance(spec.certified_type, TypePin)
    assert spec.model_dump(mode="json") == document
    assert spec.model_dump()["certified_type"] == PIN
    for again in (
        Workflow.model_validate(spec.model_dump()),
        Workflow.model_validate(spec.model_dump(mode="json")),
        Workflow.model_validate_json(spec.model_dump_json()),
        Workflow.model_validate_json(json.dumps(document)),
        Workflow.model_validate(spec),
        spec.model_copy(deep=True),
    ):
        assert again.certified_type == TICKETS.pin()
        assert again.model_dump(mode="json") == document and digest(again) == digest(document)


def test_the_pin_is_part_of_a_workflow_s_digest():
    plain = sample_type.workflow()
    pinned = Workflow.model_validate(sample_type.pinned_document())
    other = {**PIN, "digest": "0" * 64}
    repinned = Workflow.model_validate({**sample_type.pinned_document(), "certified_type": other})
    assert len({digest(plain), digest(pinned), digest(repinned)}) == 3
    assert digest(pinned) == digest({**plain.model_dump(mode="json"), "certified_type": PIN})


@pytest.mark.parametrize(
    "pin",
    [
        {**PIN, "digest": "not-a-digest"},
        {**PIN, "version": 0},
        {**PIN, "version": True},
        {**PIN, "id": "Ticket Review"},
        {"id": PIN["id"], "version": PIN["version"]},
        {**PIN, "label": "Ticket review"},
        "ticket-review",
        [PIN],
    ],
)
def test_a_malformed_pin_is_refused(pin):
    with pytest.raises(ValueError):
        Workflow.model_validate(
            {**sample_type.workflow().model_dump(mode="json"), "certified_type": pin}
        )


def test_the_pin_decides_which_type_governs_a_workflow():
    pinned = Workflow.model_validate(sample_type.pinned_document(workflow_id="tickets-emea"))
    assert types.applicable(pinned, [PRICING, TICKETS]) is TICKETS
    assert types.applicable(sample_type.workflow(), [PRICING, TICKETS]) is None
    assert types.applicable(pricing_demo.workflow(), [PRICING, TICKETS]) is PRICING
    with pytest.raises(types.TypeUnavailable):
        types.applicable(pinned, [PRICING])
    # A pin put on after the workflow was read counts as much as one it was read with.
    later = sample_type.workflow().model_copy(update={"certified_type": TICKETS.pin()})
    assert types.applicable(later, [TICKETS]) is TICKETS
    assert Workflow.model_validate(later).model_dump(mode="json") == sample_type.pinned_document()
