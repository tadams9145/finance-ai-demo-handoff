"""Rule authoring rights survive upgrades and follow the person's current role."""

from contextlib import closing

import pytest

from studio_lab import finance
from studio_lab.demo_identities import PERMISSIONS, seed_demo
from studio_lab.runtime import Studio
from studio_tests.test_pricing_hosted import ANALYST, DEVELOPER
from studio_tests.test_pricing_hosted import studio as hosted_studio  # noqa: F401

V2_DEVELOPER = ["read", "submit", "author", "author_uncertified", "publish"]
V2_AUTHOR = ["read", "author", "author_uncertified", "publish", "submit", "synthetic_ledger_write"]


def principal(rights):
    return {"enabled": True, "permissions": rights}


def rights(studio, subject):
    return set(studio.get("principal", subject, "lab")["permissions"])


def seed_v2(path, developer=V2_DEVELOPER, author=V2_AUTHOR):
    with closing(Studio(path)) as studio:
        for table in ("studio", "demo"):
            studio.put("role_table", table, "lab", {"version": 2})
        studio.put("principal", "developer", "lab", principal(developer))
        studio.put("principal", "author", "lab", principal(author))


def test_version_two_workspaces_upgrade_and_gain_a_rule_owner(tmp_path):
    path = tmp_path / "old.sqlite"
    seed_v2(path)
    with closing(Studio(path)) as studio:
        seed_demo(studio, "lab")
        assert rights(studio, "developer") == {*V2_DEVELOPER, "author_rule"}
        assert rights(studio, "author") == {*V2_AUTHOR, "author_rule"}
        assert rights(studio, "rule-owner") == {"read", "author_rule"}
        for table in ("studio", "demo"):
            assert studio.get("role_table", table, "lab") == {"version": 3}


@pytest.mark.parametrize("developer", [["read", "submit"], ["read", "review"]])
def test_version_two_custom_rights_are_preserved(tmp_path, developer):
    path = tmp_path / "custom.sqlite"
    author = [p for p in V2_AUTHOR if p != "author_uncertified"]
    seed_v2(path, developer, author)
    with closing(Studio(path)) as studio:
        seed_demo(studio, "lab")
        assert rights(studio, "developer") == set(developer)
        assert rights(studio, "author") == set(author)
        assert studio.get("role_table", "demo", "lab") == {"version": 3}


def test_revocation_after_upgrade_survives_reopening(tmp_path):
    path = tmp_path / "reopened.sqlite"
    seed_v2(path)
    with closing(Studio(path)) as studio:
        seed_demo(studio, "lab")
        assert "author_rule" in rights(studio, "developer")
        studio.revoke("lab", "developer", "author_rule", actor="grant_admin")
    with closing(Studio(path)) as studio:
        seed_demo(studio, "lab")
        assert rights(studio, "developer") == set(V2_DEVELOPER)


def test_new_workspace_starts_with_rule_roles(tmp_path):
    with closing(Studio(tmp_path / "new.sqlite")) as studio:
        seed_demo(studio, "lab")
        assert studio.get("role_table", "demo", "lab") == {"version": 3}
        assert rights(studio, "rule-owner") == {"read", "author_rule"}
        assert "author_rule" not in rights(studio, "analyst")


def test_hosted_role_owner_and_separation(hosted_studio):  # noqa: F811
    _, _, sign_in = hosted_studio
    owner = sign_in(DEVELOPER, "RuleOwner").get("/api/session").json()
    assert owner["roles"] == ["Rule owner"]
    assert set(owner["permissions"]) == {"read", "author_rule"}
    analyst = sign_in(ANALYST, "Analyst").get("/api/session").json()
    assert "author_rule" not in analyst["permissions"]
    mixed = sign_in(DEVELOPER, "RuleOwner", "ReleaseOwner").get("/api/session").json()
    assert mixed["permissions"] == []


def test_a_rule_owner_holds_no_finance_grant_and_displaces_no_one_in_the_desk_roles(tmp_path):
    with closing(Studio(tmp_path / "desk.sqlite")) as studio:
        seed_demo(studio, "lab")
        assert studio.get("finance_grant", "rule-owner", "lab", False) is None
        for role in set(PERMISSIONS) - {"rule-owner"}:
            assert studio.get("finance_grant", role, "lab", False) is not None
        listed = {role.subject for role in finance.policy(studio, "lab", "reviewer").roles}
        assert "supervisor" in listed and "rule-owner" not in listed
