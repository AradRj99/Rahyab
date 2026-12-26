"""Interest profiles of majors, built from the O*NET "interests" table.

O*NET (U.S. Department of Labor, licence CC BY 4.0) gives every occupation a score from 1 to 7 for
each of the six Holland interests (scale "OI") and up to three "high-point" codes (scale "IH",
1=R .. 6=C, 0 = none). A major's profile is the mean of the profiles of the occupations it leads to;
the mapping major -> occupations is a human judgement kept in data/major_occupations.csv.

This reads the SQL file distributed by O*NET (plain INSERT statements); nothing is scraped.

    python -m konkur.data.onet --interests data/raw/13_interests.sql \
        --mapping data/major_occupations.csv --out data/major_profiles.csv
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from dataclasses import dataclass
from pathlib import Path

LETTERS = "RIASEC"
_OI_ELEMENTS = dict(zip(("1.B.1.a", "1.B.1.b", "1.B.1.c", "1.B.1.d", "1.B.1.e", "1.B.1.f"), LETTERS))
_IH_ELEMENTS = ("1.B.1.g", "1.B.1.h", "1.B.1.i")  # first, second, third high point
_ROW = re.compile(r"VALUES \('([^']+)', '([^']+)', '([A-Z]+)', ([\d.]+), '([\d-]+)', '([^']*)'\)")
_STATUSES = {"draft", "verified"}
PROFILE_SOURCE = (
    "O*NET interests (scale OI 1-7 rescaled to 0-1; mean over the mapped occupations); "
    "O*NET database download, licence CC BY 4.0"
)
PROFILE_SOURCE_URL = "https://www.onetcenter.org/database.html"


def source_for_version(version: str | None) -> tuple[str, str]:
    """The (source text, source url) to record; with a version they point at that release's data dictionary."""
    if not version:
        return PROFILE_SOURCE, PROFILE_SOURCE_URL
    return (
        PROFILE_SOURCE.replace("O*NET interests", f"O*NET {version} interests", 1),
        f"https://www.onetcenter.org/dictionary/{version}/mysql/",
    )


class OnetError(Exception):
    """A problem with the O*NET file or the mapping file."""


@dataclass(frozen=True)
class OccupationInterests:
    soc_code: str
    interests: dict[str, float]  # letter -> 0..1
    high_points: str  # e.g. "IC" (zeros = "no high point" are skipped)
    date: str
    source: str


@dataclass(frozen=True)
class MappingRow:
    major_id: str
    soc_code: str
    title_en: str
    role: str
    status: str
    verified_by: str
    verified_date: str


def load_interests(path: Path) -> dict[str, OccupationInterests]:
    """Parse the O*NET interests SQL file into one record per occupation."""
    raw: dict[str, dict] = {}
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            match = _ROW.search(line)
            if not match:
                continue
            code, element, scale, value, date, source = match.groups()
            entry = raw.setdefault(code, {"OI": {}, "IH": {}, "date": date, "source": source})
            if scale in ("OI", "IH"):
                entry[scale][element] = float(value)
            entry["date"] = max(entry["date"], date)
    if not raw:
        raise OnetError(f"no interest rows found in {path}: is it the O*NET interests SQL file?")

    result: dict[str, OccupationInterests] = {}
    for code, entry in raw.items():
        if set(entry["OI"]) != set(_OI_ELEMENTS) or set(entry["IH"]) != set(_IH_ELEMENTS):
            raise OnetError(f"incomplete interest data for occupation {code}")
        interests = {_OI_ELEMENTS[element]: (value - 1) / 6 for element, value in entry["OI"].items()}
        high_points = "".join(
            LETTERS[int(entry["IH"][element]) - 1] for element in _IH_ELEMENTS if int(entry["IH"][element]) > 0
        )
        result[code] = OccupationInterests(code, interests, high_points, entry["date"], entry["source"])
    return result


def load_mapping(path: Path) -> list[MappingRow]:
    """Read data/major_occupations.csv (major -> occupations, a human judgement)."""
    required = ("major_id", "soc_code", "title_en", "role", "status", "verified_by", "verified_date")
    rows: list[MappingRow] = []
    seen: set[tuple[str, str]] = set()
    errors: list[str] = []
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        missing = [name for name in required if name not in (reader.fieldnames or [])]
        if missing:
            raise OnetError(f"mapping file is missing columns: {', '.join(missing)}")
        for number, row in enumerate(reader, start=2):
            clean = {key: (value or "").strip() for key, value in row.items() if key}
            if not clean["major_id"] or not clean["soc_code"]:
                errors.append(f"row {number}: major_id and soc_code are required")
                continue
            if clean["status"] not in _STATUSES:
                errors.append(f"row {number}: status must be draft or verified, got {clean['status']!r}")
            key = (clean["major_id"], clean["soc_code"])
            if key in seen:
                errors.append(f"row {number}: duplicate pair {key[0]} / {key[1]}")
            seen.add(key)
            rows.append(MappingRow(**{name: clean[name] for name in required}))
    if errors:
        raise OnetError("; ".join(errors))
    return rows


def major_profile(soc_codes: list[str], interests: dict[str, OccupationInterests]) -> dict[str, float]:
    """Mean interest profile (0..1 per letter) of the given occupations."""
    unknown = [code for code in soc_codes if code not in interests]
    if unknown:
        raise OnetError("occupation codes not found in the O*NET file: " + ", ".join(unknown))
    return {
        letter: sum(interests[code].interests[letter] for code in soc_codes) / len(soc_codes)
        for letter in LETTERS
    }


def profile_code(profile: dict[str, float]) -> str:
    """The three strongest letters, strongest first (ties broken by the order of "RIASEC")."""
    ranked = sorted(LETTERS, key=lambda letter: (-profile[letter], LETTERS.index(letter)))
    return "".join(ranked[:3])


def build_profiles(mapping_path: Path, interests_path: Path, out_path: Path, version: str | None = None) -> list[dict]:
    """Write one row per major: mean profile, derived Holland code, occupations used, provenance.

    Every row is "draft": a person must check the mapping and the numbers before it is verified.
    """
    interests = load_interests(interests_path)
    source, source_url = source_for_version(version)
    by_major: dict[str, list[str]] = {}
    for row in load_mapping(mapping_path):
        by_major.setdefault(row.major_id, []).append(row.soc_code)

    results = []
    for major_id in sorted(by_major):
        codes = sorted(by_major[major_id])
        profile = major_profile(codes, interests)
        results.append(
            {
                "major_id": major_id,
                **{letter: f"{profile[letter]:.3f}" for letter in LETTERS},
                "holland_code": profile_code(profile),
                "occupations": ";".join(codes),
                "source": source,
                "source_url": source_url,
                "date": max(interests[code].date for code in codes),
                "status": "draft",
                "verified_by": "",
                "verified_date": "",
            }
        )
    columns = ["major_id", *LETTERS, "holland_code", "occupations", "source", "source_url", "date", "status", "verified_by", "verified_date"]
    with open(out_path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(results)
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m konkur.data.onet")
    parser.add_argument("--interests", required=True, type=Path, help="the O*NET interests SQL file")
    parser.add_argument("--mapping", required=True, type=Path, help="data/major_occupations.csv")
    parser.add_argument("--out", required=True, type=Path, help="where to write data/major_profiles.csv")
    parser.add_argument("--onet-version", help="the O*NET release the file comes from, e.g. 30.2 (recorded as the source)")
    args = parser.parse_args(argv)
    try:
        results = build_profiles(args.mapping, args.interests, args.out, args.onet_version)
    except OnetError as error:
        print(f"Cannot build profiles: {error}", file=sys.stderr)
        return 1
    print(f"Wrote {len(results)} major profiles to {args.out}")
    for row in results:
        print(f"  {row['major_id']:<10}{row['holland_code']}  ({row['occupations'].count(';') + 1} occupations)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
