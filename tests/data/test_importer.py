from datetime import date

import pytest

from konkur.data.__main__ import main
from konkur.data.csv_import import DataValidationError
from konkur.data.importer import import_data
from konkur.data.schema import connect, init_db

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


def major_line(**overrides):
    row = {
        "id": "ce", "name_fa": "مهندسی کامپیوتر", "holland_code": "IRC", "holland_source": "O*NET",
        "cutoff_rank": "1000", "cutoff_source": "sanjesh", "cutoff_date": "2025-08-01",
        "status": "draft", "verified_by": "", "verified_date": "",
    }
    row.update(overrides)
    return ",".join(row[column] for column in MAJOR_COLUMNS)


def metric_line(**overrides):
    row = {
        "major_id": "ce", "market": "iran", "metric": "income", "value": "5.5",
        "source_type": "official", "source": "Statistical Centre", "source_url": "http://example.com",
        "date": "2026-01-01", "confidence": "medium", "status": "draft",
        "verified_by": "", "verified_date": "",
    }
    row.update(overrides)
    return ",".join(row[column] for column in METRIC_COLUMNS)


def write_csv(path, columns, lines):
    text = ",".join(columns) + "\n" + "\n".join(lines) + "\n"
    path.write_text(text, encoding="utf-8-sig", newline="")
    return path


def majors_file(tmp_path, *lines):
    return write_csv(tmp_path / "majors.csv", MAJOR_COLUMNS, lines)


def metrics_file(tmp_path, *lines):
    return write_csv(tmp_path / "metrics.csv", METRIC_COLUMNS, lines)


def count(conn, table):
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


@pytest.fixture
def conn():
    c = connect(":memory:")
    init_db(c)
    return c


def mixed_files(tmp_path):
    majors = majors_file(tmp_path, major_line(id="ce", **VERIFIED), major_line(id="cs"))
    metrics = metrics_file(
        tmp_path,
        metric_line(major_id="ce", metric="income", **VERIFIED),
        metric_line(major_id="ce", metric="demand", value="70"),
        metric_line(major_id="cs", metric="income", **VERIFIED),
    )
    return majors, metrics


def test_import_inserts_verified_rows_only(conn, tmp_path):
    majors, metrics = mixed_files(tmp_path)
    summary = import_data(conn, majors, metrics, TODAY)
    assert (summary.majors, summary.metrics) == (1, 1)
    assert (summary.skipped_draft_majors, summary.skipped_draft_metrics) == (1, 2)
    assert count(conn, "majors") == 1
    assert count(conn, "metrics") == 1
    assert conn.execute("SELECT id FROM majors").fetchone()["id"] == "ce"


def test_draft_major_never_reaches_the_database(conn, tmp_path):
    majors, metrics = mixed_files(tmp_path)
    import_data(conn, majors, metrics, TODAY)
    assert conn.execute("SELECT COUNT(*) FROM majors WHERE id = 'cs'").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM metrics WHERE major_id = 'cs'").fetchone()[0] == 0


def test_include_draft_flag_imports_everything(conn, tmp_path):
    majors, metrics = mixed_files(tmp_path)
    summary = import_data(conn, majors, metrics, TODAY, include_draft=True)
    assert (summary.majors, summary.metrics) == (2, 3)
    assert (summary.skipped_draft_majors, summary.skipped_draft_metrics) == (0, 0)


def test_import_twice_does_not_duplicate(conn, tmp_path):
    majors, metrics = mixed_files(tmp_path)
    import_data(conn, majors, metrics, TODAY)
    import_data(conn, majors, metrics, TODAY)
    assert count(conn, "majors") == 1
    assert count(conn, "metrics") == 1


def test_import_replaces_changed_values(conn, tmp_path):
    majors = majors_file(tmp_path, major_line(**VERIFIED))
    import_data(conn, majors, metrics_file(tmp_path, metric_line(value="5.5", **VERIFIED)), TODAY)
    import_data(conn, majors, metrics_file(tmp_path, metric_line(value="6.5", **VERIFIED)), TODAY)
    assert conn.execute("SELECT value FROM metrics").fetchone()["value"] == 6.5


def test_failed_import_keeps_previous_data(conn, tmp_path):
    majors = majors_file(tmp_path, major_line(**VERIFIED))
    import_data(conn, majors, metrics_file(tmp_path, metric_line(**VERIFIED)), TODAY)

    bad_metrics = metrics_file(tmp_path, metric_line(source="", value="9.9", **VERIFIED))
    with pytest.raises(DataValidationError):
        import_data(conn, majors, bad_metrics, TODAY)

    assert count(conn, "majors") == 1
    assert conn.execute("SELECT value FROM metrics").fetchone()["value"] == 5.5


def test_semantic_error_blocks_import(conn, tmp_path):
    majors = majors_file(tmp_path, major_line(**VERIFIED))
    metrics = metrics_file(
        tmp_path, metric_line(confidence="high", source_type="estimate", source_url="", **VERIFIED)
    )
    with pytest.raises(DataValidationError) as info:
        import_data(conn, majors, metrics, TODAY)
    assert info.value.errors
    assert count(conn, "majors") == 0
    assert count(conn, "metrics") == 0


def test_warnings_are_returned_not_raised(conn, tmp_path):
    values = [50, 51, 52, 53, 54, 55, 56, 57, 58, 500]
    majors = majors_file(tmp_path, *[major_line(id=f"m{i}") for i in range(len(values))])
    metrics = metrics_file(
        tmp_path, *[metric_line(major_id=f"m{i}", value=str(v)) for i, v in enumerate(values)]
    )
    summary = import_data(conn, majors, metrics, TODAY)
    assert len(summary.warnings) == 1
    assert "m9" in summary.warnings[0]
    assert (summary.majors, summary.skipped_draft_majors) == (0, 10)


def test_import_creates_tables_when_missing(tmp_path):
    fresh = connect(":memory:")
    majors = majors_file(tmp_path, major_line(**VERIFIED))
    metrics = metrics_file(tmp_path, metric_line(**VERIFIED))
    summary = import_data(fresh, majors, metrics, TODAY)
    assert summary.majors == 1


def test_cli_import_success(tmp_path, capsys):
    majors, metrics = mixed_files(tmp_path)
    db = tmp_path / "out" / "konkur.db"
    code = main(
        ["import", "--majors", str(majors), "--metrics", str(metrics), "--db", str(db)],
        today=TODAY,
    )
    out = capsys.readouterr().out
    assert code == 0
    assert "Imported 1 majors and 1 metrics" in out
    assert db.exists()


def test_cli_include_draft_prints_warning(tmp_path, capsys):
    majors, metrics = mixed_files(tmp_path)
    db = tmp_path / "konkur.db"
    code = main(
        ["import", "--majors", str(majors), "--metrics", str(metrics), "--db", str(db), "--include-draft"],
        today=TODAY,
    )
    out = capsys.readouterr().out
    assert code == 0
    assert "development only" in out


def test_cli_prints_all_errors_and_exits_with_1(tmp_path, capsys):
    majors = majors_file(tmp_path, major_line(holland_code="XYZ"), major_line(id="cs", status="maybe"))
    metrics = metrics_file(tmp_path, metric_line())
    db = tmp_path / "konkur.db"
    code = main(
        ["import", "--majors", str(majors), "--metrics", str(metrics), "--db", str(db)],
        today=TODAY,
    )
    err = capsys.readouterr().err
    assert code == 1
    assert "row 2" in err
    assert "row 3" in err
