"""Until the engine sends every model operation to the model adapter, only the built-in one runs."""

from contextlib import closing

import pytest

from studio_lab.contracts import Denied
from studio_lab.demo_identities import seed_demo
from studio_lab.model_adapter import MODEL_OPERATION
from studio_lab.runtime import Studio
from studio_tests import sample_type


def test_a_second_model_operation_cannot_be_approved_so_it_never_runs_as_a_fixture(tmp_path):
    with closing(Studio(tmp_path / "models.sqlite")) as studio:
        seed_demo(studio, "lab")
        operation = sample_type.MODEL
        assert operation.connection == "scripted-model" and operation.id != MODEL_OPERATION
        studio.register("lab", operation, actor="developer")
        audited = len(studio.items("security_audit", "lab", -1))
        with pytest.raises(Denied) as refused:
            studio.approve("lab", operation.id, actor="release-owner")
        assert refused.value.code == "reserved_operation"
        assert studio.get("operation", operation.id, "lab")["status"] == "draft"
        assert "approved_by" not in studio.get("operation_governance", operation.id, "lab")
        assert len(studio.items("security_audit", "lab", -1)) == audited
        # The built-in model operation is approved as before.
        assert studio.get("operation", MODEL_OPERATION, "lab")["status"] == "approved"
