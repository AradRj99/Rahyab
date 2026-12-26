import csv
from datetime import date

import pytest

from konkur.data.csv_import import parse_majors_csv, parse_metrics_csv
from konkur.data.jobvision import (
    REFERENCE_DATE,
    SOURCE_URL,
    JobvisionError,
    build_income_rows,
    category_entry_salary,
    load_category_mapping,
    load_salaries,
    main,
    update_metrics_file,
)
from konkur.data.validation import check_rows

SALARY_COLUMNS = ["page", "category", "city", "level", "req_p10", "req_p25", "req_p50", "req_p75", "req_p90",
                  "rec_p10", "rec_p25", "rec_p50", "rec_p75", "rec_p90", "growth_pct", "variable_pct", "confidence"]
METRIC_COLUMNS = ["major_id", "market", "metric", "value", "source_type", "source", "source_url", "date",
                  "confidence", "status", "verified_by", "verified_date"]


def salary_line(page, category, city, level, rec_p50, confidence="high"):
    values = [page, category, city, level, 20, 25, rec_p50 + 5, 60, 80, 15, 20, rec_p50, rec_p50 + 8, rec_p50 + 20, 30, 5, confidence]
    return ",".join(f'"{v}"' for v in values)


def write_salaries(path, *lines):
    path.write_text(",".join(SALARY_COLUMNS) + "\n" + "\n".join(lines) + "\n", encoding="utf-8-sig", newline="")
    return path


def write_mapping(path, *pairs):
    lines = ["major_id,category,status,verified_by,verified_date"] + [f'{m},"{c}",draft,,' for m, c in pairs]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8-sig", newline="")
    return path


@pytest.fixture
def salaries(tmp_path):
    return write_salaries(
        tmp_path / "s.csv",
        salary_line(1, "مهندسی برق", "تهران", "کارشناس", 34),
        salary_line(2, "مهندسی برق", "شهرهای بزرگ", "کارشناس", 30),
        salary_line(3, "مهندسی برق", "شهرهای کوچک", "کارشناس", 26),
        salary_line(4, "مهندسی برق", "تهران", "کارشناس ارشد", 50),   # not entry level
        salary_line(5, "مهندسی برق", "تهران", "مدیر", 90),           # not entry level
        salary_line(6, "Java", "سراسر کشور", "Junior", 40, "medium"),
        salary_line(7, "Java", "سراسر کشور", "Senior", 100),
        salary_line(8, "آموزش / تدریس", "سراسر کشور", "فاقد ارشدیت", 20, "low"),
        salary_line(9, "فقط مدیر", "تهران", "مدیر", 80),
    )


def test_salaries_are_parsed_with_numbers(salaries):
    rows = load_salaries(salaries)
    assert len(rows) == 9
    assert rows[0].received[2] == 34 and rows[0].requested[2] == 39 and rows[0].page == 1
    assert rows[0].confidence == "high"


def test_entry_salary_is_the_mean_of_the_entry_level_city_groups_only(salaries):
    result = category_entry_salary("مهندسی برق", load_salaries(salaries))
    assert result.value == pytest.approx((34 + 30 + 26) / 3)
    assert result.pages == [1, 2, 3]


def test_junior_and_no_seniority_levels_count_as_entry_level(salaries):
    rows = load_salaries(salaries)
    assert category_entry_salary("Java", rows).value == 40
    assert category_entry_salary("آموزش / تدریس", rows).value == 20


def test_a_category_without_an_entry_level_slide_is_an_error(salaries):
    with pytest.raises(JobvisionError, match="فقط مدیر"):
        category_entry_salary("فقط مدیر", load_salaries(salaries))


def test_unknown_category_in_the_mapping_is_an_error(tmp_path, salaries):
    mapping = write_mapping(tmp_path / "m.csv", ("ee", "مهندسی برق"), ("x", "دسته ناموجود"))
    with pytest.raises(JobvisionError, match="دسته ناموجود"):
        build_income_rows(mapping, salaries)


def test_a_major_with_several_categories_gets_their_mean(tmp_path, salaries):
    mapping = write_mapping(tmp_path / "m.csv", ("cs", "Java"), ("cs", "آموزش / تدریس"))
    rows = build_income_rows(mapping, salaries)
    assert len(rows) == 1 and float(rows[0]["value"]) == pytest.approx((40 + 20) / 2)


def test_a_shared_category_serves_several_majors(tmp_path, salaries):
    mapping = write_mapping(tmp_path / "m.csv", ("ee", "مهندسی برق"), ("x", "مهندسی برق"))
    rows = build_income_rows(mapping, salaries)
    assert {r["major_id"] for r in rows} == {"ee", "x"}
    assert rows[0]["value"] == rows[1]["value"]


@pytest.mark.parametrize(
    "categories,expected",
    [(["مهندسی برق"], "medium"),                    # all high -> capped at medium because it is a survey report
     (["Java"], "low"),                             # the software "Junior" ladder is not comparable with specialist levels
     (["مهندسی برق", "Java"], "low"),               # one Junior-ladder category makes the whole major low
     (["Java", "آموزش / تدریس"], "low")],           # also a low rating -> low
)
def test_confidence_is_capped_and_follows_the_weakest_rating(tmp_path, salaries, categories, expected):
    mapping = write_mapping(tmp_path / "m.csv", *[("m", c) for c in categories])
    assert build_income_rows(mapping, salaries)[0]["confidence"] == expected


def test_row_carries_provenance_and_stays_a_draft(tmp_path, salaries):
    row = build_income_rows(write_mapping(tmp_path / "m.csv", ("ee", "مهندسی برق")), salaries)[0]
    assert (row["market"], row["metric"], row["source_type"], row["status"]) == ("iran", "income", "report", "draft")
    assert row["date"] == REFERENCE_DATE and row["source_url"] == SOURCE_URL
    assert row["verified_by"] == "" and row["verified_date"] == ""
    assert "Jobvision" in row["source"] and "100000" in row["source"] and "p.1" in row["source"] and "مهندسی برق" in row["source"]
    assert row["value"] == "30"  # (34 + 30 + 26) / 3 rounded to two decimals


def test_values_are_rounded_to_two_decimals(tmp_path):
    s = write_salaries(tmp_path / "s.csv", salary_line(1, "A", "تهران", "کارشناس", 10), salary_line(2, "A", "سراسر کشور", "کارشناس", 11),
                       salary_line(3, "A", "شهرهای کوچک", "کارشناس", 11))
    row = build_income_rows(write_mapping(tmp_path / "m.csv", ("m", "A")), s)[0]
    assert row["value"] == "10.67"


def test_the_rows_pass_the_projects_own_validation(tmp_path, salaries):
    metrics = tmp_path / "metrics.csv"
    update_metrics_file(metrics, build_income_rows(write_mapping(tmp_path / "m.csv", ("ee", "مهندسی برق"), ("cs", "Java")), salaries))
    majors = tmp_path / "majors.csv"
    majors.write_text(
        "id,name_fa,holland_code,holland_source,cutoff_rank,cutoff_source,cutoff_date,status,verified_by,verified_date\n"
        "ee,x,IRC,t,,,,draft,,\ncs,y,IRC,t,,,,draft,,\n", encoding="utf-8-sig")
    report = check_rows(parse_majors_csv(majors), parse_metrics_csv(metrics, {"ee", "cs"}), date(2026, 11, 20))
    assert report.errors == []


def read(path):
    return list(csv.DictReader(path.open(encoding="utf-8-sig")))


def existing_row(**overrides):
    row = {"major_id": "ee", "market": "abroad", "metric": "income", "value": "135980", "source_type": "official",
           "source": "BLS", "source_url": "https://www.bls.gov/", "date": "2025-05-01", "confidence": "medium",
           "status": "draft", "verified_by": "", "verified_date": ""}
    row.update(overrides)
    return row


def write_metrics(path, *rows):
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=METRIC_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return path


def test_update_creates_the_file_when_missing(tmp_path, salaries):
    metrics = tmp_path / "metrics.csv"
    summary = update_metrics_file(metrics, build_income_rows(write_mapping(tmp_path / "m.csv", ("ee", "مهندسی برق")), salaries))
    assert summary.added == 1 and len(read(metrics)) == 1


def test_update_is_idempotent_and_leaves_other_rows_untouched(tmp_path, salaries):
    metrics = write_metrics(tmp_path / "metrics.csv", existing_row())
    new_rows = build_income_rows(write_mapping(tmp_path / "m.csv", ("ee", "مهندسی برق")), salaries)
    update_metrics_file(metrics, new_rows)
    update_metrics_file(metrics, new_rows)
    rows = read(metrics)
    assert len(rows) == 2
    assert existing_row() in rows  # the BLS row is exactly as it was


def test_a_changed_value_replaces_the_old_draft(tmp_path, salaries):
    metrics = tmp_path / "metrics.csv"
    mapping = write_mapping(tmp_path / "m.csv", ("ee", "مهندسی برق"))
    update_metrics_file(metrics, build_income_rows(mapping, salaries))
    other = write_salaries(tmp_path / "s2.csv", salary_line(1, "مهندسی برق", "تهران", "کارشناس", 60))
    summary = update_metrics_file(metrics, build_income_rows(mapping, other))
    assert summary.replaced == 1 and float(read(metrics)[0]["value"]) == 60


def test_a_verified_jobvision_row_is_never_overwritten(tmp_path, salaries):
    metrics = tmp_path / "metrics.csv"
    mapping = write_mapping(tmp_path / "m.csv", ("ee", "مهندسی برق"))
    update_metrics_file(metrics, build_income_rows(mapping, salaries))
    rows = read(metrics)
    rows[0].update(status="verified", verified_by="arad", verified_date="2026-11-20")
    write_metrics(metrics, *rows)
    other = write_salaries(tmp_path / "s2.csv", salary_line(1, "مهندسی برق", "تهران", "کارشناس", 99))
    summary = update_metrics_file(metrics, build_income_rows(mapping, other))
    assert summary.kept_verified == 1 and summary.replaced == 0
    assert read(metrics)[0]["value"] == "30" and read(metrics)[0]["status"] == "verified"


def test_a_row_from_another_source_for_the_same_cell_is_a_conflict(tmp_path, salaries):
    metrics = write_metrics(tmp_path / "metrics.csv", existing_row(market="iran", source="Some other source"))
    with pytest.raises(JobvisionError, match="ee"):
        update_metrics_file(metrics, build_income_rows(write_mapping(tmp_path / "m.csv", ("ee", "مهندسی برق")), salaries))
    assert read(metrics)[0]["source"] == "Some other source"  # nothing was changed


def test_mapping_rejects_duplicates_and_missing_columns(tmp_path):
    bad = tmp_path / "m.csv"
    bad.write_text("major_id,category,status,verified_by,verified_date\nee,A,draft,,\nee,A,draft,,\n", encoding="utf-8-sig")
    with pytest.raises(JobvisionError, match="duplicate"):
        load_category_mapping(bad)
    bad.write_text("major_id\nee\n", encoding="utf-8-sig")
    with pytest.raises(JobvisionError, match="category"):
        load_category_mapping(bad)


def test_cli_updates_the_metrics_file(tmp_path, salaries, capsys):
    mapping = write_mapping(tmp_path / "m.csv", ("ee", "مهندسی برق"))
    metrics = tmp_path / "metrics.csv"
    assert main(["--salaries", str(salaries), "--mapping", str(mapping), "--metrics", str(metrics)]) == 0
    assert "income" in capsys.readouterr().out and len(read(metrics)) == 1


def test_cli_reports_problems_without_a_traceback(tmp_path, salaries, capsys):
    mapping = write_mapping(tmp_path / "m.csv", ("ee", "دسته ناموجود"))
    code = main(["--salaries", str(salaries), "--mapping", str(mapping), "--metrics", str(tmp_path / "metrics.csv")])
    assert code == 1 and "دسته ناموجود" in capsys.readouterr().err


def test_entry_salary_reports_which_levels_were_used(salaries):
    rows = load_salaries(salaries)
    assert category_entry_salary("مهندسی برق", rows).levels == ["کارشناس"]
    assert category_entry_salary("Java", rows).levels == ["Junior"]


def test_the_source_text_explains_why_a_junior_ladder_major_is_low_confidence(tmp_path, salaries):
    java = build_income_rows(write_mapping(tmp_path / "m.csv", ("cs", "Java")), salaries)[0]
    assert "not comparable" in java["source"]
    ee = build_income_rows(write_mapping(tmp_path / "m2.csv", ("ee", "مهندسی برق")), salaries)[0]
    assert "not comparable" not in ee["source"]


def test_a_category_rated_only_acceptable_by_jobvision_is_low_confidence(tmp_path):
    s = write_salaries(tmp_path / "s.csv", salary_line(1, "A", "تهران", "کارشناس", 30, "acceptable"))
    assert build_income_rows(write_mapping(tmp_path / "m.csv", ("m", "A")), s)[0]["confidence"] == "low"


# ---------- verification sheet (--explain) ----------

from konkur.data.jobvision import explain_major  # noqa: E402


def test_explain_lists_every_slide_used_with_its_page_and_median(tmp_path, salaries):
    mapping = write_mapping(tmp_path / "m.csv", ("ee", "مهندسی برق"))
    text = explain_major("ee", mapping, salaries)
    for page, median in ((1, "34"), (2, "30"), (3, "26")):
        assert any(line.split()[0] == str(page) and median in line for line in text.splitlines() if line.strip() and line.split()[0].isdigit())
    assert "مهندسی برق" in text
    assert "30" in text  # the mean of 34, 30 and 26
    assert "4" not in [line.split()[0] for line in text.splitlines() if line.strip()]  # slides of other levels are not used


def test_explain_matches_what_build_income_rows_computes(tmp_path, salaries):
    mapping = write_mapping(tmp_path / "m.csv", ("cs", "Java"), ("cs", "آموزش / تدریس"))
    value = build_income_rows(mapping, salaries)[0]["value"]
    assert f"= {value}" in explain_major("cs", mapping, salaries)


def test_explain_for_an_unknown_major_is_an_error(tmp_path, salaries):
    mapping = write_mapping(tmp_path / "m.csv", ("ee", "مهندسی برق"))
    with pytest.raises(JobvisionError, match="zzz"):
        explain_major("zzz", mapping, salaries)


def test_explain_compares_with_the_value_in_the_metrics_file(tmp_path, salaries):
    mapping = write_mapping(tmp_path / "m.csv", ("ee", "مهندسی برق"))
    metrics = tmp_path / "metrics.csv"
    update_metrics_file(metrics, build_income_rows(mapping, salaries))
    assert "MATCHES" in explain_major("ee", mapping, salaries, metrics)
    rows = read(metrics)
    rows[0]["value"] = "99"
    write_metrics(metrics, *rows)
    assert "DIFFERENT" in explain_major("ee", mapping, salaries, metrics)


def test_explain_says_when_the_metrics_file_has_no_row_for_the_major(tmp_path, salaries):
    mapping = write_mapping(tmp_path / "m.csv", ("ee", "مهندسی برق"))
    metrics = write_metrics(tmp_path / "metrics.csv", existing_row(major_id="other"))
    assert "no Jobvision income row" in explain_major("ee", mapping, salaries, metrics)


def test_cli_explain_prints_the_sheet_and_never_writes_a_metrics_file(tmp_path, salaries, capsys):
    mapping = write_mapping(tmp_path / "m.csv", ("ee", "مهندسی برق"))
    code = main(["--salaries", str(salaries), "--mapping", str(mapping), "--explain", "ee"])
    assert code == 0
    assert "Verification sheet" in capsys.readouterr().out
    assert not (tmp_path / "metrics.csv").exists()


def test_cli_needs_either_metrics_or_explain(tmp_path, salaries):
    mapping = write_mapping(tmp_path / "m.csv", ("ee", "مهندسی برق"))
    with pytest.raises(SystemExit):
        main(["--salaries", str(salaries), "--mapping", str(mapping)])
