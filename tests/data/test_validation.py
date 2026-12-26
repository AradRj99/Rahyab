from datetime import date

import pytest

from konkur.data.csv_import import MajorRow, MetricRow
from konkur.data.validation import check_rows

TODAY = date(2026, 10, 18)


def major(**overrides):
    row = {
        "id": "ce", "name_fa": "x", "holland_code": "IRC", "holland_source": "O*NET",
        "cutoff_rank": 1000, "cutoff_source": "sanjesh", "cutoff_date": "2025-08-01",
        "status": "draft", "verified_by": "", "verified_date": "",
    }
    row.update(overrides)
    return MajorRow(**row)


def metric(**overrides):
    row = {
        "major_id": "ce", "market": "iran", "metric": "income", "value": 5.0,
        "source_type": "official", "source": "Statistical Centre", "source_url": "http://example.com",
        "date": "2026-01-01", "confidence": "medium", "status": "draft",
        "verified_by": "", "verified_date": "",
    }
    row.update(overrides)
    return MetricRow(**row)


def verified(**overrides):
    return {"status": "verified", "verified_by": "arad", "verified_date": "2026-10-01", **overrides}


def test_valid_rows_have_no_errors_or_warnings():
    report = check_rows([major()], [metric()], TODAY)
    assert report.errors == []
    assert report.warnings == []


@pytest.mark.parametrize("source_type", ["official", "report"])
def test_url_required_for_official_and_report(source_type):
    report = check_rows([major()], [metric(source_type=source_type, source_url="")], TODAY)
    assert report.errors


def test_estimate_does_not_need_url():
    report = check_rows([major()], [metric(source_type="estimate", source_url="", confidence="low")], TODAY)
    assert report.errors == []


@pytest.mark.parametrize(
    "source_type,confidence,allowed",
    [
        ("estimate", "low", True),
        ("estimate", "medium", False),
        ("report", "medium", True),
        ("report", "high", False),
        ("official", "medium", True),
        ("official", "low", True),
    ],
)
def test_confidence_ceiling_by_source_type(source_type, confidence, allowed):
    url = "" if source_type == "estimate" else "http://example.com"
    report = check_rows([major()], [metric(source_type=source_type, confidence=confidence, source_url=url)], TODAY)
    assert (report.errors == []) is allowed


def test_high_requires_verified():
    draft = check_rows([major()], [metric(confidence="high", status="draft")], TODAY)
    assert draft.errors
    ok = check_rows([major()], [metric(confidence="high", **verified())], TODAY)
    assert ok.errors == []


def test_high_requires_official_even_when_verified():
    report = check_rows([major()], [metric(confidence="high", source_type="report", **verified())], TODAY)
    assert report.errors


@pytest.mark.parametrize("verifier", ["", "  "])
def test_verified_metric_requires_verifier(verifier):
    report = check_rows([major()], [metric(**verified(verified_by=verifier))], TODAY)
    assert report.errors


def test_verified_metric_requires_verified_date():
    report = check_rows([major()], [metric(**verified(verified_date=""))], TODAY)
    assert report.errors


def test_verified_major_requires_verifier_and_holland_source():
    assert check_rows([major(**verified(verified_by=""))], [], TODAY).errors
    assert check_rows([major(**verified(holland_source=""))], [], TODAY).errors
    assert check_rows([major(**verified())], [], TODAY).errors == []


@pytest.mark.parametrize(
    "metric_name,value,ok",
    [
        ("unemployment", 120, False),
        ("unemployment", -1, False),
        ("unemployment", 8, True),
        ("duration", 1, False),
        ("duration", 11, False),
        ("duration", 4, True),
        ("income", 0, False),
        ("income", -3, False),
        ("income", 5, True),
        ("migration", 101, False),
        ("difficulty", 50, True),
    ],
)
def test_value_ranges(metric_name, value, ok):
    report = check_rows([major()], [metric(metric=metric_name, value=value)], TODAY)
    assert (report.errors == []) is ok


def test_future_dates_rejected():
    assert check_rows([major()], [metric(date="2026-10-19")], TODAY).errors
    assert check_rows([major()], [metric(**verified(verified_date="2026-10-19"))], TODAY).errors
    assert check_rows([major(cutoff_date="2027-01-01")], [], TODAY).errors


def test_invalid_date_text_is_an_error_not_a_crash():
    report = check_rows([major()], [metric(date="not-a-date")], TODAY)
    assert report.errors


def make_metrics(values):
    return [metric(major_id=f"m{i}", value=float(v)) for i, v in enumerate(values)]


def test_outlier_is_warning_not_error():
    values = [50, 51, 52, 53, 54, 55, 56, 57, 58, 500]
    majors = [major(id=f"m{i}") for i in range(len(values))]
    report = check_rows(majors, make_metrics(values), TODAY)
    assert report.errors == []
    assert len(report.warnings) == 1
    assert "m9" in report.warnings[0]


def test_no_outlier_check_with_few_values():
    values = [50, 51, 52, 53, 54, 55, 500]  # only 7 values: too few to judge
    majors = [major(id=f"m{i}") for i in range(len(values))]
    report = check_rows(majors, make_metrics(values), TODAY)
    assert report.warnings == []


def test_no_outlier_check_when_all_values_equal():
    majors = [major(id=f"m{i}") for i in range(10)]
    report = check_rows(majors, make_metrics([7] * 10), TODAY)
    assert report.warnings == []


def test_outliers_are_checked_per_market_and_metric():
    values = [50, 51, 52, 53, 54, 55, 56, 57, 58, 500]
    majors = [major(id=f"m{i}") for i in range(len(values))]
    # same numbers split across two markets: each group has only 5 values -> no check
    metrics = [
        metric(major_id=f"m{i}", market="iran" if i % 2 == 0 else "abroad", value=float(v))
        for i, v in enumerate(values)
    ]
    assert check_rows(majors, metrics, TODAY).warnings == []
