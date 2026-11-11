"""Synthetic semantics controls F03–05/F16/F17; no Finance acceptance claim."""

from datetime import date, timedelta

import pytest
from support import acr_body, assert_withheld, submit, view

from eva_force.fixture import demo_fixture, demo_profile, demo_source


@pytest.mark.parametrize(
    "change",
    [
        {"complete": False},
        {"truncated": True},
        {"row_count": 0},
        {"currency": "EUR"},
        {"grain": "agreement-period"},
        {"source_version": "unqualified-v2"},
        {"subject": "B"},
        {"scope": "OTHER"},
        {"period": date(2026, 9, 30)},
        {"effective_identity": "unqualified-reader"},
        {"base_amount": None},
    ],
)
def test_incomplete_or_wrong_financial_meaning_withholds_result(tmp_path, change):
    source = demo_source()
    key = next(key for key in source.records if key[1] == "DEMO-DSR")
    source.records[key] = source.records[key].model_copy(update=change)
    fixture = demo_fixture(tmp_path / "db", source=source)
    run_id = submit(fixture)
    assert fixture.run_one_pending()
    assert_withheld(fixture, run_id)
    assert len(source.reads) == 1


@pytest.mark.parametrize("absence_allowed", [False, True])
def test_complete_zero_rows_only_support_explicitly_qualified_absence(tmp_path, absence_allowed):
    source = demo_source()
    key = next(key for key in source.records if key[1] == "A")
    source.records[key] = source.records[key].model_copy(
        update={"row_count": 0, "base_amount": None}
    )
    profile = demo_profile().model_copy(update={"zero_rows_mean_absence": absence_allowed})
    fixture = demo_fixture(tmp_path / "db", source=source, profile=profile)
    run_id = submit(fixture, acr_body("A", "inquiry"))
    fixture.run_one_pending()
    if absence_allowed:
        report = view(fixture, run_id)
        assert report["businessOutcome"] == "validated_result"
        assert report["result"]["amount"] is None
        assert report["result"]["finding"] == "no_matching_records"
    else:
        assert_withheld(fixture, run_id)
    assert len(source.reads) == 1


@pytest.mark.parametrize("when", ["stale", "future"])
def test_source_watermark_bounds_are_enforced(tmp_path, when):
    source = demo_source()
    key = next(key for key in source.records if key[1] == "DEMO-DSR")
    row = source.records[key]
    source.records[key] = row.model_copy(
        update={"source_as_of": row.source_as_of + timedelta(days=-3 if when == "stale" else 3)}
    )
    fixture = demo_fixture(tmp_path / "db", source=source)
    run_id = submit(fixture)
    fixture.run_one_pending()
    assert_withheld(fixture, run_id)
    assert len(source.reads) == 1
