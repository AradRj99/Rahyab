import csv
import sqlite3

import pytest

from konkur.data.csv_import import DataValidationError
from konkur.data.knowledge_import import import_knowledge, main, parse_knowledge_csv
from konkur.data.schema import connect, init_db

COLUMNS = ["major_id", "element_id", "element_name", "value", "occupations", "source", "source_url", "date",
           "status", "verified_by", "verified_date"]
VERIFIED = {"status": "verified", "verified_by": "arad", "verified_date": "2026-10-01"}


def line(**overrides):
    row = {"major_id": "cs", "element_id": "2.C.4.a", "element_name": "Mathematics", "value": "0.7",
           "occupations": "15-1252.00", "source": "O*NET 31.0 knowledge",
           "source_url": "https://www.onetcenter.org/dictionary/31.0/mysql/", "date": "2026-08-01",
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
    for major in ("cs", "ee"):
        c.execute("INSERT INTO majors(id, name_fa, holland_code, status) VALUES (?, 'x', 'IRC', 'draft')", (major,))
    return c


def count(c):
    return c.execute("SELECT COUNT(*) FROM knowledge_profiles").fetchone()[0]


def test_valid_rows_are_parsed_with_bom(tmp_path):
    rows = parse_knowledge_csv(write(tmp_path / "k.csv", line(), line(element_id="2.C.4.b", element_name="Physics", value="0.2")))
    assert [(r.major_id, r.element_id, r.value) for r in rows] == [("cs", "2.C.4.a", 0.7), ("cs", "2.C.4.b", 0.2)]


@pytest.mark.parametrize("overrides", [{"value": "1.5"}, {"value": "-0.1"}, {"value": "abc"}, {"value": ""}])
def test_values_outside_zero_one_are_rejected(tmp_path, overrides):
    with pytest.raises(DataValidationError):
        parse_knowledge_csv(write(tmp_path / "k.csv", line(**overrides)))


@pytest.mark.parametrize("overrides", [{"occupations": ""}, {"source": ""}, {"source_url": ""}, {"element_name": ""},
                                       {"date": "26/1/1"}, {"status": "maybe"}, {"status": "verified"}])
def test_missing_provenance_or_verification_is_rejected(tmp_path, overrides):
    with pytest.raises(DataValidationError):
        parse_knowledge_csv(write(tmp_path / "k.csv", line(**overrides)))


def test_duplicate_major_and_area_is_rejected(tmp_path):
    with pytest.raises(DataValidationError) as info:
        parse_knowledge_csv(write(tmp_path / "k.csv", line(), line()))
    assert "duplicate" in info.value.errors[0]


def test_a_major_cannot_be_half_verified(tmp_path):
    path = write(tmp_path / "k.csv", line(**VERIFIED), line(element_id="2.C.4.b", element_name="Physics"))
    with pytest.raises(DataValidationError) as info:
        parse_knowledge_csv(path)
    assert "different statuses" in info.value.errors[0]


def test_all_errors_are_reported_with_row_numbers(tmp_path):
    path = write(tmp_path / "k.csv", line(), line(element_id="2.C.4.b", value="9"), line(element_id="2.C.4.c"), line(element_id="2.C.4.d", source=""))
    with pytest.raises(DataValidationError) as info:
        parse_knowledge_csv(path)
    assert len(info.value.errors) == 2
    assert info.value.errors[0].startswith("row 3") and info.value.errors[1].startswith("row 5")


def test_only_verified_majors_are_imported_by_default(conn, tmp_path):
    path = write(tmp_path / "k.csv", line(**VERIFIED), line(major_id="ee"))
    summary = import_knowledge(conn, path)
    assert (summary.imported, summary.skipped_draft) == (1, 1)
    assert count(conn) == 1


def test_include_draft_imports_everything(conn, tmp_path):
    summary = import_knowledge(conn, write(tmp_path / "k.csv", line(), line(major_id="ee")), include_draft=True)
    assert summary.imported == 2


def test_rows_of_majors_not_in_the_database_are_skipped_and_counted(conn, tmp_path):
    summary = import_knowledge(conn, write(tmp_path / "k.csv", line(major_id="zzz", **VERIFIED)))
    assert (summary.imported, summary.skipped_unknown_major) == (0, 1)


def test_importing_twice_replaces_instead_of_duplicating(conn, tmp_path):
    path = write(tmp_path / "k.csv", line(**VERIFIED))
    import_knowledge(conn, path)
    import_knowledge(conn, path)
    assert count(conn) == 1


def test_a_failed_import_keeps_the_previous_rows(conn, tmp_path):
    import_knowledge(conn, write(tmp_path / "k.csv", line(value="0.7", **VERIFIED)))
    with pytest.raises(DataValidationError):
        import_knowledge(conn, write(tmp_path / "bad.csv", line(value="9", **VERIFIED)))
    assert conn.execute("SELECT value FROM knowledge_profiles").fetchone()["value"] == 0.7


def test_cli_imports_and_reports_errors(tmp_path, capsys):
    db = tmp_path / "k.db"
    seed = connect(db)
    init_db(seed)
    seed.execute("INSERT INTO majors(id, name_fa, holland_code, status) VALUES ('cs', 'x', 'IRC', 'draft')")
    seed.commit()
    seed.close()
    good = write(tmp_path / "good.csv", line(**VERIFIED))
    assert main(["--db", str(db), "--knowledge", str(good)]) == 0
    assert "Imported 1 knowledge rows" in capsys.readouterr().out
    bad = write(tmp_path / "bad.csv", line(value="9", **VERIFIED))
    assert main(["--db", str(db), "--knowledge", str(bad)]) == 1
    assert "row 2" in capsys.readouterr().err
    check = sqlite3.connect(db)
    assert check.execute("SELECT COUNT(*) FROM knowledge_profiles").fetchone()[0] == 1
    check.close()


def test_the_real_generated_file_is_accepted():
    # data/major_knowledge.csv is produced by konkur.data.onet_knowledge; it must satisfy these rules
    from pathlib import Path
    path = Path(__file__).resolve().parents[2] / "data" / "major_knowledge.csv"
    if not path.exists():
        pytest.skip("data/major_knowledge.csv has not been generated yet")
    rows = parse_knowledge_csv(path)
    assert len(rows) == len({(r.major_id, r.element_id) for r in rows}) > 0
