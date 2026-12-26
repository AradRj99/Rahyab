"""Extract the salary tables of the Jobvision salary report from its PDF.

The report (a PowerPoint export) has one slide per job category x city group x seniority level, with
the distribution of salaries (10th/25th/50th/75th/90th percentile, million toman per month) twice:
"received salary" (self-reported, at the start of the previous year) and "requested salary" (expected
for the current year), plus the median expected raise and the share of variable pay.

The slides are laid out at fixed positions, and the PDF text order is scrambled (right-to-left),
so numbers are read by POSITION on the page. Only pages that yield all ten percentiles in
increasing order are written; every row keeps its page number so it can be checked against the PDF.

    python -m konkur.data.jobvision_pdf --pdf report.pdf --out data/jobvision_salaries.csv

Needs pdfplumber (pip install pdfplumber) only for this extraction step.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

PERCENTILES = (10, 25, 50, 75, 90)
# x position (points) of the percentile labels on the slide template (960 x 540)
ANCHORS = {10: 345, 25: 459, 50: 573, 75: 690, 90: 806}
_CTRL = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]")
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_PERSIAN = re.compile(r"[\u0600-\u06FF\uFB50-\uFDFF\uFE70-\uFEFF]")
_TRAILING_NUMBER = re.compile(r"(\d+(?:\.\d+)?)$")
COLUMNS = (
    ["page", "category", "city", "level"]
    + [f"req_p{p}" for p in PERCENTILES]
    + [f"rec_p{p}" for p in PERCENTILES]
    + ["growth_pct", "variable_pct", "confidence"]
)

# The export damaged some Persian letters and reversed some mixed Persian/Latin titles; these are the
# titles as they come out of the extraction, mapped to the real titles (checked against the table of contents).
CLEAN_NAMES: dict[str, str] = {
    ')HSE( تسیز طیحم و ینمیا حتشادهب': 'بهداشت، ایمنی و محیط زیست (HSE)',
    'بازاریابی- سطو کارشناسی و مدیریتی': 'بازاریابی - سطوح کارشناسی و مدیریتی',
    'فروش - سطو کارشناسی و مدیریتی': 'فروش - سطوح کارشناسی و مدیریتی',
    'بازرگانی / تجار': 'بازرگانی / تجارت',
    'etc.) (Django, Python': 'Python (Django, etc.)',
    'etc.) (Laravel, PHP': 'PHP (Laravel, etc.)',
    'JS Vue': 'Vue JS',
    'JavaScript / CSS / HTML': 'HTML / CSS / JavaScript',
    'Android – Programming Mobile': 'Mobile Programming – Android',
    'etc.) Native, React (Xamarin, Programming Mobile Platform Cross': 'Cross Platform Mobile Programming (Xamarin, React Native, etc.)',
    'Lead / ینف ریدم Tech': 'مدیر فنی / Tech Lead',
    'etc.) PostgreSQL, Oracle, Server, (SQL Database': 'Database (SQL Server, Oracle, PostgreSQL, etc.)',
    'etc.) Nopcommerce, Woocommerce, Joomla, (Wordpress, CMS': 'CMS (Wordpress, Joomla, Woocommerce, Nopcommerce, etc.)',
    'خدما و پشتیبانی مشتریان': 'خدمات و پشتیبانی مشتریان',
    'خرید / تدارکا': 'خرید / تدارکات',
    'زیست شناسی ح علوم زیستی و آزمایشگاهی': 'زیست شناسی، علوم زیستی و آزمایشگاهی',
    'SRE( سپاود / )DevOps': 'دواپس (DevOps / SRE)',
    ')Security( هکبش تینما': 'امنیت شبکه (Security)',
    'Desk / ینف ینابیتشپ Help': 'پشتیبانی فنی / Help Desk',
    ')UI/UX( یربراک هبرجت و طبار یحارا': 'طراحی رابط و تجربه کاربری (UI/UX)',
    'اراحی و نقشه کشی صنعتی': 'طراحی و نقشه کشی صنعتی',
    'اراحی گرافیک': 'طراحی گرافیک',
    'اراحی لباس / اراحی اال و جواهر': 'طراحی لباس / طراحی طلا و جواهر',
    'مهندسی صنایع / مدیریت تولیدح پروژه و عملیا': 'مهندسی صنایع / مدیریت تولید، پروژه و عملیات',
    'MedRep / یملع هدنیامن': 'نماینده علمی / MedRep',
}


def latin_digits(text: str) -> str:
    return text.translate(_DIGITS).replace("٫", ".").replace("٬", ",")


def clean_name(text: str) -> str:
    """Normalize spaces (the report uses zero-width non-joiners between words) and apply CLEAN_NAMES."""
    name = re.sub(r"\s+", " ", text.replace("\u200c", " ")).strip()
    return CLEAN_NAMES.get(name, name)


def fix_word(text: str) -> str:
    """Words come out of the PDF in visual order: reverse purely-Persian words back to logical order."""
    word = _CTRL.sub("", text)
    return word[::-1] if _PERSIAN.search(word) and not re.search(r"[A-Za-z]", word) else word


def number(text: str) -> float | None:
    """The number at the end of a word, or None. Values are sometimes glued to the (reversed) word
    'million', e.g. 'نویلیم25', and percent signs may stand before or after the digits."""
    cleaned = latin_digits(_CTRL.sub("", text)).replace("٪", "").replace("%", "")
    match = _TRAILING_NUMBER.search(cleaned)
    return float(match.group(1)) if match else None


def row_values(words: list[dict], y_low: float, y_high: float) -> dict[int, float]:
    """Percentile -> value for the numbers in a horizontal band, assigned by the nearest axis label."""
    found: dict[int, float] = {}
    for word in words:
        if not (y_low <= word["top"] <= y_high and 320 <= word["x0"] <= 860):
            continue
        value = number(word["text"])
        if value is None:
            continue
        nearest = min(ANCHORS, key=lambda p: abs(ANCHORS[p] - word["x0"]))
        if abs(ANCHORS[nearest] - word["x0"]) <= 40 and nearest not in found:
            found[nearest] = value
    return found


def confidence_from_text(text: str) -> str:
    """The slide's own confidence rating: high / medium / acceptable / low (or 'unknown').

    Jobvision uses four labels: بالا (high), متوسط (medium), قابل قبول (acceptable) and پایین (low). The text layer
    damages some letters, so the 'acceptable' label comes out as 'اب بول'.
    """
    if "بالا" in text or "باال" in text:
        return "high"
    if "متوسط" in text:
        return "medium"
    if "قبول" in text or "بول" in text:
        return "acceptable"
    if "پایین" in text or "پایی" in text:
        return "low"
    return "unknown"


def parse_page(page) -> dict | None:
    """Parse one slide (a pdfplumber page); None if it is not a complete salary slide."""
    words = page.extract_words()
    header = [w for w in words if w["top"] < 115]

    def join(selected: list[dict]) -> str:
        return " ".join(fix_word(w["text"]) for w in sorted(selected, key=lambda w: -w["x0"]))

    category = clean_name(join([w for w in header if w["x0"] >= 490]))
    city = clean_name(join([w for w in header if 340 <= w["x0"] < 490]))
    level = clean_name(join([w for w in header if 150 <= w["x0"] < 340]))
    confidence = confidence_from_text(join([w for w in header if w["x0"] < 150]))
    requested = row_values(words, 195, 222)
    received = row_values(words, 258, 284)
    if not (category and city and level and len(requested) == 5 and len(received) == 5):
        return None
    req = [requested[p] for p in PERCENTILES]
    rec = [received[p] for p in PERCENTILES]
    if req != sorted(req) or rec != sorted(rec):
        return None
    left = [w for w in words if w["x0"] < 330]
    growth = next((number(w["text"]) for w in left if 270 <= w["top"] <= 300 and "٪" in w["text"] and number(w["text"]) is not None), None)
    variable = next((number(w["text"]) for w in left if 385 <= w["top"] <= 415 and "٪" in w["text"] and number(w["text"]) is not None), None)
    return {"category": category, "city": city, "level": level, "requested": req, "received": rec,
            "growth_pct": growth, "variable_pct": variable, "confidence": confidence}


def extract(pdf_path: Path) -> tuple[list[dict], int]:
    """All salary slides of the PDF, and the number of pages that were not salary slides."""
    try:
        import pdfplumber
    except ImportError as error:  # pragma: no cover - depends on the environment
        raise SystemExit("pdfplumber is needed for this step: python -m pip install pdfplumber") from error
    rows: list[dict] = []
    skipped = 0
    with pdfplumber.open(pdf_path) as pdf:
        for number_, page in enumerate(pdf.pages, start=1):
            parsed = parse_page(page)
            if parsed is None:
                skipped += 1
            else:
                rows.append({"page": number_, **parsed})
    return rows, skipped


def write_csv(rows: list[dict], path: Path) -> None:
    with open(path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        for row in rows:
            flat = {"page": row["page"], "category": row["category"], "city": row["city"], "level": row["level"],
                    "growth_pct": "" if row["growth_pct"] is None else f"{row['growth_pct']:g}",
                    "variable_pct": "" if row["variable_pct"] is None else f"{row['variable_pct']:g}",
                    "confidence": row["confidence"]}
            for p, value in zip(PERCENTILES, row["requested"]):
                flat[f"req_p{p}"] = f"{value:g}"
            for p, value in zip(PERCENTILES, row["received"]):
                flat[f"rec_p{p}"] = f"{value:g}"
            writer.writerow(flat)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m konkur.data.jobvision_pdf")
    parser.add_argument("--pdf", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    rows, skipped = extract(args.pdf)
    write_csv(rows, args.out)
    categories = len({row["category"] for row in rows})
    print(f"Wrote {len(rows)} salary slides ({categories} categories) to {args.out}; {skipped} other pages skipped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
