import csv

import pytest

from konkur.data.jobvision_pdf import (
    CLEAN_NAMES,
    COLUMNS,
    clean_name,
    confidence_from_text,
    fix_word,
    number,
    parse_page,
    row_values,
    write_csv,
)


def rv(text):
    """The PDF stores Persian words in visual (reversed) order."""
    return text[::-1]


def word(text, x, y):
    return {"text": text, "x0": x, "top": y}


class FakePage:
    def __init__(self, words):
        self._words = words

    def extract_words(self):
        return self._words


def digital_marketing_page():
    """Words at the real coordinates of page 290 of the report (digital marketing, Tehran, specialist)."""
    return FakePage([
        word(rv("دیجیتال\u200cمارکتینگ"), 813, 75), word(rv("تهران"), 396, 75), word(rv("کارشناس"), 236, 75),
        word(rv("اطمینان"), 102, 80), word(rv("بالا"), 90, 80),
        # requested salary row (the "25" is glued to the reversed word "million")
        word("20", 347, 210), word(rv("میلیون") + "25", 434, 209), word("33", 575, 203), word("44", 696, 210), word("59", 809, 210),
        # received salary row
        word("15", 347, 274), word("19", 460, 274), word("25", 577, 268), word("32", 696, 274), word("39", 808, 274),
        # left panel: expected range, growth, variable pay share
        word("44", 200, 167), word("25", 240, 167), word("33٪", 239, 285), word("5٪", 244, 401),
    ])


def test_numbers_are_read_even_when_glued_to_a_word_or_written_in_persian_digits():
    assert number(rv("میلیون") + "25") == 25
    assert number("33٪") == 33 and number("٪10") == 10 and number("۴۴") == 44 and number("12.5") == 12.5
    assert number("تهران") is None


def test_row_values_assign_numbers_by_position_not_text_order():
    words = [word("59", 809, 210), word("20", 347, 210), word("33", 575, 203), word("44", 696, 210), word("25", 460, 210)]
    assert row_values(words, 195, 222) == {10: 20, 25: 25, 50: 33, 75: 44, 90: 59}


def test_numbers_outside_the_band_or_far_from_any_axis_label_are_ignored():
    words = [word("20", 347, 210), word("77", 575, 400), word("66", 20, 210)]
    assert row_values(words, 195, 222) == {10: 20}


def test_pure_persian_words_are_reversed_back_latin_words_are_kept():
    assert fix_word(rv("تهران")) == "تهران"
    assert fix_word("PHP") == "PHP"


@pytest.mark.parametrize("text,expected", [("ضریب اطمینان بالا", "high"), ("اطمینان باال", "high"), ("اطمینان متوسط", "medium"),
                                           ("اطمینان پایین", "low"), ("ضریب اطمینان قابل قبول", "acceptable"),
                                           ("عریب اطمینان اب بول", "acceptable"), ("???", "unknown")])
def test_confidence_rating(text, expected):
    assert confidence_from_text(text) == expected


def test_clean_name_normalizes_zero_width_spaces_and_repairs_known_titles():
    assert clean_name("مهندسی\u200cبرق") == "مهندسی برق"
    assert clean_name("اراحی گرافیک") == "طراحی گرافیک"
    assert clean_name("etc.) (Laravel, PHP") == "PHP (Laravel, etc.)"
    assert all(CLEAN_NAMES[k] != k for k in CLEAN_NAMES)


def test_a_complete_slide_is_parsed():
    row = parse_page(digital_marketing_page())
    assert row["category"] == "دیجیتال مارکتینگ"
    assert row["city"] == "تهران" and row["level"] == "کارشناس"
    assert row["requested"] == [20, 25, 33, 44, 59]
    assert row["received"] == [15, 19, 25, 32, 39]
    assert row["growth_pct"] == 33 and row["variable_pct"] == 5
    assert row["confidence"] == "high"


def test_a_slide_with_a_missing_value_is_not_guessed():
    page = digital_marketing_page()
    page._words = [w for w in page._words if w["text"] != "19"]
    assert parse_page(page) is None


def test_a_slide_with_decreasing_percentiles_is_rejected():
    page = digital_marketing_page()
    for w in page._words:
        if w["text"] == "39":
            w["text"] = "10"  # the 90th percentile below the 75th
    assert parse_page(page) is None


def test_a_page_without_a_header_is_not_a_salary_slide():
    assert parse_page(FakePage([word("20", 347, 210)])) is None


def test_csv_has_one_row_per_slide_with_all_columns(tmp_path):
    row = {"page": 290, **parse_page(digital_marketing_page())}
    path = tmp_path / "salaries.csv"
    write_csv([row], path)
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    assert list(rows[0]) == COLUMNS
    assert rows[0]["page"] == "290" and rows[0]["rec_p50"] == "25" and rows[0]["req_p90"] == "59"
    assert rows[0]["growth_pct"] == "33" and rows[0]["confidence"] == "high"
