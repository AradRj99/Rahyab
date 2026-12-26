import csv
import sqlite3

import pytest

from konkur.data.csv_import import DataValidationError
from konkur.data.profiles_import import import_profiles, main, parse_profiles_csv
from konkur.data.schema import connect, init_db

COLUMNS = ["major_id", "R", "I", "A", "S", "E", "C", "holland_code", "occupations", "source", "source_url",
           "date", "status", "verified_by", "verified_date"]
VERIFIED = {"status": "verified", "verified_by": "arad", "verified_date": "2026-10-01"}


def line(**overrides):
    row = {"major_id": "ce", "R": "0.5", "I": "0.8", "A": "0.2", "S": "0.1", "E": "0.2", "C": "0.7",
           "holland_code": "ICR", "occupations": "15-1252.00", "source": "O*NET 30.2 interests",
           "source_url": "https://www.onetcenter.org/dictionary/30.2/text/interests.html", "date": "2026-02-01",
           "status": "draft", "verified_by": "", "verified_date": ""}
    row.update(overrides)
    return ",".join(str(row[c]) for c in COLUMNS)


def write(path, *lines, header=None):
    path.write_text((header or ",".join(COLUMNS)) + "\n" + "\n".join(lines) + "\n", encoding="utf-8-sig", newline="")
    return path


@pytest.fixture
def conn():
    c = connect(":memory:")
    init_db(c)
    for major in ("ce", "ee"):
        c.execute("INSERT INTO majors(id, name_fa, holland_code, status) VALUES (?, 'x', 'IRC', 'draft')", (major,))
    return c


def count(c):
    return c.execute("SELECT COUNT(*) FROM interest_profiles").fetchone()[0]


def test_valid_rows_are_parsed_with_bom(tmp_path):
    rows = parse_profiles_csv(write(tmp_path / "p.csv", line(), line(major_id="ee", I="0.77")))
    assert [r.major_id for r in rows] == ["ce", "ee"]
    assert rows[0].profile == {"R": 0.5, "I": 0.8, "A": 0.2, "S": 0.1, "E": 0.2, "C": 0.7}


@pytest.mark.parametrize("overrides", [{"R": "1.5"}, {"I": "-0.1"}, {"A": "abc"}, {"C": ""}])
def test_values_outside_zero_one_are_rejected(tmp_path, overrides):
    with pytest.raises(DataValidationError):
        parse_profiles_csv(write(tmp_path / "p.csv", line(**overrides)))


@pytest.mark.parametrize("overrides", [{"occupations": ""}, {"source": ""}, {"source_url": ""}, {"date": "26/1/1"},
                                       {"status": "maybe"}, {"status": "verified"}])
def test_missing_provenance_or_verification_is_rejected(tmp_path, overrides):
    with pytest.raises(DataValidationError):
        parse_profiles_csv(write(tmp_path / "p.csv", line(**overrides)))


def test_duplicate_major_is_rejected(tmp_path):
    with pytest.raises(DataValidationError) as info:
        parse_profiles_csv(write(tmp_path / "p.csv", line(), line()))
    assert "duplicate" in info.value.errors[0]


def test_all_errors_are_reported_together_with_row_numbers(tmp_path):
    path = write(tmp_path / "p.csv", line(), line(major_id="b", R="9"), line(major_id="c"), line(major_id="d", source=""))
    with pytest.raises(DataValidationError) as info:
        parse_profiles_csv(path)
    assert len(info.value.errors) == 2
    assert info.value.errors[0].startswith("row 3") and info.value.errors[1].startswith("row 5")


def test_missing_columns_are_reported(tmp_path):
    with pytest.raises(DataValidationError, match="missing columns"):
        parse_profiles_csv(write(tmp_path / "p.csv", "ce,0.5", header="major_id,R"))


def test_only_verified_rows_are_imported_by_default(conn, tmp_path):
    path = write(tmp_path / "p.csv", line(**VERIFIED), line(major_id="ee"))
    summary = import_profiles(conn, path)
    assert (summary.imported, summary.skipped_draft, summary.skipped_unknown_major) == (1, 1, 0)
    assert count(conn) == 1


def test_include_draft_imports_everything(conn, tmp_path):
    summary = import_profiles(conn, write(tmp_path / "p.csv", line(), line(major_id="ee")), include_draft=True)
    assert summary.imported == 2


def test_profiles_of_majors_not_in_the_database_are_skipped_and_counted(conn, tmp_path):
    summary = import_profiles(conn, write(tmp_path / "p.csv", line(major_id="zzz", **VERIFIED)))
    assert (summary.imported, summary.skipped_unknown_major) == (0, 1)


def test_importing_twice_replaces_instead_of_duplicating(conn, tmp_path):
    path = write(tmp_path / "p.csv", line(**VERIFIED))
    import_profiles(conn, path)
    import_profiles(conn, path)
    assert count(conn) == 1


def test_a_failed_import_keeps_the_previous_profiles(conn, tmp_path):
    import_profiles(conn, write(tmp_path / "p.csv", line(I="0.8", **VERIFIED)))
    with pytest.raises(DataValidationError):
        import_profiles(conn, write(tmp_path / "bad.csv", line(I="7", **VERIFIED)))
    assert conn.execute("SELECT i FROM interest_profiles").fetchone()["i"] == 0.8


def test_cli_imports_and_reports_errors(tmp_path, capsys):
    db = tmp_path / "k.db"
    seed = connect(db)
    init_db(seed)
    seed.execute("INSERT INTO majors(id, name_fa, holland_code, status) VALUES ('ce', 'x', 'IRC', 'draft')")
    seed.commit()
    seed.close()
    good = write(tmp_path / "good.csv", line(**VERIFIED))
    assert main(["--db", str(db), "--profiles", str(good)]) == 0
    assert "Imported 1 interest profiles" in capsys.readouterr().out
    bad = write(tmp_path / "bad.csv", line(R="9", **VERIFIED))
    assert main(["--db", str(db), "--profiles", str(bad)]) == 1
    assert "row 2" in capsys.readouterr().err
    check = sqlite3.connect(db)
    assert check.execute("SELECT COUNT(*) FROM interest_profiles").fetchone()[0] == 1
    check.close()


def test_real_generated_file_format_is_accepted(tmp_path):
    # the file written by konkur.data.onet has exactly these columns
    path = tmp_path / "gen.csv"
    with open(path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerow({"major_id": "ce", "R": "0.538", "I": "0.762", "A": "0.158", "S": "0.163", "E": "0.246", "C": "0.755",
                         "holland_code": "ICR", "occupations": "15-1212.00;15-1252.00", "source": "O*NET 30.2 interests",
                         "source_url": "https://www.onetcenter.org/dictionary/30.2/text/interests.html", "date": "2026-02-01",
                         "status": "draft", "verified_by": "", "verified_date": ""})
    assert len(parse_profiles_csv(path)) == 1
