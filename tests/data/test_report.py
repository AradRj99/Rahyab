from datetime import date, timedelta

from konkur.data.__main__ import main
from konkur.data.csv_import import MajorRow, MetricRow
from konkur.data.report import build_report

TODAY = date(2026, 10, 18)
VERIFIED = {"status": "verified", "verified_by": "arad", "verified_date": "2026-10-01"}

MAJOR_COLUMNS = [
    "id", "name_fa", "holland_code", "holland_source", "cutoff_rank",
    "cutoff_source", "cutoff_date", "status", "verified_by", "verified_date",
]
METRIC_COLUMNS = [
    "major_id", "market", "metric", "value", "source_type", "source",
    "source_url", "date", "confidence", "status", "verified_by", "verified_date",
]


def days_ago(days):
    return (TODAY - timedelta(days=days)).isoformat()


def major(**overrides):
    row = {
        "id": "ce", "name_fa": "x", "holland_code": "IRC", "holland_source": "O*NET",
        "cutoff_rank": 1000, "cutoff_source": "sanjesh", "cutoff_date": "2025-08-01", **VERIFIED,
    }
    row.update(overrides)
    return MajorRow(**row)


def metric(**overrides):
    row = {
        "major_id": "ce", "market": "iran", "metric": "income", "value": 5.0,
        "source_type": "official", "source": "Stat Centre", "source_url": "http://example.com",
        "date": "2026-06-01", "confidence": "medium", **VERIFIED,
    }
    row.update(overrides)
    return MetricRow(**row)


REQUIRED = ["income", "demand"]


def test_missing_cells_are_listed_sorted():
    report = build_report([major()], [metric()], REQUIRED, TODAY)
    assert report.total_cells == 4
    assert report.verified_cells == 1
    assert report.draft_cells == 0
    assert report.missing == ["ce / abroad / demand", "ce / abroad / income", "ce / iran / demand"]


def test_complete_verified_data_has_nothing_missing():
    metrics = [metric(market=m, metric=k) for m in ("iran", "abroad") for k in REQUIRED]
    report = build_report([major()], metrics, REQUIRED, TODAY)
    assert report.missing == []
    assert report.verified_cells == report.total_cells == 4


def test_draft_rows_are_not_counted_as_verified():
    draft = metric(status="draft", verified_by="", verified_date="")
    report = build_report([major()], [draft], REQUIRED, TODAY)
    assert report.draft_cells == 1
    assert report.verified_cells == 0


def test_stale_boundary_only_for_verified_rows():
    metrics = [
        metric(metric="income", date=days_ago(731)),
        metric(metric="demand", date=days_ago(730)),
        metric(market="abroad", metric="income", date=days_ago(900), status="draft", verified_by="", verified_date=""),
    ]
    report = build_report([major()], metrics, REQUIRED, TODAY)
    assert report.stale == ["ce / iran / income"]


def test_draft_major_and_missing_cutoff_are_reported():
    report = build_report(
        [major(status="draft", verified_by="", verified_date="", cutoff_rank=None, cutoff_source="", cutoff_date="")],
        [],
        REQUIRED,
        TODAY,
    )
    assert "ce / cutoff_rank" in report.missing
    assert "ce / holland (draft)" in report.missing


def test_low_confidence_includes_effectively_low():
    metrics = [
        metric(metric="income", confidence="low"),
        metric(metric="demand", confidence="medium", date=days_ago(800)),
        metric(market="abroad", metric="income", confidence="high", source_type="official"),
    ]
    report = build_report([major()], metrics, REQUIRED, TODAY)
    assert report.low_confidence == ["ce / iran / demand", "ce / iran / income"]


def test_metrics_outside_required_list_are_ignored():
    report = build_report([major()], [metric(metric="duration")], REQUIRED, TODAY)
    assert report.verified_cells == 0
    assert report.total_cells == 4


def write_csv(path, columns, lines):
    path.write_text(",".join(columns) + "\n" + "\n".join(lines) + "\n", encoding="utf-8-sig", newline="")
    return path


def major_line(**overrides):
    row = {
        "id": "ce", "name_fa": "مهندسی کامپیوتر", "holland_code": "IRC", "holland_source": "O*NET",
        "cutoff_rank": "1000", "cutoff_source": "sanjesh", "cutoff_date": "2025-08-01", **VERIFIED,
    }
    row.update(overrides)
    return ",".join(str(row[c]) for c in MAJOR_COLUMNS)


def metric_line(**overrides):
    row = {
        "major_id": "ce", "market": "iran", "metric": "income", "value": "5.5",
        "source_type": "official", "source": "Stat Centre", "source_url": "http://example.com",
        "date": "2026-06-01", "confidence": "medium", **VERIFIED,
    }
    row.update(overrides)
    return ",".join(str(row[c]) for c in METRIC_COLUMNS)


def test_cli_report_prints_coverage_and_missing(tmp_path, capsys):
    majors = write_csv(tmp_path / "majors.csv", MAJOR_COLUMNS, [major_line()])
    metrics = write_csv(tmp_path / "metrics.csv", METRIC_COLUMNS, [metric_line()])
    code = main(["report", "--majors", str(majors), "--metrics", str(metrics)], today=TODAY)
    out = capsys.readouterr().out
    assert code == 0
    assert "Verified coverage: 1 of 14" in out
    assert "ce / iran / demand" in out


def test_cli_report_shows_validation_errors(tmp_path, capsys):
    majors = write_csv(tmp_path / "majors.csv", MAJOR_COLUMNS, [major_line()])
    metrics = write_csv(
        tmp_path / "metrics.csv",
        METRIC_COLUMNS,
        [metric_line(confidence="high", source_type="estimate", source_url="")],
    )
    code = main(["report", "--majors", str(majors), "--metrics", str(metrics)], today=TODAY)
    out = capsys.readouterr().out
    assert code == 0
    assert "Validation errors" in out


def test_cli_report_fails_on_unreadable_csv(tmp_path, capsys):
    majors = write_csv(tmp_path / "majors.csv", MAJOR_COLUMNS, [major_line(holland_code="XYZ")])
    metrics = write_csv(tmp_path / "metrics.csv", METRIC_COLUMNS, [])
    code = main(["report", "--majors", str(majors), "--metrics", str(metrics)], today=TODAY)
    assert code == 1
    assert "row 2" in capsys.readouterr().err
