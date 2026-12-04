"""Dropping or swapping a workflow's certified type is refused the same way for everyone."""

import pytest

from studio_tests import sample_type
from studio_tests import test_certified_journey as journey
from studio_tests.certified_support import documents
from studio_tests.test_certified_journey import (
    _refused,
)

# The journey's workspace, with every demo role signed in over HTTP.
open_lab = journey.open_lab
lab = journey.lab


@pytest.mark.parametrize("role", ["analyst", "developer"])
def test_dropping_the_pin_is_refused_as_a_type_change_for_every_caller(lab, role):
    document = sample_type.pinned_document()
    saved = lab.save(document)
    assert saved.status_code == 200, saved.text
    unpinned = {key: value for key, value in document.items() if key != "certified_type"}
    before = documents(lab.studio)
    _refused(lab.save(unpinned, saved.json()["revision"], role=role), 409, "certified_type_changed")
    from studio_tests.test_certified_journey import _bundle

    bundle = _bundle(unpinned, None)
    for route in ("/api/logic/import/preview", "/api/logic/import"):
        _refused(lab[role].post(route, json={"document": bundle}), 409, "certified_type_changed")
    assert documents(lab.studio) == before
