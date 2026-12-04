"""The SDK ships every certified type that reserves a workflow ID, generated from the packs."""

import json
import sys
from dataclasses import replace
from importlib.resources import files

import pytest
from eva_workflow_sdk import certified_types as types
from eva_workflow_sdk.certified_types import CertifiedType

from scripts import build_certified_types
from studio_lab import pricing_demo, type_packs
from studio_lab.packs import pricing as pricing_pack
from studio_tests import sample_type

SHIPPED = files("eva_workflow_sdk").joinpath("certified_types.json")


def _reserving():
    return [pack.descriptor for pack in type_packs.packs() if pack.descriptor.workflow_id]


def test_the_shipped_definitions_are_exactly_the_ones_the_studio_offers():
    offered = _reserving()
    assert [kind.id for kind in offered] == ["pricing-review"]
    assert [kind.pin() for kind in build_certified_types.reserving()] == [
        kind.pin() for kind in offered
    ]
    shipped = types.builtin()
    assert [kind.pin() for kind in shipped] == [kind.pin() for kind in offered]
    assert [kind.document() for kind in shipped] == [kind.document() for kind in offered]
    # A type that reserves no workflow ID travels with its workflow, so it is not shipped.
    assert sample_type.TYPE.pin() not in {kind.pin() for kind in shipped}
    assert all(kind.workflow_id is not None for kind in shipped)


def test_the_definitions_are_read_from_package_data_with_no_studio_at_all(monkeypatch):
    types.builtin.cache_clear()
    with monkeypatch.context() as without_studio:
        for name in [name for name in sys.modules if name.split(".")[0] == "studio_lab"]:
            without_studio.setitem(sys.modules, name, None)
        with pytest.raises(ImportError):
            __import__("studio_lab")
        shipped = types.builtin()
        governing = types.applicable(pricing_demo.workflow(), shipped)
    assert governing is not None and governing.workflow_id == pricing_demo.WORKFLOW_ID
    assert governing.pin() == type_packs.get("pricing-review").descriptor.pin()
    document = json.loads(SHIPPED.read_text(encoding="utf-8"))
    assert [item["id"] for item in document["types"]] == [kind.id for kind in shipped]


def test_the_built_in_types_are_the_same_definitions_on_every_call():
    first = types.builtin()
    assert isinstance(first, tuple) and types.builtin() is first
    before = [kind.pin() for kind in first]
    try:
        first[0].variants[0].nodes[0].equals = "something else"  # a field, not the definition
        assert [kind.pin() for kind in types.builtin()] == before
        assert types.structure(pricing_demo.workflow(), first[0]) == []
    finally:
        types.builtin.cache_clear()


def test_the_generator_writes_the_shipped_file_and_its_check_detects_any_difference(
    tmp_path, capsys
):
    assert SHIPPED.read_text(encoding="utf-8") == build_certified_types.shipped_text()
    assert build_certified_types.SHIPPED.read_bytes() == SHIPPED.read_bytes()

    def run(*arguments: str) -> int:
        status = build_certified_types.main(list(arguments))
        capsys.readouterr()
        return status

    assert run("--check") == 0  # the shipped file is what the packs offer now
    copy = tmp_path / "certified_types.json"
    assert run("--check", "--output", str(copy)) == 1  # a missing file is a difference
    assert not copy.exists()
    assert run("--output", str(copy)) == 0
    assert copy.read_bytes() == SHIPPED.read_bytes()
    assert run("--check", "--output", str(copy)) == 0

    edited = json.loads(copy.read_text(encoding="utf-8"))
    edited["types"][0]["noun"] = "price review"
    by_hand = json.dumps(edited, indent=2, sort_keys=True) + "\n"
    copy.write_text(by_hand, encoding="utf-8")
    assert run("--check", "--output", str(copy)) == 1
    assert copy.read_text(encoding="utf-8") == by_hand  # the check writes nothing


def _moved_on(change) -> type_packs.TypePack:
    """The pricing pack after an edit to its type that the shipped file does not have yet."""
    document = pricing_pack.PACK.descriptor.document()
    change(document)
    return replace(pricing_pack.PACK, descriptor=CertifiedType.model_validate(document))


def _reworded(document):
    document["noun"] = "price review"


def _regraphed(document):
    for variant in document["variants"]:
        for node in variant["nodes"]:
            if node["kind"] in ("review", "publish"):
                node["bindings"].pop("note")


@pytest.mark.parametrize("change", [_reworded, _regraphed])
def test_a_pack_that_moves_on_from_the_shipped_file_fails_the_check_and_can_be_regenerated(
    change, tmp_path, monkeypatch, capsys
):
    moved = _moved_on(change)
    monkeypatch.setattr(pricing_pack, "PACK", moved)
    assert build_certified_types.main(["--check"]) == 1
    assert "certified_types.json" in capsys.readouterr().out
    copy = tmp_path / "certified_types.json"
    assert build_certified_types.main(["--output", str(copy)]) == 0
    (written,) = json.loads(copy.read_text(encoding="utf-8"))["types"]
    assert CertifiedType.model_validate(written).pin() == moved.descriptor.pin()
    assert moved.descriptor.pin() != types.builtin()[0].pin()


def test_the_generator_does_not_need_the_shipped_file_to_agree_with_the_packs_already():
    # The Studio holds a pack to the SDK's check, which reads the shipped file. A pack whose
    # graphs have changed is therefore refused until the file is regenerated from it.
    moved = _moved_on(_regraphed)
    with pytest.raises(ValueError, match="not valid for its operations"):
        type_packs.check(moved)
    type_packs.check(pricing_pack.PACK)
