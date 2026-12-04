"""Installing a type pack is all or nothing."""

from contextlib import closing

import pytest

from studio_lab import custom_logic, type_packs
from studio_lab.contracts import Denied
from studio_lab.demo_identities import seed_demo
from studio_lab.row_auth import disposable_store_key
from studio_lab.runtime import Studio
from studio_tests import sample_type
from studio_tests.certified_support import documents
from studio_tests.test_certified_journey import (
    TEAM,
)


def test_a_refused_install_leaves_the_workspace_exactly_as_it_was(tmp_path):
    from eva_workflow_sdk.logic_contract import FrozenLogic

    with closing(Studio(tmp_path / "packs.sqlite", key_provider=disposable_store_key())) as studio:
        seed_demo(studio, TEAM)
        clash = FrozenLogic.model_validate({**sample_type.rule(2).model_dump(), "version": 1})
        custom_logic.install_version(
            studio, TEAM, clash, author="developer", approver="release-owner"
        )
        before = documents(studio)
        with pytest.raises(Denied) as refused:
            type_packs.install(
                studio, TEAM, sample_type.PACK, author="developer", approver="release-owner"
            )
        assert refused.value.code == "logic_conflict"
        assert documents(studio) == before
        assert studio.get("operation", sample_type.MODEL.id, TEAM, required=False) is None
