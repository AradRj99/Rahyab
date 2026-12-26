"""Iran-side income per major, from the Jobvision salary report (see konkur.data.jobvision_pdf).

The report gives, per job category, city group and seniority level, the distribution of salaries people
reported. For each major we take the job categories it leads to (data/major_jobvision.csv, a human
judgement), and for each category the **early-career salary**: the median "received salary" at the start
of the report's reference year at the entry level (specialist / Junior / no seniority), averaged over the
city groups that exist (there are no fresh-graduate figures in the report). A major's income is the mean
over its categories, in million toman per month.

It is a survey report (self-reported, collected by a job site), so the rows are source_type "report",
never above medium confidence, and always "draft" until a person verifies them.

    python -m konkur.data.jobvision --salaries data/jobvision_salaries.csv \
        --mapping data/major_jobvision.csv --metrics data/metrics.csv
"""
from __future__ import annotations

import argparse
import csv
import sys
from dataclasses import dataclass
from pathlib import Path

from konkur.data.csv_import import METRIC_COLUMNS

SOURCE_URL = "https://jobvision.ir/salary-estimation"  # printed on every salary slide of the report
REFERENCE_DATE = "2025-03-21"  # 1 Farvardin 1404: the received salaries are those at the start of 1404
ENTRY_LEVELS = frozenset({"کارشناس", "Junior", "فاقد ارشدیت"})
# Software categories use a Junior / Mid-Level / Senior ladder; most others use specialist / senior specialist /
# manager. The report does not say how many years each rung means (salary roughly triples with experience), so the
# entry rungs of the two ladders are not comparable. Majors that rely on the Junior ladder are therefore low confidence.
NOT_COMPARABLE_LEVELS = frozenset({"Junior"})
SOURCE_PREFIX = "Jobvision"
_PERCENTILES = (10, 25, 50, 75, 90)


class JobvisionError(Exception):
    """A problem with the salary file, the mapping or the metrics file."""


@dataclass(frozen=True)
class SalaryRow:
    page: int
    category: str
    city: str
    level: str
    requested: list[float]
    received: list[float]
    growth_pct: float | None
    variable_pct: float | None
    confidence: str


@dataclass(frozen=True)
class EntrySalary:
    value: float
    pages: list[int]
    confidences: list[str]
    levels: list[str]


@dataclass(frozen=True)
class UpdateSummary:
    added: int
    replaced: int
    kept_verified: int


def _optional_float(text: str) -> float | None:
    return float(text) if text.strip() else None


def load_salaries(path: Path) -> list[SalaryRow]:
    """Read data/jobvision_salaries.csv (written by konkur.data.jobvision_pdf)."""
    rows: list[SalaryRow] = []
    with open(path, newline="", encoding="utf-8-sig") as handle:
        for line in csv.DictReader(handle):
            try:
                rows.append(SalaryRow(
                    page=int(line["page"]), category=line["category"], city=line["city"], level=line["level"],
                    requested=[float(line[f"req_p{p}"]) for p in _PERCENTILES],
                    received=[float(line[f"rec_p{p}"]) for p in _PERCENTILES],
                    growth_pct=_optional_float(line["growth_pct"]), variable_pct=_optional_float(line["variable_pct"]),
                    confidence=line["confidence"],
                ))
            except (KeyError, ValueError) as error:
                raise JobvisionError(f"cannot read salary file {path}: {error!r}") from error
    if not rows:
        raise JobvisionError(f"no salary rows in {path}")
    return rows


def load_category_mapping(path: Path) -> list[tuple[str, str]]:
    """Read data/major_jobvision.csv: (major_id, category) pairs."""
    pairs: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        for name in ("major_id", "category"):
            if name not in (reader.fieldnames or []):
                raise JobvisionError(f"mapping file is missing the column: {name}")
        for number, line in enumerate(reader, start=2):
            major, category = line["major_id"].strip(), line["category"].strip()
            if not major or not category:
                raise JobvisionError(f"row {number}: major_id and category are required")
            if (major, category) in seen:
                raise JobvisionError(f"row {number}: duplicate pair {major} / {category}")
            seen.add((major, category))
            pairs.append((major, category))
    return pairs


def category_entry_salary(category: str, salaries: list[SalaryRow]) -> EntrySalary:
    """Mean of the median received salary over the entry-level slides of a category (all city groups)."""
    slides = [row for row in salaries if row.category == category and row.level in ENTRY_LEVELS]
    if not slides:
        raise JobvisionError(f"no entry-level salary slide for category: {category}")
    return EntrySalary(
        value=sum(row.received[2] for row in slides) / len(slides),
        pages=sorted(row.page for row in slides),
        confidences=[row.confidence for row in slides],
        levels=sorted({row.level for row in slides}),
    )


def _major_confidence(confidences: list[str]) -> str:
    """A survey report is capped at medium; any slide rated only "acceptable", "low" or unknown makes it low."""
    return "medium" if confidences and all(c in ("high", "medium") for c in confidences) else "low"


def build_income_rows(mapping_path: Path, salaries_path: Path) -> list[dict]:
    """One draft metrics row (market iran, metric income) per major in the mapping."""
    salaries = load_salaries(salaries_path)
    known = {row.category for row in salaries}
    pairs = load_category_mapping(mapping_path)
    unknown = sorted({category for _, category in pairs if category not in known})
    if unknown:
        raise JobvisionError("categories not found in the salary file: " + "; ".join(unknown))

    by_major: dict[str, list[str]] = {}
    for major, category in pairs:
        by_major.setdefault(major, []).append(category)

    rows: list[dict] = []
    for major in sorted(by_major):
        results = [category_entry_salary(category, salaries) for category in by_major[major]]
        value = sum(r.value for r in results) / len(results)
        pages = sorted({page for r in results for page in r.pages})
        junior_ladder = any(level in NOT_COMPARABLE_LEVELS for r in results for level in r.levels)
        source = (
            f"{SOURCE_PREFIX} salary report 1405 (survey of over 100000 job-market participants; self-reported): "
            f"median received salary at the start of 1404 in million toman per month, early-career level, mean over the city groups "
            f"and over {len(results)} job categor{'y' if len(results) == 1 else 'ies'}: {'; '.join(by_major[major])}; "
            f"pages {', '.join(f'p.{p}' for p in pages)}"
            + ("; uses the software 'Junior' ladder, not comparable with the specialist levels of other majors" if junior_ladder else "")
        )
        rows.append({
            "major_id": major, "market": "iran", "metric": "income", "value": f"{value:.2f}".rstrip("0").rstrip("."),
            "source_type": "report", "source": source, "source_url": SOURCE_URL, "date": REFERENCE_DATE,
            "confidence": "low" if junior_ladder else _major_confidence([c for r in results for c in r.confidences]),
            "status": "draft", "verified_by": "", "verified_date": "",
        })
    return rows


def update_metrics_file(metrics_path: Path, new_rows: list[dict]) -> UpdateSummary:
    """Put the Jobvision income rows into metrics.csv without touching anything else.

    Draft Jobvision rows for the same cell are replaced (so running it twice changes nothing); a verified
    Jobvision row is never overwritten; a row from another source for the same cell is a conflict (error,
    nothing is written). All other rows are written back exactly as they were.
    """
    existing: list[dict] = []
    if Path(metrics_path).exists():
        with open(metrics_path, newline="", encoding="utf-8-sig") as handle:
            existing = [dict(row) for row in csv.DictReader(handle)]

    def key(row: dict) -> tuple[str, str, str]:
        return (row["major_id"], row["market"], row["metric"])

    existing_by_key = {key(row): row for row in existing}
    conflicts = sorted(
        row["major_id"] for row in new_rows
        if key(row) in existing_by_key and not existing_by_key[key(row)]["source"].startswith(SOURCE_PREFIX)
    )
    if conflicts:
        raise JobvisionError(
            "another source already provides the income of: " + ", ".join(conflicts) + " (nothing was changed)"
        )

    added = replaced = kept_verified = 0
    result = list(existing)
    for row in new_rows:
        old = existing_by_key.get(key(row))
        if old is None:
            result.append(row)
            added += 1
        elif old["status"] == "verified":
            kept_verified += 1
        else:
            result[result.index(old)] = row
            replaced += 1
    with open(metrics_path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=METRIC_COLUMNS)
        writer.writeheader()
        writer.writerows(result)
    return UpdateSummary(added, replaced, kept_verified)


def explain_major(major_id: str, mapping_path: Path, salaries_path: Path, metrics_path: Path | None = None) -> str:
    """A verification sheet for one major: the exact slides behind its income value, to check against the PDF."""
    pairs = load_category_mapping(mapping_path)
    categories = [category for major, category in pairs if major == major_id]
    if not categories:
        raise JobvisionError(f"major {major_id!r} is not in the mapping file")
    salaries = load_salaries(salaries_path)
    lines = [f"Verification sheet for {major_id}  (Jobvision, early-career salary, million toman per month)", ""]
    category_values: list[float] = []
    for category in categories:
        result = category_entry_salary(category, salaries)
        lines.append(f"category: {category}")
        lines.append(f"{'page':>6}  {'received median (p50)':<22}{'confidence':<12}level / city")
        for row in sorted((r for r in salaries if r.category == category and r.level in ENTRY_LEVELS), key=lambda r: r.page):
            lines.append(f"{row.page:>6}  {row.received[2]:<22g}{row.confidence:<12}{row.level} / {row.city}")
        lines.append(f"        mean of these {len(result.pages)} slide(s) = {result.value:.2f}")
        lines.append("")
        category_values.append(result.value)
    value = f"{sum(category_values) / len(category_values):.2f}".rstrip("0").rstrip(".")
    lines.append(f"{major_id} income = mean over {len(categories)} categor{'y' if len(categories) == 1 else 'ies'} = {value}")
    if metrics_path is not None:
        current = None
        if Path(metrics_path).exists():
            with open(metrics_path, newline="", encoding="utf-8-sig") as handle:
                for row in csv.DictReader(handle):
                    if (row["major_id"], row["market"], row["metric"]) == (major_id, "iran", "income") and row["source"].startswith(SOURCE_PREFIX):
                        current = row
        if current is None:
            lines.append("metrics.csv has no Jobvision income row for this major (run the builder first).")
        elif float(current["value"]) == float(value):
            lines.append(f"metrics.csv says {current['value']} (status {current['status']}): MATCHES")
        else:
            lines.append(f"metrics.csv says {current['value']} (status {current['status']}): DIFFERENT, rebuild or fix it")
    lines += [
        "",
        "To verify: for EACH page above, open the PDF at that page and check that",
        "  1. the category, city group and level in the slide header are the ones listed;",
        "  2. the number above the middle tick of the lower bar ('received salary, 1404') equals the median listed;",
        "  3. the unit is million toman per month and the year is 1404;",
        "  4. the confidence label in the header is the one listed.",
        "Then redo the means with a calculator and compare with the value above. If everything matches, set",
        "status=verified, verified_by and verified_date (YYYY-MM-DD) on that row in data/metrics.csv.",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m konkur.data.jobvision")
    parser.add_argument("--salaries", required=True, type=Path, help="data/jobvision_salaries.csv")
    parser.add_argument("--mapping", required=True, type=Path, help="data/major_jobvision.csv")
    parser.add_argument("--metrics", type=Path, help="data/metrics.csv (updated in place; with --explain only read)")
    parser.add_argument("--explain", metavar="MAJOR", help="print a verification sheet for one major and exit (writes nothing)")
    args = parser.parse_args(argv)
    if args.explain is None and args.metrics is None:
        parser.error("--metrics is required unless --explain is used")
    try:
        if args.explain is not None:
            print(explain_major(args.explain, args.mapping, args.salaries, args.metrics))
            return 0
        rows = build_income_rows(args.mapping, args.salaries)
        summary = update_metrics_file(args.metrics, rows)
    except (JobvisionError, FileNotFoundError) as error:
        print(f"Cannot build the Iran income rows: {error}", file=sys.stderr)
        return 1
    print(f"income (iran) from Jobvision: {summary.added} added, {summary.replaced} replaced, "
          f"{summary.kept_verified} verified rows kept, for {len(rows)} majors -> {args.metrics}")
    for row in rows:
        print(f"  {row['major_id']:<10}{row['value']:>8} million toman/month  ({row['confidence']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
