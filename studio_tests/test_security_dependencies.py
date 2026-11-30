"""EVA-SR-036: never resolve an internal package through a public registry."""

from scripts.security.check_local_dependencies import check


def test_internal_dependencies_are_local():
    check()
