from datetime import date

import pytest
from fastapi.testclient import TestClient

from konkur.web.app import create_app
from konkur.web.interest_test import (
    GROUP_COUNT,
    INTEREST_GROUPS,
    INTEREST_TEST_VALIDATED,
    count_choices,
    raw_shares,
    relative_profile,
)

TODAY = date(2026, 10, 22)
LETTERS = "RIASEC"


def choose(letter_for_group):
    """Build choices: for every group pick the statement of the letter given for that group."""
    choices = {}
    for index, group in enumerate(INTEREST_GROUPS):
        wanted = letter_for_group(index)
        choices[group["id"]] = next(i["id"] for i in group["items"] if i["letter"] == wanted)
    return choices


def always(letter):
    return choose(lambda index: letter)


def balanced():
    return choose(lambda index: LETTERS[index % 6])  # each letter exactly twice


def client_for(db):
    return TestClient(create_app(db, today=TODAY))


def test_there_are_twelve_groups_of_six():
    assert GROUP_COUNT == 12
    assert all(len(group["items"]) == 6 for group in INTEREST_GROUPS)


def test_every_group_has_exactly_one_statement_per_letter():
    for group in INTEREST_GROUPS:
        assert sorted(item["letter"] for item in group["items"]) == sorted(LETTERS)


def test_ids_are_unique_and_texts_not_empty():
    ids = [item["id"] for group in INTEREST_GROUPS for item in group["items"]]
    assert len(set(ids)) == len(ids) == 72
    assert all(item["text"].strip() for group in INTEREST_GROUPS for item in group["items"])
    assert all(group["prompt"].strip() for group in INTEREST_GROUPS)


def test_letters_are_rotated_between_groups():
    first_letters = {group["items"][0]["letter"] for group in INTEREST_GROUPS}
    assert len(first_letters) == 6  # a letter is not always in the same position


def test_test_is_flagged_as_not_validated():
    assert INTEREST_TEST_VALIDATED is False


def test_counts_for_a_focused_student():
    counts = count_choices(always("I"))
    assert counts == {"R": 0, "I": 12, "A": 0, "S": 0, "E": 0, "C": 0}


def test_partial_answers_are_allowed():
    first = INTEREST_GROUPS[0]
    counts = count_choices({first["id"]: first["items"][0]["id"]})
    assert sum(counts.values()) == 1


def test_nothing_answered_gives_a_flat_profile_and_zero_shares():
    counts = count_choices({})
    assert relative_profile(counts) == {letter: 0.5 for letter in LETTERS}
    assert raw_shares(counts) == {letter: 0.0 for letter in LETTERS}


def test_balanced_answers_give_a_flat_profile():
    counts = count_choices(balanced())
    assert counts == {letter: 2 for letter in LETTERS}
    assert relative_profile(counts) == pytest.approx({letter: 0.5 for letter in LETTERS})


def test_focused_answers_give_a_spiky_profile():
    profile = relative_profile(count_choices(always("A")))
    assert profile["A"] == 1.0
    assert all(profile[letter] == pytest.approx(0.25) for letter in "RISEC")


def test_profile_keeps_order_and_stays_in_range():
    counts = {"R": 5, "I": 4, "A": 1, "S": 1, "E": 1, "C": 0}
    profile = relative_profile(counts)
    assert profile["R"] > profile["I"] > profile["A"] > profile["C"]
    assert all(0.0 <= value <= 1.0 for value in profile.values())


def test_profile_grows_more_pronounced_with_more_answers():
    one = relative_profile({"R": 1, "I": 0, "A": 0, "S": 0, "E": 0, "C": 0})
    many = relative_profile({"R": 6, "I": 0, "A": 0, "S": 0, "E": 0, "C": 0})
    assert many["R"] - 0.5 > one["R"] - 0.5 > 0


def test_raw_shares_sum_to_one_when_answered():
    shares = raw_shares(count_choices(balanced()))
    assert sum(shares.values()) == pytest.approx(1.0)


def test_unknown_group_raises():
    with pytest.raises(ValueError):
        count_choices({"g99": "g99a"})


def test_statement_from_another_group_raises():
    with pytest.raises(ValueError):
        count_choices({INTEREST_GROUPS[0]["id"]: INTEREST_GROUPS[1]["items"][0]["id"]})


def test_get_test_does_not_reveal_letters(make_db):
    response = client_for(make_db()).get("/api/interest-test")
    assert response.status_code == 200
    body = response.json()
    assert body["validated"] is False
    assert body["demo"] is False
    assert len(body["groups"]) == 12
    for group in body["groups"]:
        assert set(group) == {"id", "prompt", "items"}
        assert all(set(item) == {"id", "text"} for item in group["items"])


def test_score_endpoint_returns_profile_raw_and_flags(make_db):
    body = client_for(make_db()).post("/api/interest-test/score", json={"choices": always("S")}).json()
    assert body["riasec"]["S"] == 1.0
    assert body["raw"]["S"] == 1.0
    assert body["answered"] == 12
    assert body["validated"] is False
    assert body["demo"] is False


def test_score_endpoint_accepts_partial_answers_for_the_live_radar(make_db):
    first = INTEREST_GROUPS[0]
    response = client_for(make_db()).post(
        "/api/interest-test/score", json={"choices": {first["id"]: first["items"][0]["id"]}}
    )
    assert response.status_code == 200
    assert response.json()["answered"] == 1


def test_score_endpoint_rejects_bad_choices_with_422(make_db):
    client = client_for(make_db())
    assert client.post("/api/interest-test/score", json={"choices": {"g99": "g99a"}}).status_code == 422
    other = {INTEREST_GROUPS[0]["id"]: INTEREST_GROUPS[1]["items"][0]["id"]}
    assert client.post("/api/interest-test/score", json={"choices": other}).status_code == 422
