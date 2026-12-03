"""Revocation is an authority change even if the same grant is later restored."""

import json
import logging
import warnings

import pytest
from support import assert_withheld, claimed, read_request, submit, view

from eva_force.contracts.operations import CapabilityDenied, EvidenceInvalid, ReadRequest
from eva_force.fixture import ANALYST, demo_fixture, demo_source

CANARY = "PRIVATE_B_984.25_SECRETS"


@pytest.mark.parametrize("authority", ["application", "release"])
@pytest.mark.parametrize("phase", ["after_read", "after_calculate"])
def test_authority_revocation_restore_never_revives_old_worker(tmp_path, authority, phase):
    fixture = demo_fixture(tmp_path / "db")
    run_id, capability = claimed(fixture)
    receipt = capability.read(read_request())
    if phase == "after_calculate":
        capability.calculate(receipt)
    if authority == "application":
        fixture.runtime.revoke_app(ANALYST.app)
        fixture.runtime.enroll(ANALYST.app)
    else:
        release = fixture.runtime.profile.release_id
        fixture.runtime.quarantine_release(release)
        fixture.runtime.restore_release(release)
    with pytest.raises(CapabilityDenied):
        if phase == "after_read":
            capability.calculate(receipt)
        else:
            capability.publish()
    assert_withheld(fixture, run_id)
    assert len(fixture.source.reads) == 1
    control = submit(fixture, key="fresh-authorized-control")
    assert fixture.run_one_pending()
    assert view(fixture, control)["result"]["amount"] == "97.50"
    assert fixture.store.count("results") == 1
    assert len(fixture.source.reads) == 2


@pytest.mark.parametrize(
    "field,value",
    [
        ("operation", CANARY),
        ("logical_key", [CANARY]),
        ("subject", {"value": CANARY}),
    ],
)
def test_malformed_request_canary_never_enters_warnings_logs_or_safe_output(
    tmp_path, field, value, caplog, capsys
):
    caplog.set_level(logging.DEBUG)
    fixture = demo_fixture(tmp_path / "db")
    run_id, capability = claimed(fixture)
    values = {
        "operation": "dsr.read.v1",
        "logical_key": "bound-read",
        "subject": None,
        field: value,
    }
    malformed = ReadRequest.model_construct(**values)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        with pytest.raises(CapabilityDenied) as denied:
            capability.read(malformed)
        report = assert_withheld(fixture, run_id)
    captured = capsys.readouterr()
    raw_logs = json.dumps([record.__dict__ for record in caplog.records], default=repr)
    observed = (
        str(denied.value)
        + repr(denied.value)
        + json.dumps(report)
        + caplog.text
        + raw_logs
        + captured.out
        + captured.err
        + "".join(str(item.message) for item in caught)
    )
    assert CANARY not in observed
    assert denied.value.code == "invalid_request"
    assert fixture.source.reads == []


class ConnectorFault:
    def __init__(self, error):
        self.inner = demo_source()
        self.reads = self.inner.reads
        self.error = error

    def read(self, parameters, operation, profile):
        self.inner.read(parameters, operation, profile)
        raise self.error


@pytest.mark.parametrize("error_type", [EvidenceInvalid, CapabilityDenied, ValueError])
def test_connector_exception_canary_never_becomes_public_code_or_diagnostic(
    tmp_path, error_type, caplog, capsys
):
    caplog.set_level(logging.DEBUG)
    source = ConnectorFault(error_type(CANARY))
    fixture = demo_fixture(tmp_path / "db", source=source)
    run_id, capability = claimed(fixture)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        with pytest.raises(CapabilityDenied) as denied:
            capability.read(read_request())
        report = assert_withheld(fixture, run_id)
    captured = capsys.readouterr()
    raw_logs = json.dumps([record.__dict__ for record in caplog.records], default=repr)
    observed = (
        str(denied.value)
        + repr(denied.value)
        + json.dumps(report)
        + caplog.text
        + raw_logs
        + captured.out
        + captured.err
        + "".join(str(item.message) for item in caught)
    )
    assert CANARY not in observed
    assert denied.value.code in {"insufficient_evidence", "source_unavailable", "outcome_unknown"}
    assert len(source.reads) == 1
