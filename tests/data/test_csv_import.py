import pytest

from konkur.data.csv_import import (
    DataValidationError,
    parse_majors_csv,
    parse_metrics_csv,
)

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
        "id": "ce", "name_fa": "مهندسی کامپیوتر", "holland_code": "IRC",
        "holland_source": "O*NET", "cutoff_rank": "1000", "cutoff_source": "sanjesh",
        "cutoff_date": "2025-08-01", "status": "draft", "verified_by": "", "verified_date": "",
    }
    row.update(overrides)
    return ",".join(row[column] for column in MAJOR_COLUMNS)


def metric_line(**overrides):
    row = {
        "major_id": "ce", "market": "iran", "metric": "income", "value": "5.5",
        "source_type": "official", "source": "Statistical Centre",
        "source_url": "http://example.com", "date": "2026-01-01", "confidence": "medium",
        "status": "draft", "verified_by": "", "verified_date": "",
    }
    row.update(overrides)
    return ",".join(row[column] for column in METRIC_COLUMNS)


def write_csv(path, columns, *lines):
    text = ",".join(columns) + "\n" + "\n".join(lines) + "\n"
    path.write_text(text, encoding="utf-8-sig", newline="")
    return path


def majors_file(tmp_path, *lines):
    return write_csv(tmp_path / "majors.csv", MAJOR_COLUMNS, *lines)


def metrics_file(tmp_path, *lines):
    return write_csv(tmp_path / "metrics.csv", METRIC_COLUMNS, *lines)


def test_parse_valid_majors_and_metrics(tmp_path):
    majors = parse_majors_csv(majors_file(tmp_path, major_line(), major_line(id="cs", cutoff_rank="")))
    assert [m.id for m in majors] == ["ce", "cs"]
    assert majors[0].cutoff_rank == 1000
    assert majors[0].holland_code == "IRC"

    metrics = parse_metrics_csv(
        metrics_file(tmp_path, metric_line(), metric_line(market="abroad"), metric_line(metric="demand", value="70")),
        {"ce", "cs"},
    )
    assert len(metrics) == 3
    assert metrics[0].value == 5.5
    assert isinstance(metrics[0].value, float)
    assert metrics[2].metric == "demand"


def test_bom_and_persian_text_are_read(tmp_path):
    rows = parse_majors_csv(majors_file(tmp_path, major_line()))
    assert rows[0].id == "ce"
    assert rows[0].name_fa == "مهندسی کامپیوتر"


def test_blank_cutoff_is_allowed(tmp_path):
    rows = parse_majors_csv(majors_file(tmp_path, major_line(cutoff_rank="", cutoff_source="", cutoff_date="")))
    assert rows[0].cutoff_rank is None


@pytest.mark.parametrize("code", ["XYZ", "IR", "IIR", "irc", ""])
def test_bad_holland_code_rejected(tmp_path, code):
    with pytest.raises(DataValidationError):
        parse_majors_csv(majors_file(tmp_path, major_line(holland_code=code)))


@pytest.mark.parametrize("rank", ["0", "-5", "12.5", "abc"])
def test_bad_cutoff_rank_rejected(tmp_path, rank):
    with pytest.raises(DataValidationError):
        parse_majors_csv(majors_file(tmp_path, major_line(cutoff_rank=rank)))


def test_duplicate_major_id_rejected(tmp_path):
    with pytest.raises(DataValidationError) as info:
        parse_majors_csv(majors_file(tmp_path, major_line(), major_line()))
    assert "duplicate id" in info.value.errors[0]


def test_cutoff_without_source_rejected(tmp_path):
    with pytest.raises(DataValidationError):
        parse_majors_csv(majors_file(tmp_path, major_line(cutoff_source="")))
    with pytest.raises(DataValidationError):
        parse_majors_csv(majors_file(tmp_path, major_line(cutoff_date="")))


def test_bad_major_status_rejected(tmp_path):
    with pytest.raises(DataValidationError):
        parse_majors_csv(majors_file(tmp_path, major_line(status="maybe")))


def test_metric_without_source_rejected(tmp_path):
    with pytest.raises(DataValidationError) as info:
        parse_metrics_csv(metrics_file(tmp_path, metric_line(source="")), {"ce"})
    assert "source" in info.value.errors[0]


@pytest.mark.parametrize("bad_date", ["2026-13-40", "26/1/1", "20260101", ""])
def test_invalid_date_rejected(tmp_path, bad_date):
    with pytest.raises(DataValidationError):
        parse_metrics_csv(metrics_file(tmp_path, metric_line(date=bad_date)), {"ce"})


@pytest.mark.parametrize(
    "overrides",
    [
        {"market": "mars"},
        {"metric": "magic"},
        {"source_type": "rumor"},
        {"confidence": "great"},
        {"status": "maybe"},
        {"value": "abc"},
        {"value": "nan"},
        {"value": ""},
    ],
)
def test_unknown_enum_or_bad_value_rejected(tmp_path, overrides):
    with pytest.raises(DataValidationError):
        parse_metrics_csv(metrics_file(tmp_path, metric_line(**overrides)), {"ce"})


def test_metric_for_unknown_major_rejected(tmp_path):
    with pytest.raises(DataValidationError) as info:
        parse_metrics_csv(metrics_file(tmp_path, metric_line(major_id="zzz")), {"ce"})
    assert "unknown major_id" in info.value.errors[0]


def test_duplicate_metric_row_rejected(tmp_path):
    with pytest.raises(DataValidationError) as info:
        parse_metrics_csv(metrics_file(tmp_path, metric_line(), metric_line()), {"ce"})
    assert "duplicate" in info.value.errors[0]


def test_missing_column_rejected(tmp_path):
    path = tmp_path / "majors.csv"
    path.write_text("id,name_fa\nce,x\n", encoding="utf-8-sig", newline="")
    with pytest.raises(DataValidationError) as info:
        parse_majors_csv(path)
    assert "missing columns" in info.value.errors[0]


def test_all_errors_reported_together_with_row_numbers(tmp_path):
    path = majors_file(
        tmp_path,
        major_line(id="a"),                       # row 2: fine
        major_line(id="b", holland_code="XYZ"),   # row 3: bad holland code
        major_line(id="c"),                       # row 4: fine
        major_line(id="d", status="maybe"),       # row 5: bad status
    )
    with pytest.raises(DataValidationError) as info:
        parse_majors_csv(path)
    assert len(info.value.errors) == 2
    assert info.value.errors[0].startswith("row 3")
    assert info.value.errors[1].startswith("row 5")
