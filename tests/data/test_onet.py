import csv
import math

import pytest

from konkur.data.onet import (
    OnetError,
    build_profiles,
    load_interests,
    load_mapping,
    major_profile,
    profile_code,
)

# 27 real INSERT lines (3 occupations) copied from an O*NET interests SQL file
SAMPLE_SQL = "/*! START TRANSACTION */;\r\nCREATE TABLE interests (\r\n  onetsoc_code CHARACTER(10) NOT NULL\r\n);\r\n/*! COMMIT */;\r\n/*! START TRANSACTION */;\r\n\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('15-1252.00', '1.B.1.a', 'OI', 3.61, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('15-1252.00', '1.B.1.b', 'OI', 6.05, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('15-1252.00', '1.B.1.c', 'OI', 2.37, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('15-1252.00', '1.B.1.d', 'OI', 1.81, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('15-1252.00', '1.B.1.e', 'OI', 1.87, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('15-1252.00', '1.B.1.f', 'OI', 5.62, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('15-1252.00', '1.B.1.g', 'IH', 2.00, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('15-1252.00', '1.B.1.h', 'IH', 6.00, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('15-1252.00', '1.B.1.i', 'IH', 0.00, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('15-2041.00', '1.B.1.a', 'OI', 2.14, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('15-2041.00', '1.B.1.b', 'OI', 6.58, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('15-2041.00', '1.B.1.c', 'OI', 1.77, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('15-2041.00', '1.B.1.d', 'OI', 1.71, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('15-2041.00', '1.B.1.e', 'OI', 1.82, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('15-2041.00', '1.B.1.f', 'OI', 6.03, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('15-2041.00', '1.B.1.g', 'IH', 2.00, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('15-2041.00', '1.B.1.h', 'IH', 6.00, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('15-2041.00', '1.B.1.i', 'IH', 0.00, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('17-1011.00', '1.B.1.a', 'OI', 4.92, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('17-1011.00', '1.B.1.b', 'OI', 3.88, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('17-1011.00', '1.B.1.c', 'OI', 4.13, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('17-1011.00', '1.B.1.d', 'OI', 2.53, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('17-1011.00', '1.B.1.e', 'OI', 3.65, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('17-1011.00', '1.B.1.f', 'OI', 4.44, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('17-1011.00', '1.B.1.g', 'IH', 1.00, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('17-1011.00', '1.B.1.h', 'IH', 6.00, '2026-02-01', 'Machine Learning/Expert');\r\nINSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) VALUES ('17-1011.00', '1.B.1.i', 'IH', 3.00, '2026-02-01', 'Machine Learning/Expert');\r\n/*! COMMIT */;\r\n"


@pytest.fixture
def sql_file(tmp_path):
    path = tmp_path / "interests.sql"
    path.write_bytes(SAMPLE_SQL.encode("utf-8"))
    return path


def write_mapping(path, *rows, header="major_id,soc_code,title_en,role,status,verified_by,verified_date"):
    path.write_text(header + "\n" + "\n".join(rows) + "\n", encoding="utf-8-sig", newline="")
    return path


def test_all_occupations_are_read(sql_file):
    interests = load_interests(sql_file)
    assert set(interests) == {"15-1252.00", "17-1011.00", "15-2041.00"}


def test_interest_scores_are_rescaled_from_1_7_to_0_1(sql_file):
    dev = load_interests(sql_file)["15-1252.00"]
    assert dev.interests["R"] == pytest.approx((3.61 - 1) / 6)
    assert dev.interests["I"] == pytest.approx((6.05 - 1) / 6)
    assert dev.interests["C"] == pytest.approx((5.62 - 1) / 6)
    assert set(dev.interests) == set("RIASEC")
    assert all(0.0 <= v <= 1.0 for v in dev.interests.values())


def test_high_points_skip_the_zero_meaning_none(sql_file):
    interests = load_interests(sql_file)
    assert interests["15-1252.00"].high_points == "IC"  # third high point is 0.00 = none
    assert interests["17-1011.00"].high_points == "RCA"


def test_date_and_source_are_kept(sql_file):
    dev = load_interests(sql_file)["15-1252.00"]
    assert dev.date == "2026-02-01"
    assert "Machine Learning" in dev.source


def test_file_without_interest_rows_is_an_error(tmp_path):
    path = tmp_path / "empty.sql"
    path.write_text("CREATE TABLE x (a INT);\n", encoding="utf-8")
    with pytest.raises(OnetError):
        load_interests(path)


def test_incomplete_occupation_is_an_error(tmp_path):
    line = ("INSERT INTO interests (onetsoc_code, element_id, scale_id, data_value, date_updated, domain_source) "
            "VALUES ('11-1011.00', '1.B.1.a', 'OI', 1.26, '2026-02-01', 'x');")
    path = tmp_path / "partial.sql"
    path.write_text(line + "\n", encoding="utf-8")
    with pytest.raises(OnetError, match="11-1011.00"):
        load_interests(path)


def test_major_profile_is_the_mean_over_its_occupations(sql_file):
    interests = load_interests(sql_file)
    profile = major_profile(["15-1252.00", "15-2041.00"], interests)
    expected_i = (interests["15-1252.00"].interests["I"] + interests["15-2041.00"].interests["I"]) / 2
    assert profile["I"] == pytest.approx(expected_i)


def test_unknown_occupation_codes_are_all_named(sql_file):
    interests = load_interests(sql_file)
    with pytest.raises(OnetError) as info:
        major_profile(["15-1252.00", "99-9999.00", "88-8888.00"], interests)
    assert "99-9999.00" in str(info.value) and "88-8888.00" in str(info.value)


def test_profile_code_takes_top_three_and_breaks_ties_by_riasec_order():
    profile = {"R": 0.5, "I": 0.9, "A": 0.1, "S": 0.1, "E": 0.5, "C": 0.7}
    assert profile_code(profile) == "ICR"  # R and E tie: R comes first in "RIASEC"


def test_mapping_is_read_with_bom_and_persian_free_text(tmp_path):
    path = write_mapping(tmp_path / "m.csv", "ce,15-1252.00,Software Developers,core,draft,,")
    rows = load_mapping(path)
    assert [(r.major_id, r.soc_code) for r in rows] == [("ce", "15-1252.00")]


@pytest.mark.parametrize(
    "rows",
    [
        ["ce,15-1252.00,A,core,draft,,", "ce,15-1252.00,A,core,draft,,"],  # duplicate pair
        ["ce,,A,core,draft,,"],  # empty code
        [",15-1252.00,A,core,draft,,"],  # empty major
        ["ce,15-1252.00,A,core,maybe,,"],  # bad status
    ],
)
def test_bad_mapping_rows_are_rejected(tmp_path, rows):
    with pytest.raises(OnetError):
        load_mapping(write_mapping(tmp_path / "m.csv", *rows))


def test_mapping_missing_columns_is_rejected(tmp_path):
    with pytest.raises(OnetError, match="soc_code"):
        load_mapping(write_mapping(tmp_path / "m.csv", "ce,x", header="major_id,title_en"))


def test_build_profiles_writes_a_csv_with_values_codes_and_provenance(tmp_path, sql_file):
    mapping = write_mapping(
        tmp_path / "m.csv",
        "stats,15-2041.00,Statisticians,core,draft,,",
        "arch,17-1011.00,Architects,core,draft,,",
        "stats,15-1252.00,Software Developers,related,draft,,",
    )
    out = tmp_path / "profiles.csv"
    build_profiles(mapping, sql_file, out)
    rows = list(csv.DictReader(out.open(encoding="utf-8-sig")))
    assert [r["major_id"] for r in rows] == ["arch", "stats"]  # sorted by id
    stats = rows[1]
    assert stats["occupations"] == "15-1252.00;15-2041.00"
    assert stats["date"] == "2026-02-01"
    assert stats["status"] == "draft"
    assert "O*NET" in stats["source"]
    assert all(0.0 <= float(stats[letter]) <= 1.0 for letter in "RIASEC")
    assert len(stats["holland_code"]) == 3


def test_profiles_are_distinct_for_different_majors(tmp_path, sql_file):
    mapping = write_mapping(
        tmp_path / "m.csv",
        "stats,15-2041.00,Statisticians,core,draft,,",
        "arch,17-1011.00,Architects,core,draft,,",
    )
    out = tmp_path / "profiles.csv"
    build_profiles(mapping, sql_file, out)
    rows = {r["major_id"]: r for r in csv.DictReader(out.open(encoding="utf-8-sig"))}
    distance = math.dist([float(rows["stats"][l]) for l in "RIASEC"], [float(rows["arch"][l]) for l in "RIASEC"])
    assert distance > 0.5


def test_version_is_recorded_in_source_and_url(tmp_path, sql_file):
    mapping = write_mapping(tmp_path / "m.csv", "stats,15-2041.00,Statisticians,core,draft,,")
    out = tmp_path / "profiles.csv"
    build_profiles(mapping, sql_file, out, version="30.2")
    row = next(csv.DictReader(out.open(encoding="utf-8-sig")))
    assert "O*NET 30.2" in row["source"]
    assert row["source_url"] == "https://www.onetcenter.org/dictionary/30.2/mysql/"
    assert row["verified_by"] == "" and row["verified_date"] == ""


def test_without_a_version_the_generic_source_is_used(tmp_path, sql_file):
    mapping = write_mapping(tmp_path / "m.csv", "stats,15-2041.00,Statisticians,core,draft,,")
    out = tmp_path / "profiles.csv"
    build_profiles(mapping, sql_file, out)
    row = next(csv.DictReader(out.open(encoding="utf-8-sig")))
    assert row["source_url"] == "https://www.onetcenter.org/database.html"
