"""A workflow names its certified type; a bundle or a release carries that exact definition."""

import json
from pathlib import Path
from typing import Any

import pytest
from eva_workflow_sdk import ReleaseContract, WorkflowBundle, __version__, generate_client
from eva_workflow_sdk import certified_types as types
from eva_workflow_sdk.bundles import BundleContent, Scenario
from eva_workflow_sdk.certified_types import CertifiedType
from eva_workflow_sdk.cli import main as cli
from eva_workflow_sdk.consumer_lock import check_consumer_lock, load_consumer_lock
from eva_workflow_sdk.contracts import (
    ReleaseMaterial,
    ReleaseRecord,
    TypePin,
    Workflow,
    digest,
    encoded,
)
from eva_workflow_sdk.integration import generate_integration_project, write_integration_project

from examples.supplier_approval.build_bundle import make_bundle
from studio_lab import fixtures, pricing_demo, type_packs
from studio_tests import sample_type

PRICING = type_packs.get("pricing-review").descriptor
TICKETS = sample_type.TYPE
PIN = TICKETS.pin().model_dump()
CARRIED = TICKETS.document()
OPERATIONS = [sample_type.MODEL.model_dump(mode="json")]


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


# Bundles.


def _content(**options: Any) -> dict[str, Any]:
    """The wire content of a bundle that holds a pinned ticket review and its definition."""
    workflow = sample_type.pinned_document(**options)
    used = {node.get("operation") for node in workflow["nodes"]}
    operations = [operation for operation in OPERATIONS if operation["id"] in used]
    return {"workflow": workflow, "operations": operations, "certified_type": TICKETS.document()}


def _material(**options: Any) -> dict[str, Any]:
    content = _content(**options)
    return {
        "spec": content["workflow"],
        "operations": {operation["id"]: operation for operation in content["operations"]},
        "team": "lab",
        "certified_type": content["certified_type"],
    }


def _other_definition() -> dict[str, Any]:
    return {**TICKETS.document(), "noun": "something else"}


@pytest.mark.parametrize("include_summary", [True, False])
def test_a_bundle_carries_the_exact_definition_of_its_pinned_workflow(include_summary):
    content = BundleContent.model_validate_json(
        json.dumps(_content(include_summary=include_summary))
    )
    assert isinstance(content.certified_type, CertifiedType)
    assert content.certified_type.pin() == TICKETS.pin() == content.workflow.certified_type
    assert content.model_dump(mode="json")["certified_type"] == CARRIED
    assert content.model_dump()["certified_type"] == CARRIED

    built = WorkflowBundle.build(
        content.workflow,
        content.operations,
        [Scenario(name="waits", inputs=content.workflow.example_input, status="awaiting_review")],
        certified_type=TICKETS,
    )
    assert built.version == 2 and built.digest == digest(built.content)
    wire = json.loads(built.dumps())
    assert wire["content"]["certified_type"] == CARRIED
    assert wire["content"]["workflow"]["certified_type"] == PIN
    loaded = WorkflowBundle.load(built.dumps())
    assert loaded == built and loaded.dumps() == built.dumps()
    assert loaded.content.certified_type is not None
    assert loaded.content.certified_type.pin() == TICKETS.pin()
    # The definition is part of what the digest covers.
    without = digest(
        {key: value for key, value in wire["content"].items() if key != "certified_type"}
    )
    assert built.digest != without


def test_a_carried_definition_is_what_the_bundle_is_checked_against():
    # The ticket type is not shipped with the SDK, so only the carried definition knows it.
    assert TICKETS.pin() not in {kind.pin() for kind in types.builtin()}
    refused = _content()
    refused["workflow"]["nodes"] = [
        n for n in refused["workflow"]["nodes"] if n["kind"] != "review"
    ]
    refused["workflow"]["edges"] = [
        edge for edge in refused["workflow"]["edges"] if "review" not in edge.values()
    ]
    with pytest.raises(ValueError, match="not valid"):
        BundleContent.model_validate(refused)
    drafted = _content()
    for node in drafted["workflow"]["nodes"]:
        if node["kind"] in ("review", "publish"):
            node["bindings"]["drafted"] = {
                "source": "summary",
                "field": types.draft_output(sample_type.MODEL),
            }
    with pytest.raises(ValueError, match="not valid"):
        BundleContent.model_validate(drafted)
    # The same graph with no pin is an ordinary workflow, which may save a draft as a note.
    del drafted["workflow"]["certified_type"], drafted["certified_type"]
    BundleContent.model_validate(drafted)


def _unpinned_with_a_definition() -> dict[str, Any]:
    content = _content()
    del content["workflow"]["certified_type"]
    return content


def _reserved_id_with_its_definition() -> dict[str, Any]:
    bundle = WorkflowBundle.build(pricing_demo.workflow(), pricing_demo.operations())
    return {**bundle.content.model_dump(mode="json"), "certified_type": PRICING.document()}


def _stale_pin() -> dict[str, Any]:
    content = _content()
    content["workflow"]["certified_type"] = {**PIN, "digest": "0" * 64}
    return content


def _pinned_to_another_version() -> dict[str, Any]:
    content = _content()
    content["workflow"]["certified_type"] = {**PIN, "version": 2}
    return content


WRONGLY_CARRIED = {
    "a different definition": lambda: {**_content(), "certified_type": _other_definition()},
    "no definition": lambda: {**_content(), "certified_type": None},
    "the entry left out": lambda: {k: v for k, v in _content().items() if k != "certified_type"},
    "a definition with no pinned workflow": _unpinned_with_a_definition,
    "a definition for a reserved id": _reserved_id_with_its_definition,
    "a pin with another digest": _stale_pin,
    "a pin with another version": _pinned_to_another_version,
    "only a pin in place of the definition": lambda: {**_content(), "certified_type": PIN},
    "an invalid definition": lambda: {
        **_content(),
        "certified_type": {**TICKETS.document(), "roles": TICKETS.document()["roles"][:1]},
    },
    "two definitions": lambda: {**_content(), "certified_type": [CARRIED, CARRIED]},
}


@pytest.mark.parametrize("name", sorted(WRONGLY_CARRIED))
def test_a_bundle_refuses_a_definition_that_is_not_exactly_its_workflow_s(name):
    content = WRONGLY_CARRIED[name]()
    with pytest.raises(ValueError):
        BundleContent.model_validate(content)
    with pytest.raises(ValueError):
        BundleContent.model_validate_json(json.dumps(content))
    wire = {
        "format": "eva.workflow.bundle",
        "version": 2 if content["workflow"]["schema_version"] == 4 else 1,
        "content": content,
        "digest": digest(content),
    }
    with pytest.raises(ValueError, match="Invalid workflow bundle"):
        WorkflowBundle.load(json.dumps(wire))


def test_a_bundle_cannot_be_built_for_a_pinned_workflow_without_its_definition():
    pinned = Workflow.model_validate(sample_type.pinned_document())
    with pytest.raises(ValueError):
        WorkflowBundle.build(pinned, [sample_type.MODEL])
    with pytest.raises(ValueError):
        WorkflowBundle.build(pinned, [sample_type.MODEL], certified_type=PRICING)
    with pytest.raises(ValueError):
        WorkflowBundle.build(sample_type.workflow(), [sample_type.MODEL], certified_type=TICKETS)
    assert WorkflowBundle.build(pinned, [sample_type.MODEL], certified_type=TICKETS).content


def test_a_carried_definition_is_stored_as_it_was_validated_whatever_is_done_to_it_later():
    bundle = WorkflowBundle.build(
        Workflow.model_validate(sample_type.pinned_document()),
        [sample_type.MODEL],
        certified_type=TICKETS,
    )
    before = bundle.dumps()
    assert bundle.content.certified_type is not None
    bundle.content.certified_type.variants[0].nodes[0].label = "Something else"
    assert bundle.dumps() == before and bundle.content.model_dump(mode="json")[
        "certified_type"
    ] == (CARRIED)
    tampered = json.loads(before)
    tampered["content"]["certified_type"]["noun"] = "something else"
    with pytest.raises(ValueError, match="Invalid workflow bundle"):
        WorkflowBundle.load(json.dumps(tampered))
    tampered["digest"] = digest(tampered["content"])
    with pytest.raises(ValueError, match="Invalid workflow bundle"):
        WorkflowBundle.load(json.dumps(tampered))


def test_an_unpinned_bundle_is_stored_exactly_as_it_was():
    for bundle in (
        make_bundle(),
        WorkflowBundle.build(pricing_demo.workflow(), pricing_demo.operations()),
        WorkflowBundle.build(sample_type.workflow(), [sample_type.MODEL]),
    ):
        content = bundle.content.model_dump(mode="json")
        assert bundle.content.certified_type is None and "certified_type" not in content
        assert set(content) == {"workflow", "operations", "tests"}
        assert bundle.digest == digest(content)
        again = WorkflowBundle.load(bundle.dumps())
        assert again.digest == bundle.digest and again.dumps() == bundle.dumps()
        built = WorkflowBundle.build(
            bundle.content.workflow,
            bundle.content.operations,
            bundle.content.tests,
            certified_type=None,
        )
        assert built.dumps() == bundle.dumps()


# Releases.


def _contract(version: int = 1, **options: Any) -> ReleaseContract:
    material = ReleaseMaterial.model_validate(_material(**options))
    return ReleaseContract(
        schema_version=2,
        release=ReleaseRecord(
            id=f"rel_{version:024x}",
            workflow_id=material.spec.id,
            version=version,
            digest=digest(material),
            material=material,
            created_at="2026-11-17T00:00:00Z",
        ),
    )


@pytest.mark.parametrize("include_summary", [True, False])
def test_a_release_carries_the_exact_definition_of_its_pinned_workflow(include_summary):
    document = _material(include_summary=include_summary)
    material = ReleaseMaterial.model_validate_json(json.dumps(document))
    assert isinstance(material.certified_type, CertifiedType)
    assert material.certified_type.pin() == TICKETS.pin() == material.spec.certified_type
    assert material.model_dump(mode="json") == document
    assert material.model_dump()["certified_type"] == CARRIED
    assert digest(material) == digest(document)
    again = ReleaseMaterial.model_validate(material)
    assert again.certified_type is not None and again.certified_type.pin() == TICKETS.pin()
    without = {key: value for key, value in document.items() if key != "certified_type"}
    assert digest(material) != digest(without)


@pytest.mark.parametrize("name", sorted(WRONGLY_CARRIED))
def test_a_release_refuses_a_definition_that_is_not_exactly_its_workflow_s(name):
    content = WRONGLY_CARRIED[name]()
    material = {
        "spec": content["workflow"],
        "operations": {operation["id"]: operation for operation in content["operations"]},
        "team": "lab",
        **({"certified_type": content["certified_type"]} if "certified_type" in content else {}),
    }
    with pytest.raises(ValueError):
        ReleaseMaterial.model_validate(material)
    with pytest.raises(ValueError):
        ReleaseMaterial.model_validate_json(json.dumps(material))
    wire = {
        "schema_version": 2 if content["workflow"]["schema_version"] == 4 else 1,
        "release": {
            "id": f"rel_{7:024x}",
            "workflow_id": content["workflow"]["id"],
            "version": 1,
            "digest": digest(material),
            "material": material,
            "created_at": "2026-11-17T00:00:00Z",
        },
    }
    with pytest.raises(ValueError, match="Invalid release contract"):
        ReleaseContract.load(json.dumps(wire))


def test_a_release_is_checked_against_the_definition_it_carries():
    refused = _material()
    refused["spec"]["nodes"] = [n for n in refused["spec"]["nodes"] if n["kind"] != "review"]
    refused["spec"]["edges"] = [e for e in refused["spec"]["edges"] if "review" not in e.values()]
    with pytest.raises(ValueError, match="invalid for its pinned operations"):
        ReleaseMaterial.model_validate(refused)
    ReleaseMaterial.model_validate(_material())


def test_a_pinned_release_loads_verifies_and_is_stored_with_its_definition():
    contract = _contract()
    text = contract.dumps()
    wire = json.loads(text)
    assert wire["release"]["material"]["certified_type"] == CARRIED
    assert wire["release"]["material"]["spec"]["certified_type"] == PIN
    assert wire["release"]["digest"] == digest(wire["release"]["material"])
    loaded = ReleaseContract.load(text)
    assert loaded == contract and loaded.dumps() == text
    kept = loaded.release.material.certified_type
    assert kept is not None and kept.pin() == TICKETS.pin()

    tampered = json.loads(text)
    tampered["release"]["material"]["certified_type"]["noun"] = "something else"
    with pytest.raises(ValueError, match="Invalid release contract"):
        ReleaseContract.load(json.dumps(tampered))
    tampered["release"]["digest"] = digest(tampered["release"]["material"])
    with pytest.raises(ValueError, match="Invalid release contract"):
        ReleaseContract.load(json.dumps(tampered))
    dropped = json.loads(text)
    del dropped["release"]["material"]["certified_type"]
    dropped["release"]["digest"] = digest(dropped["release"]["material"])
    with pytest.raises(ValueError, match="Invalid release contract"):
        ReleaseContract.load(json.dumps(dropped))

    # A change made to the definition in memory does not reach what is stored.
    assert contract.release.material.certified_type is not None
    contract.release.material.certified_type.variants[0].nodes[0].label = "Something else"
    assert contract.dumps() == text


def test_a_pinned_release_gives_its_bundle_and_its_consumer_lock_offline():
    contract = _contract()
    content = contract.bundle()
    assert content.certified_type is not None and content.certified_type.pin() == TICKETS.pin()
    assert content.workflow == contract.release.material.spec
    assert [operation.id for operation in content.operations] == [sample_type.MODEL.id]
    lock = load_consumer_lock(encoded(contract.manifest("0.10.0")))
    assert check_consumer_lock(lock, contract) == lock
    assert lock["release_digest"] == contract.release.digest
    assert set(lock["logic_digests"]) == {sample_type.rule(1).digest}
    unpinned = ReleaseMaterial(
        spec=sample_type.workflow(),
        operations={sample_type.MODEL.id: sample_type.MODEL},
        team="lab",
    )
    # The lock names the release, so it has the same entries with or without a type.
    assert set(lock) == set(
        ReleaseContract(
            schema_version=2,
            release=ReleaseRecord(
                id=f"rel_{2:024x}",
                workflow_id=unpinned.spec.id,
                version=1,
                digest=digest(unpinned),
                material=unpinned,
                created_at="2026-11-17T00:00:00Z",
            ),
        ).manifest("0.10.0")
    )


@pytest.mark.parametrize("language", ["python", "typescript"])
def test_a_pinned_release_exports_a_project_that_carries_its_definition(language, tmp_path):
    contract = _contract()
    project = generate_integration_project(contract, language)
    assert project["release-contract.json"] == contract.dumps()
    exported = ReleaseContract.load(project["release-contract.json"])
    assert exported == contract
    kept = exported.release.material.certified_type
    assert kept is not None and kept.pin() == TICKETS.pin()
    lock = load_consumer_lock(project["consumer-lock.json"])
    assert check_consumer_lock(lock, exported) == lock
    assert json.loads(project["example-input.json"]) == contract.release.material.spec.example_input
    assert "pricing_request.py" not in project
    written = write_integration_project(contract, language, tmp_path / "worker")
    assert written == project
    on_disk = (tmp_path / "worker" / "release-contract.json").read_text(encoding="utf-8")
    assert ReleaseContract.load(on_disk) == contract


def test_the_generated_python_client_of_a_pinned_release_loads_its_own_contract():
    contract = _contract()
    generated: dict[str, Any] = {}
    exec(generate_client(contract, "python"), generated)
    assert generated["release_contract_json"] == contract.dumps()
    embedded = ReleaseContract.load(generated["release_contract_json"])
    assert embedded == contract and generated["manifest"] == contract.manifest(__version__)
    assert embedded.release.material.certified_type is not None
    assert embedded.release.material.certified_type.pin() == TICKETS.pin()


def test_an_unpinned_release_is_stored_exactly_as_it_was():
    for spec, operations in (
        (sample_type.workflow(), {sample_type.MODEL.id: sample_type.MODEL}),
        (pricing_demo.workflow(), {op.id: op for op in pricing_demo.operations()}),
        (fixtures.template(), {op.id: op for op in fixtures.operations()}),
    ):
        material = ReleaseMaterial(spec=spec, operations=operations, team="lab")
        dumped = material.model_dump(mode="json")
        assert material.certified_type is None and set(dumped) == {"spec", "operations", "team"}
        assert digest(material) == digest(dumped)
        assert ReleaseMaterial.model_validate(dumped).model_dump(mode="json") == dumped
        explicit = ReleaseMaterial.model_validate({**dumped, "certified_type": None})
        assert explicit.model_dump(mode="json") == dumped


def test_the_checked_in_pricing_starter_still_loads_with_nothing_carried():
    root = Path(types.__file__).parent / "templates" / "pricing-review"
    text = (root / "workflow.bundle.json").read_text(encoding="utf-8")
    bundle = WorkflowBundle.load(text)
    assert bundle.content.certified_type is None and bundle.content.workflow.certified_type is None
    assert bundle.dumps() == text


# The command line.


def _written(tmp_path: Path, name: str, document: Any) -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def _said(capsys: Any) -> dict[str, Any]:
    said: dict[str, Any] = json.loads(capsys.readouterr().out)
    return said


@pytest.mark.parametrize("include_summary", [True, False])
def test_the_pack_command_keeps_the_definition_a_pinned_workflow_carries(
    include_summary, tmp_path, capsys
):
    content = _content(include_summary=include_summary)
    source, packed = _written(tmp_path, "content.json", content), tmp_path / "packed.json"
    assert cli(["pack", str(source), str(packed)]) == 0
    reported = _said(capsys)
    bundle = WorkflowBundle.load(packed.read_bytes())
    assert reported == {"valid": True, "digest": bundle.digest, "executed": False}
    wire = json.loads(packed.read_text(encoding="utf-8"))
    assert wire["content"] == {**content, "tests": []}
    assert wire["digest"] == digest(wire["content"])
    assert bundle.content.certified_type is not None
    assert (
        bundle.content.certified_type.pin()
        == TICKETS.pin()
        == bundle.content.workflow.certified_type
    )
    # What it wrote verifies again, and packing it a second time changes nothing.
    assert cli(["validate", str(packed)]) == 0
    assert _said(capsys)["digest"] == bundle.digest
    again = tmp_path / "again.json"
    assert (
        cli(["pack", str(_written(tmp_path, "again-content.json", wire["content"])), str(again)])
        == 0
    )
    capsys.readouterr()
    assert again.read_bytes() == packed.read_bytes()


@pytest.mark.parametrize("name", sorted(WRONGLY_CARRIED))
def test_the_pack_command_refuses_content_whose_definition_is_not_its_workflow_s(
    name, tmp_path, capsys
):
    source, packed = (
        _written(tmp_path, "content.json", WRONGLY_CARRIED[name]()),
        tmp_path / "packed.json",
    )
    assert cli(["pack", str(source), str(packed)]) == 2
    said = _said(capsys)
    assert (said["valid"], said["code"]) == (False, "invalid_document")
    assert not packed.exists()


def test_the_pack_command_stores_unpinned_content_exactly_as_before(tmp_path, capsys):
    unpinned = make_bundle()
    source = _written(tmp_path, "content.json", unpinned.content.model_dump(mode="json"))
    packed = tmp_path / "packed.json"
    assert cli(["pack", str(source), str(packed)]) == 0
    assert _said(capsys)["digest"] == unpinned.digest
    assert packed.read_text(encoding="utf-8") == unpinned.dumps()


def test_the_other_offline_commands_read_a_pinned_bundle_and_a_pinned_release(tmp_path, capsys):
    bundle = WorkflowBundle.build(
        Workflow.model_validate(sample_type.pinned_document()),
        [sample_type.MODEL],
        certified_type=TICKETS,
    )
    stored = tmp_path / "workflow.bundle.json"
    stored.write_text(bundle.dumps(), encoding="utf-8")
    assert cli(["validate", str(stored)]) == 0
    assert _said(capsys)["digest"] == bundle.digest
    assert cli(["generate-types", str(stored), "--language", "python"]) == 0
    assert "queue" in capsys.readouterr().out
    assert cli(["diff", str(stored), str(stored)]) == 0
    capsys.readouterr()

    contract = _contract()
    release = tmp_path / "release-contract.json"
    release.write_text(contract.dumps(), encoding="utf-8")
    lock = _written(tmp_path, "consumer-lock.json", contract.manifest(__version__))
    assert cli(["check-lock", str(lock), str(release)]) == 0
    assert _said(capsys)["status"] == "compatible"
    assert cli(["compare-releases", str(release), str(release), "--lock", str(lock)]) == 0
    said = _said(capsys)
    assert (said["status"], said["changes"]) == ("compatible", [])
    client = tmp_path / "workflow.py"
    assert (
        cli(["generate-client", str(release), "--language", "python", "--output", str(client)]) == 0
    )
    capsys.readouterr()
    generated: dict[str, Any] = {}
    exec(client.read_text(encoding="utf-8"), generated)
    assert ReleaseContract.load(generated["release_contract_json"]) == contract
