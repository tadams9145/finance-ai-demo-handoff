"""Reconciliation inputs cannot change the committed synthetic DSR actual."""

import pytest

from qualification import dsr_rehearsal


@pytest.mark.parametrize(
    ("expected", "tolerance", "code", "difference", "decision"),
    [
        ("97.50", "0.00", 0, "+0.00", "MATCH"),
        ("100.00", "0.00", 1, "-2.50", "HOLD"),
        ("97.49", "0.01", 0, "+0.01", "MATCH"),
        ("97.51", "0.01", 0, "-0.01", "MATCH"),
        ("97.48", "0.01", 1, "+0.02", "HOLD"),
        ("97.52", "0.01", 1, "-0.02", "HOLD"),
        ("-9999999999999999.99", "0.00", 1, "+10000000000000097.49", "HOLD"),
    ],
)
def test_reconciliation_observes_actual_and_controls(
    expected, tolerance, code, difference, decision, capsys, forbid_network
):
    assert dsr_rehearsal.main(["--expected", expected, "--tolerance", tolerance]) == code
    report = capsys.readouterr().out
    for evidence in (
        "Local synthetic evidence only",
        f"| 97.50 | {expected} | {tolerance} | {difference} |",
        f"**{decision}**",
        "Supplied expectation (USD)",
        "`DEMO-DSR`",
        "2026-10-01 (UTC)",
        "`DEMO-BUSINESS`",
        "`DEMO-SUM-v1`",
        "source `v1`",
        "adjustment `1`",
        "2026-10-02T10:00:00+00:00",
        "2026-10-02T12:00:00+00:00",
        "| Run ID |",
        "| Receipt ID |",
        "`dsr.read.v1`",
        "`fixture-reader`",
        "| Fixture execution ID |",
        "| Release profile digest |",
        "| Poll saved view | 1 | 0 | Same saved result",
        "| Reopen saved view | 1 | 0 | Same saved result",
        "| Read recorded steps | 1 | 0 | Same saved result",
        "HTTP 403. The API returned only the access denial.",
        "zero dispatches",
        "`accepted` → `claimed` → `read_dispatched` → `evidence_retained` → `calculated` → `published`",
        "All observed technical controls passed",
    ):
        assert evidence in report
    assert forbid_network == []


@pytest.mark.parametrize(
    ("expected", "tolerance"),
    [
        ("NaN", "0.00"),
        ("Infinity", "0.00"),
        ("97.5", "0.00"),
        ("97.500", "0.00"),
        ("9.75e1", "0.00"),
        ("+97.50", "0.00"),
        (" 97.50", "0.00"),
        ("097.50", "0.00"),
        ("10000000000000000.00", "0.00"),
        ("97.50", "-0.01"),
        ("97.50", "NaN"),
        ("97.50", "0.001"),
    ],
)
def test_invalid_money_does_not_run_fixture(expected, tolerance, monkeypatch, capsys):
    def unexpected_fixture(*args, **kwargs):
        pytest.fail("invalid inputs must not create or run a fixture")

    monkeypatch.setattr(dsr_rehearsal, "demo_fixture", unexpected_fixture)
    assert dsr_rehearsal.main(["--expected", expected, "--tolerance", tolerance]) == 2
    assert "INVALID / CONFIGURATION ERROR" in capsys.readouterr().out


@pytest.mark.parametrize("argv", [[], ["--expected", "97.50"], ["--unexpected", "x"]])
def test_invalid_cli_has_distinct_exit_code(argv, capsys):
    assert dsr_rehearsal.main(argv) == 2
    assert "No Finance decision" in capsys.readouterr().out


def test_failed_revocation_is_technical_failure_not_finance_match(monkeypatch, capsys):
    monkeypatch.setattr(dsr_rehearsal.Fixture, "revoke_viewer", lambda self: None)
    assert dsr_rehearsal.main(["--expected", "97.50", "--tolerance", "0.00"]) == 3
    report = capsys.readouterr().out
    assert "TECHNICAL CONTROL FAILURE" in report
    assert "Runtime details are omitted" in report
    assert "**MATCH**" not in report
    assert "**HOLD**" not in report


def test_missing_fixture_configuration_has_distinct_exit_code(monkeypatch, capsys):
    def missing_fixture(*args, **kwargs):
        raise FileNotFoundError("synthetic configuration unavailable")

    monkeypatch.setattr(dsr_rehearsal, "demo_profile", missing_fixture)
    assert dsr_rehearsal.main(["--expected", "97.50", "--tolerance", "0.00"]) == 2
    assert "INVALID / CONFIGURATION ERROR" in capsys.readouterr().out


@pytest.mark.parametrize("error", [OSError, ValueError, dsr_rehearsal.ValidationError])
def test_unexpected_runtime_failure_is_technical_and_sanitized(error, monkeypatch, capsys):
    secret = "untrusted-runtime-secret"

    def broken_saved(*args, **kwargs):
        if error is dsr_rehearsal.ValidationError:
            raise error.from_exception_data(secret, [])
        raise error(secret)

    monkeypatch.setattr(dsr_rehearsal, "saved", broken_saved)
    assert dsr_rehearsal.main(["--expected", "97.50", "--tolerance", "0.00"]) == 3
    report = capsys.readouterr().out
    assert "TECHNICAL CONTROL FAILURE" in report
    assert secret not in report
    assert "**MATCH**" not in report


def test_untrusted_cli_is_not_copied_into_report(capsys):
    secret = "untrusted-argv-secret\n# Forged report"
    assert dsr_rehearsal.main(["--expected", secret, "--tolerance", "0.00"]) == 2
    assert secret not in capsys.readouterr().out
    assert dsr_rehearsal.main(["--" + secret]) == 2
    assert secret not in capsys.readouterr().out


def test_missing_recorded_steps_fails_technical_controls(monkeypatch, capsys):
    original_saved = dsr_rehearsal.saved

    def no_steps(*args, **kwargs):
        return original_saved(*args, **kwargs).model_copy(update={"events": []})

    monkeypatch.setattr(dsr_rehearsal, "saved", no_steps)
    assert dsr_rehearsal.main(["--expected", "97.50", "--tolerance", "0.00"]) == 3
    assert "TECHNICAL CONTROL FAILURE" in capsys.readouterr().out


@pytest.mark.parametrize(
    "body", [{"detail": "denied", "result": {"amount": "97.50"}}, {"detail": {"amount": "97.50"}}]
)
def test_denied_response_must_not_expose_result(body, monkeypatch, capsys):
    import httpx

    original_get = dsr_rehearsal.TestClient.get

    def leaking_denial(self, *args, **kwargs):
        response = original_get(self, *args, **kwargs)
        if response.status_code == 403:
            return httpx.Response(403, json=body)
        return response

    monkeypatch.setattr(dsr_rehearsal.TestClient, "get", leaking_denial)
    assert dsr_rehearsal.main(["--expected", "97.50", "--tolerance", "0.00"]) == 3
    assert "TECHNICAL CONTROL FAILURE" in capsys.readouterr().out
