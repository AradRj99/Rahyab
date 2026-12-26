"""Knowledge profiles of majors, built from the O*NET "knowledge" table.

For every occupation O*NET rates how important each of 33 knowledge areas (Mathematics, Physics,
Chemistry, Computers and Electronics, ...) is, on a scale of 1 to 5 (scale "IM"). A major's profile
is the mean importance over the occupations it leads to, rescaled to 0..1. Rows O*NET itself flags
as unreliable (recommend_suppress = 'Y') are ignored. Same mapping file as the interest profiles
(data/major_occupations.csv). Reads the SQL files distributed by O*NET; nothing is scraped.

    python -m konkur.data.onet_knowledge --knowledge .../22_knowledge.sql \
        --reference .../01_content_model_reference.sql --mapping data/major_occupations.csv \
        --out data/major_knowledge.csv --onet-version 31.0
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from konkur.data.onet import OnetError, load_mapping

_ROW = re.compile(
    r"VALUES \('([^']+)', '([^']+)', '(IM|LV)', ([\d.]+), (?:[\d.]+|NULL), (?:[\d.]+|NULL), "
    r"(?:[\d.]+|NULL), (?:[\d.]+|NULL), (NULL|'[YN]'), (?:NULL|'[YN]'), '(\d{4}-\d{2}-\d{2})', '([^']*)'\)"
)
_NAME_ROW = re.compile(r"VALUES \('([^']+)', '((?:[^']|'')*)', ")
KNOWLEDGE_SOURCE = (
    "O*NET knowledge (scale IM importance 1-5 rescaled to 0-1; mean over the mapped occupations; "
    "rows flagged recommend_suppress are ignored); O*NET database download, licence CC BY 4.0"
)
DEFAULT_SOURCE_URL = "https://www.onetcenter.org/database.html"
COLUMNS = ["major_id", "element_id", "element_name", "value", "occupations", "source", "source_url", "date",
           "status", "verified_by", "verified_date"]


@dataclass(frozen=True)
class KnowledgeRatings:
    soc_code: str
    values: dict[str, float]  # element id -> importance rescaled to 0..1 (reliable rows only)
    date: str


def _natural_key(element_id: str) -> list:
    return [int(part) if part.isdigit() else part for part in element_id.split(".")]


def load_element_names(path: Path) -> dict[str, str]:
    """element id -> name, from the O*NET content model reference SQL file."""
    names: dict[str, str] = {}
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            match = _NAME_ROW.search(line)
            if match:
                names[match.group(1)] = match.group(2).replace("''", "'")
    if not names:
        raise OnetError(f"no element names found in {path}: is it the content model reference SQL file?")
    return names


def load_knowledge(path: Path) -> dict[str, KnowledgeRatings]:
    """Importance (scale IM) of each knowledge area per occupation, rescaled to 0..1."""
    values: dict[str, dict[str, float]] = {}
    dates: dict[str, str] = {}
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            match = _ROW.search(line)
            if not match:
                continue
            code, element, scale, value, suppress, date, _source = match.groups()
            if scale != "IM" or suppress == "'Y'":
                continue
            values.setdefault(code, {})[element] = (float(value) - 1) / 4
            dates[code] = max(dates.get(code, date), date)
    if not values:
        raise OnetError(f"no knowledge rows found in {path}: is it the O*NET knowledge SQL file?")
    return {code: KnowledgeRatings(code, values[code], dates[code]) for code in values}


def knowledge_profile(soc_codes: list[str], ratings: dict[str, KnowledgeRatings], areas: list[str]) -> dict[str, float]:
    """Mean importance (0..1) of each area over the occupations that have a reliable rating for it."""
    unknown = [code for code in soc_codes if code not in ratings]
    if unknown:
        raise OnetError("occupation codes not found in the O*NET knowledge file: " + ", ".join(unknown))
    profile: dict[str, float] = {}
    for area in areas:
        found = [ratings[code].values[area] for code in soc_codes if area in ratings[code].values]
        if not found:
            raise OnetError(f"no reliable knowledge rating for area {area} in occupations {', '.join(soc_codes)}")
        profile[area] = sum(found) / len(found)
    return profile


def source_for_version(version: str | None) -> tuple[str, str]:
    if not version:
        return KNOWLEDGE_SOURCE, DEFAULT_SOURCE_URL
    return (
        KNOWLEDGE_SOURCE.replace("O*NET knowledge", f"O*NET {version} knowledge", 1),
        f"https://www.onetcenter.org/dictionary/{version}/mysql/",
    )


def build_knowledge_profiles(mapping_path: Path, knowledge_path: Path, reference_path: Path, out_path: Path,
                             version: str | None = None) -> list[dict]:
    """Write one row per (major, knowledge area). Every row is "draft" until a person verifies it."""
    names = load_element_names(reference_path)
    ratings = load_knowledge(knowledge_path)
    areas = sorted({area for r in ratings.values() for area in r.values}, key=_natural_key)
    source, source_url = source_for_version(version)

    by_major: dict[str, list[str]] = {}
    for row in load_mapping(mapping_path):
        by_major.setdefault(row.major_id, []).append(row.soc_code)

    results: list[dict] = []
    for major_id in sorted(by_major):
        codes = sorted(by_major[major_id])
        profile = knowledge_profile(codes, ratings, areas)
        date = max(ratings[code].date for code in codes)
        for area in areas:
            results.append(
                {"major_id": major_id, "element_id": area, "element_name": names.get(area, area),
                 "value": f"{profile[area]:.3f}", "occupations": ";".join(codes), "source": source,
                 "source_url": source_url, "date": date, "status": "draft", "verified_by": "", "verified_date": ""}
            )
    with open(out_path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(results)
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m konkur.data.onet_knowledge")
    parser.add_argument("--knowledge", required=True, type=Path, help="the O*NET knowledge SQL file (22_knowledge.sql)")
    parser.add_argument("--reference", required=True, type=Path, help="the content model reference SQL file (01_content_model_reference.sql)")
    parser.add_argument("--mapping", required=True, type=Path, help="data/major_occupations.csv")
    parser.add_argument("--out", required=True, type=Path, help="where to write data/major_knowledge.csv")
    parser.add_argument("--onet-version", help="the O*NET release, e.g. 31.0 (recorded as the source)")
    args = parser.parse_args(argv)
    try:
        results = build_knowledge_profiles(args.mapping, args.knowledge, args.reference, args.out, args.onet_version)
    except OnetError as error:
        print(f"Cannot build knowledge profiles: {error}", file=sys.stderr)
        return 1
    majors = len({row["major_id"] for row in results})
    print(f"Wrote {len(results)} rows ({majors} majors) to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
