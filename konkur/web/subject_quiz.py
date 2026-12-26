"""Subject-affinity quiz: how much does the student like each subject area?

The areas are a subset of the 33 O*NET knowledge areas, chosen because the majors of the math and
engineering track differ clearly on them (the ids are O*NET element ids, so the student's ratings
can be compared directly with each major's knowledge profile). Ratings 0..4 are sent to the API
as 0..1. Like the interest test this is not a validated instrument; it only compares the shape of
the student's liking with what each major's occupations need.
"""
from __future__ import annotations

# (O*NET knowledge element id, Persian label, Persian hint)
SUBJECT_AREAS: list[tuple[str, str, str]] = [
    ("2.C.4.a", "ریاضیات", "جبر، آمار و حل مسئله‌های عددی"),
    ("2.C.4.b", "فیزیک", "انرژی، حرکت، الکتریسیته و نیرو"),
    ("2.C.4.c", "شیمی", "مواد، واکنش‌ها و کار در آزمایشگاه"),
    ("2.C.4.d", "زیست‌شناسی", "بدن و موجودات زنده"),
    ("2.C.3.a", "رایانه و الکترونیک", "برنامه‌نویسی، مدارها و سخت‌افزار"),
    ("2.C.3.b", "مهندسی و فناوری", "طراحی و ساخت سامانه‌ها و فرایندها"),
    ("2.C.3.c", "طراحی", "نقشه، طرح و شکل‌دادن به یک محصول"),
    ("2.C.3.d", "ساختمان و ساخت‌وساز", "سازه‌ها، ساختمان و زیرساخت"),
    ("2.C.3.e", "مکانیک", "ماشین‌ها، موتورها و ابزار"),
    ("2.C.2.a", "تولید و فرایند", "کارخانه، مواد و بهینه‌سازی تولید"),
    ("2.C.1.c", "اقتصاد و حسابداری", "پول، هزینه و تحلیل مالی"),
    ("2.C.1.a", "مدیریت و اداره‌ی کار", "برنامه‌ریزی، سازمان‌دهی و رهبری"),
]
SUBJECT_IDS: list[str] = [area[0] for area in SUBJECT_AREAS]
SCALE = ["اصلاً علاقه ندارم", "کم", "متوسط", "زیاد", "خیلی زیاد"]  # answers 0..4


def validate_subjects(subjects: dict[str, float]) -> None:
    """Ratings must cover exactly the quiz areas, each between 0 and 1. Raises ValueError otherwise."""
    if set(subjects) != set(SUBJECT_IDS):
        missing = [a for a in SUBJECT_IDS if a not in subjects]
        unknown = [a for a in subjects if a not in SUBJECT_IDS]
        raise ValueError(f"subjects must rate exactly the quiz areas (missing: {missing}, unknown: {unknown})")
    if any(not 0 <= value <= 1 for value in subjects.values()):
        raise ValueError("subject ratings must be between 0 and 1")
