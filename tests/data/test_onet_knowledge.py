import csv

import pytest

from konkur.data.onet import OnetError
from konkur.data.onet_knowledge import (
    build_knowledge_profiles,
    knowledge_profile,
    load_element_names,
    load_knowledge,
    main,
)

# real lines from the O*NET 31.0 knowledge / content-model-reference SQL files
SAMPLE_KNOWLEDGE = "/*! START TRANSACTION */;\r\nINSERT INTO knowledge (onetsoc_code, element_id, scale_id, data_value, n, standard_error, lower_ci_bound, upper_ci_bound, recommend_suppress, not_relevant, date_updated, domain_source) VALUES ('15-1252.00', '2.C.3.a', 'IM', 4.75, 22, 0.1045, 4.5368, 4.9715, 'N', NULL, '2025-08-01', 'Incumbent');\r\nINSERT INTO knowledge (onetsoc_code, element_id, scale_id, data_value, n, standard_error, lower_ci_bound, upper_ci_bound, recommend_suppress, not_relevant, date_updated, domain_source) VALUES ('15-1252.00', '2.C.3.a', 'LV', 6.23, 22, 0.2131, 5.7858, 6.6722, 'N', 'N', '2025-08-01', 'Incumbent');\r\nINSERT INTO knowledge (onetsoc_code, element_id, scale_id, data_value, n, standard_error, lower_ci_bound, upper_ci_bound, recommend_suppress, not_relevant, date_updated, domain_source) VALUES ('15-1252.00', '2.C.4.b', 'IM', 1.28, 22, 0.2130, 1.0000, 1.7242, 'N', NULL, '2025-08-01', 'Incumbent');\r\nINSERT INTO knowledge (onetsoc_code, element_id, scale_id, data_value, n, standard_error, lower_ci_bound, upper_ci_bound, recommend_suppress, not_relevant, date_updated, domain_source) VALUES ('15-1252.00', '2.C.4.b', 'LV', 0.44, 22, 0.3240, 0.0000, 1.1109, 'Y', 'Y', '2025-08-01', 'Incumbent');\r\nINSERT INTO knowledge (onetsoc_code, element_id, scale_id, data_value, n, standard_error, lower_ci_bound, upper_ci_bound, recommend_suppress, not_relevant, date_updated, domain_source) VALUES ('15-1252.00', '2.C.4.c', 'IM', 1.24, 22, 0.2067, 1.0000, 1.6718, 'N', NULL, '2025-08-01', 'Incumbent');\r\nINSERT INTO knowledge (onetsoc_code, element_id, scale_id, data_value, n, standard_error, lower_ci_bound, upper_ci_bound, recommend_suppress, not_relevant, date_updated, domain_source) VALUES ('15-1252.00', '2.C.4.c', 'LV', 0.35, 22, 0.2478, 0.0000, 0.8659, 'Y', 'Y', '2025-08-01', 'Incumbent');\r\nINSERT INTO knowledge (onetsoc_code, element_id, scale_id, data_value, n, standard_error, lower_ci_bound, upper_ci_bound, recommend_suppress, not_relevant, date_updated, domain_source) VALUES ('17-2071.00', '2.C.3.a', 'IM', 4.67, 20, 0.1672, 4.3174, 5.0000, 'N', NULL, '2023-08-01', 'Incumbent');\r\nINSERT INTO knowledge (onetsoc_code, element_id, scale_id, data_value, n, standard_error, lower_ci_bound, upper_ci_bound, recommend_suppress, not_relevant, date_updated, domain_source) VALUES ('17-2071.00', '2.C.3.a', 'LV', 6.01, 20, 0.3785, 5.2181, 6.8023, 'N', 'N', '2023-08-01', 'Incumbent');\r\nINSERT INTO knowledge (onetsoc_code, element_id, scale_id, data_value, n, standard_error, lower_ci_bound, upper_ci_bound, recommend_suppress, not_relevant, date_updated, domain_source) VALUES ('17-2071.00', '2.C.4.b', 'IM', 3.58, 20, 0.2197, 3.1164, 4.0359, 'N', NULL, '2023-08-01', 'Incumbent');\r\nINSERT INTO knowledge (onetsoc_code, element_id, scale_id, data_value, n, standard_error, lower_ci_bound, upper_ci_bound, recommend_suppress, not_relevant, date_updated, domain_source) VALUES ('17-2071.00', '2.C.4.b', 'LV', 4.45, 20, 0.2062, 4.0185, 4.8817, 'N', 'N', '2023-08-01', 'Incumbent');\r\nINSERT INTO knowledge (onetsoc_code, element_id, scale_id, data_value, n, standard_error, lower_ci_bound, upper_ci_bound, recommend_suppress, not_relevant, date_updated, domain_source) VALUES ('17-2071.00', '2.C.4.c', 'IM', 2.36, 20, 0.1185, 2.1167, 2.6126, 'N', NULL, '2023-08-01', 'Incumbent');\r\nINSERT INTO knowledge (onetsoc_code, element_id, scale_id, data_value, n, standard_error, lower_ci_bound, upper_ci_bound, recommend_suppress, not_relevant, date_updated, domain_source) VALUES ('17-2071.00', '2.C.4.c', 'LV', 2.63, 20, 0.2968, 2.0047, 3.2471, 'N', 'N', '2023-08-01', 'Incumbent');\r\nINSERT INTO knowledge (onetsoc_code, element_id, scale_id, data_value, n, standard_error, lower_ci_bound, upper_ci_bound, recommend_suppress, not_relevant, date_updated, domain_source) VALUES ('17-2011.00', '2.C.2.b', 'IM', 1.00, 14, 0.0000, NULL, NULL, 'Y', NULL, '2026-08-01', 'Incumbent');\r\n/*! COMMIT */;\r\n"
SAMPLE_REFERENCE = "/*! START TRANSACTION */;\r\nINSERT INTO content_model_reference (element_id, element_name, description) VALUES ('2.C.3.a', 'Computers and Electronics', 'Knowledge of circuit boards, processors, chips, electronic equipment, and computer hardware and software, including applications and programming.');\r\nINSERT INTO content_model_reference (element_id, element_name, description) VALUES ('2.C.4.b', 'Physics', 'Knowledge and prediction of physical principles, laws, their interrelationships, and applications to understanding fluid, material, and atmospheric dynamics, and mechanical, electrical, atomic and sub-atomic structures and processes.');\r\nINSERT INTO content_model_reference (element_id, element_name, description) VALUES ('2.C.4.c', 'Chemistry', 'Knowledge of the chemical composition, structure, and properties of substances and of the chemical processes and transformations that they undergo. This includes uses of chemicals and their interactions, danger signs, production techniques, and disposal methods.');\r\n/*! COMMIT */;\r\n"
EXPECT = {('15-1252.00', '2.C.3.a'): 4.75, ('15-1252.00', '2.C.4.b'): 1.28, ('15-1252.00', '2.C.4.c'): 1.24, ('17-2071.00', '2.C.3.a'): 4.67, ('17-2071.00', '2.C.4.b'): 3.58, ('17-2071.00', '2.C.4.c'): 2.36}  # (occupation, area) -> importance on the 1..5 scale, copied from the file
FLAG_OCCUPATION, FLAG_AREA = ('17-2011.00', '2.C.2.b')


@pytest.fixture
def files(tmp_path):
    knowledge = tmp_path / "knowledge.sql"
    reference = tmp_path / "reference.sql"
    knowledge.write_bytes(SAMPLE_KNOWLEDGE.encode("utf-8"))
    reference.write_bytes(SAMPLE_REFERENCE.encode("utf-8"))
    return knowledge, reference


def write_mapping(path, *rows):
    header = "major_id,soc_code,title_en,role,status,verified_by,verified_date"
    path.write_text(header + "\n" + "\n".join(rows) + "\n", encoding="utf-8-sig", newline="")
    return path


def test_element_names_are_read(files):
    names = load_element_names(files[1])
    assert names["2.C.3.a"] == "Computers and Electronics"
    assert names["2.C.4.c"] == "Chemistry"


def test_importance_is_rescaled_from_1_5_to_0_1(files):
    ratings = load_knowledge(files[0])
    value = ratings["15-1252.00"].values["2.C.3.a"]
    assert value == pytest.approx((EXPECT[("15-1252.00", "2.C.3.a")] - 1) / 4)
    assert 0.0 <= value <= 1.0


def test_only_the_importance_scale_is_used_not_level(files):
    ratings = load_knowledge(files[0])
    assert set(ratings["17-2071.00"].values) == {"2.C.3.a", "2.C.4.b", "2.C.4.c"}  # one value per area, not two


def test_rows_flagged_unreliable_by_onet_are_ignored(files):
    ratings = load_knowledge(files[0])
    assert FLAG_AREA not in ratings.get(FLAG_OCCUPATION, type("x", (), {"values": {}})).values


def test_date_is_the_latest_update(files):
    assert load_knowledge(files[0])["15-1252.00"].date >= "2023-01-01"


def test_a_file_without_knowledge_rows_is_an_error(tmp_path):
    path = tmp_path / "empty.sql"
    path.write_text("CREATE TABLE x (a INT);\n", encoding="utf-8")
    with pytest.raises(OnetError):
        load_knowledge(path)


def test_profile_is_the_mean_over_the_occupations_that_have_the_area(files):
    ratings = load_knowledge(files[0])
    profile = knowledge_profile(["15-1252.00", "17-2071.00"], ratings, ["2.C.3.a", "2.C.4.b"])
    expected = ((EXPECT[("15-1252.00", "2.C.3.a")] - 1) / 4 + (EXPECT[("17-2071.00", "2.C.3.a")] - 1) / 4) / 2
    assert profile["2.C.3.a"] == pytest.approx(expected)


def test_unknown_occupation_is_named(files):
    ratings = load_knowledge(files[0])
    with pytest.raises(OnetError, match="99-9999.00"):
        knowledge_profile(["15-1252.00", "99-9999.00"], ratings, ["2.C.3.a"])


def test_an_area_with_no_data_at_all_is_an_error(files):
    ratings = load_knowledge(files[0])
    with pytest.raises(OnetError, match="2.C.9.z"):
        knowledge_profile(["15-1252.00"], ratings, ["2.C.9.z"])


def test_build_writes_one_row_per_major_and_area_with_provenance(tmp_path, files):
    mapping = write_mapping(
        tmp_path / "m.csv",
        "cs,15-1252.00,Software Developers,core,draft,,",
        "ee,17-2071.00,Electrical Engineers,core,draft,,",
    )
    out = tmp_path / "k.csv"
    results = build_knowledge_profiles(mapping, files[0], files[1], out, version="31.0")
    rows = list(csv.DictReader(out.open(encoding="utf-8-sig")))
    assert len(rows) == len(results) == 2 * 3
    assert [r["major_id"] for r in rows] == ["cs"] * 3 + ["ee"] * 3
    first = rows[0]
    assert first["element_id"] == "2.C.3.a" and first["element_name"] == "Computers and Electronics"
    assert 0.0 <= float(first["value"]) <= 1.0
    assert first["status"] == "draft" and first["verified_by"] == ""
    assert "O*NET 31.0 knowledge" in first["source"]
    assert first["source_url"] == "https://www.onetcenter.org/dictionary/31.0/mysql/"
    assert first["occupations"] == "15-1252.00"


def test_cs_and_ee_differ_in_physics_in_the_written_file(tmp_path, files):
    mapping = write_mapping(
        tmp_path / "m.csv", "cs,15-1252.00,Software Developers,core,draft,,", "ee,17-2071.00,Electrical Engineers,core,draft,,"
    )
    out = tmp_path / "k.csv"
    build_knowledge_profiles(mapping, files[0], files[1], out)
    rows = {(r["major_id"], r["element_id"]): float(r["value"]) for r in csv.DictReader(out.open(encoding="utf-8-sig"))}
    assert rows[("ee", "2.C.4.b")] - rows[("cs", "2.C.4.b")] > 0.2


def test_cli_writes_the_file(tmp_path, files, capsys):
    mapping = write_mapping(tmp_path / "m.csv", "cs,15-1252.00,Software Developers,core,draft,,")
    out = tmp_path / "k.csv"
    code = main(["--knowledge", str(files[0]), "--reference", str(files[1]), "--mapping", str(mapping),
                 "--out", str(out), "--onet-version", "31.0"])
    assert code == 0 and out.exists()
    assert "Wrote" in capsys.readouterr().out


def test_cli_reports_problems_without_a_traceback(tmp_path, files, capsys):
    mapping = write_mapping(tmp_path / "m.csv", "cs,99-9999.00,Nothing,core,draft,,")
    code = main(["--knowledge", str(files[0]), "--reference", str(files[1]), "--mapping", str(mapping),
                 "--out", str(tmp_path / "k.csv")])
    assert code == 1
    assert "99-9999.00" in capsys.readouterr().err
