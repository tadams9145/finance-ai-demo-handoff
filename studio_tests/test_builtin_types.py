"""The SDK ships every certified type that reserves a workflow ID, generated from the packs."""

import json
import sys
from importlib.resources import files

import pytest
from eva_workflow_sdk import certified_types as types

from scripts import build_certified_types
from studio_lab import pricing_demo, type_packs
from studio_tests import sample_type

SHIPPED = files("eva_workflow_sdk").joinpath("certified_types.json")


def _reserving():
    return [pack.descriptor for pack in type_packs.packs() if pack.descriptor.workflow_id]


def test_the_shipped_definitions_are_exactly_the_ones_the_studio_offers():
    offered = _reserving()
    assert [kind.id for kind in offered] == ["pricing-review"]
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


def test_the_check_fails_when_a_pack_s_definition_moves_on_from_the_shipped_one(
    monkeypatch, capsys
):
    pricing = type_packs.get("pricing-review")
    renamed = pricing.descriptor.model_copy(update={"noun": "price review"})
    changed = type(pricing)(**{**pricing.__dict__, "descriptor": renamed})
    monkeypatch.setattr(type_packs, "packs", lambda: (changed,))
    assert build_certified_types.main(["--check"]) == 1
    assert "certified_types.json" in capsys.readouterr().out
