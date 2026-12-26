"""SYNTHETIC demo data, only for trying the site while no real data exists.

Every source starts with DEMO_PREFIX and every confidence is "low", and the app
labels every response with demo=true. The numbers are invented: they must never
be shown to a student as if they were real. University names are generic on purpose
("Sample University A"...) so no real university is attached to invented numbers.
build_demo_db refuses to touch an existing file, so it can never overwrite the real database.

The values are designed with realistic TRADE-OFFS (a major that pays well is hard and
saturated, a secure one pays less, ...) so that different priorities lead to different winners.
"""
from __future__ import annotations

from pathlib import Path

from konkur.data.schema import connect, init_db

DEMO_PREFIX = "DEMO:"
_SOURCE = f"{DEMO_PREFIX} داده‌ی ساختگی برای آزمایش"
_JOB_SOURCE = f"{DEMO_PREFIX} نگاشت نمونه‌ی رشته به شغل (تأییدنشده)"
_PROFILE_SOURCE = f"{DEMO_PREFIX} پروفایل رغبت از داده‌ی O*NET با نگاشت تأییدنشده"
_PROFILE_URL = "https://www.onetcenter.org/database.html"
_KNOWLEDGE_SOURCE = f"{DEMO_PREFIX} دانش موردنیاز از داده‌ی O*NET با نگاشت تأییدنشده"
_DATE = "2026-01-01"

# id, Persian name, Holland code, rank needed for the EASIEST university offering the major
_MAJORS = [
    ("ce", "مهندسی کامپیوتر", "IRC", 6000),
    ("ee", "مهندسی برق", "IRC", 9000),
    ("me", "مهندسی مکانیک", "RIC", 14000),
    ("civil", "مهندسی عمران", "RIE", 22000),
    ("arch", "معماری", "AIR", 12000),
    ("math", "ریاضیات و کاربردها", "IAC", 18000),
    ("stats", "آمار", "ICR", 24000),
    ("chem", "مهندسی شیمی", "IRC", 16000),
    ("urban", "شهرسازی", "AES", 26000),
    ("ie", "مهندسی صنایع", "ECI", 15000),
]

# Invented values, in the same order as _MAJORS.
_VALUES = {
    "iran": {
        "income":       [40, 34, 28, 24, 22, 20, 30, 32, 21, 31],
        "unemployment": [11, 9, 8, 12, 15, 13, 10, 7, 14, 9],
        "demand":       [85, 70, 60, 45, 40, 35, 55, 50, 38, 62],
        "job_security": [60, 70, 72, 78, 50, 55, 58, 80, 66, 68],
        "difficulty":   [85, 82, 75, 62, 58, 90, 78, 72, 55, 68],
        "duration":     [4, 4, 4, 4, 5, 4, 4, 4, 4, 4],
        "migration":    [90, 78, 55, 40, 50, 88, 80, 45, 35, 60],
    },
    "abroad": {
        "income":       [110, 98, 90, 82, 70, 85, 105, 92, 68, 95],
        "unemployment": [3.5, 3.0, 3.2, 3.8, 5.0, 3.0, 2.8, 3.4, 4.2, 3.1],
        "demand":       [10, 5, 4, 6, 3, 11, 12, 3, 4, 8],
        "job_security": [72, 78, 80, 74, 58, 70, 72, 82, 62, 76],
        "difficulty":   [85, 82, 75, 62, 58, 90, 78, 72, 55, 68],
        "duration":     [4, 4, 4, 4, 5, 4, 4, 4, 4, 4],
        "migration":    [90, 78, 55, 40, 50, 88, 80, 45, 35, 60],
    },
}

# major id -> [(soc code, English title, Persian title)]
_JOBS = {
    "ce": [("15-1252.00", "Software Developers", "توسعه‌دهنده‌ی نرم‌افزار"),
           ("17-2061.00", "Computer Hardware Engineers", "مهندس سخت‌افزار رایانه"),
           ("15-1212.00", "Information Security Analysts", "تحلیلگر امنیت اطلاعات")],
    "ee": [("17-2071.00", "Electrical Engineers", "مهندس برق"),
           ("17-2072.00", "Electronics Engineers, Except Computer", "مهندس الکترونیک"),
           ("17-2061.00", "Computer Hardware Engineers", "مهندس سخت‌افزار رایانه")],
    "me": [("17-2141.00", "Mechanical Engineers", "مهندس مکانیک"),
           ("17-2011.00", "Aerospace Engineers", "مهندس هوافضا"),
           ("17-2112.00", "Industrial Engineers", "مهندس صنایع")],
    "civil": [("17-2051.00", "Civil Engineers", "مهندس عمران"),
              ("11-9021.00", "Construction Managers", "مدیر پروژه‌ی ساختمانی"),
              ("17-1022.00", "Surveyors", "نقشه‌بردار")],
    "arch": [("17-1011.00", "Architects, Except Landscape and Naval", "معمار"),
             ("17-1012.00", "Landscape Architects", "معمار منظر"),
             ("19-3051.00", "Urban and Regional Planners", "برنامه‌ریز شهری و منطقه‌ای")],
    "math": [("15-2021.00", "Mathematicians", "ریاضی‌دان"),
             ("15-2051.00", "Data Scientists", "دانشمند داده"),
             ("15-2031.00", "Operations Research Analysts", "تحلیلگر تحقیق در عملیات")],
    "stats": [("15-2041.00", "Statisticians", "آمارشناس"),
              ("15-2051.00", "Data Scientists", "دانشمند داده"),
              ("15-2011.00", "Actuaries", "محاسب بیمه‌ای (اکچوئر)")],
    "chem": [("17-2041.00", "Chemical Engineers", "مهندس شیمی"),
             ("17-2131.00", "Materials Engineers", "مهندس مواد"),
             ("17-2171.00", "Petroleum Engineers", "مهندس نفت")],
    "urban": [("19-3051.00", "Urban and Regional Planners", "برنامه‌ریز شهری و منطقه‌ای"),
              ("17-1012.00", "Landscape Architects", "معمار منظر"),
              ("17-1011.00", "Architects, Except Landscape and Naval", "معمار")],
    "ie": [("17-2112.00", "Industrial Engineers", "مهندس صنایع"),
           ("13-1081.00", "Logisticians", "کارشناس لجستیک"),
           ("13-1111.00", "Management Analysts", "تحلیلگر مدیریت")],
}

# Interest profiles taken from the real O*NET 30.2 data (data/major_profiles.csv); the mapping is unverified.
_PROFILES = {
    "ce": (0.538, 0.762, 0.158, 0.163, 0.246, 0.755, "15-1212.00;15-1241.00;15-1252.00;17-2061.00"),
    "ee": (0.831, 0.768, 0.166, 0.118, 0.169, 0.638, "17-2061.00;17-2071.00;17-2072.00"),
    "me": (0.778, 0.738, 0.183, 0.059, 0.229, 0.644, "17-2011.00;17-2112.00;17-2141.00;17-2199.05"),
    "civil": (0.730, 0.632, 0.166, 0.162, 0.393, 0.637, "11-9021.00;17-1022.00;17-2051.00;17-2081.00"),
    "arch": (0.587, 0.607, 0.493, 0.291, 0.487, 0.506, "17-1011.00;17-1012.00;19-3051.00"),
    "math": (0.211, 0.862, 0.215, 0.172, 0.220, 0.770, "15-2011.00;15-2021.00;15-2031.00;15-2051.00"),
    "stats": (0.166, 0.845, 0.154, 0.162, 0.250, 0.811, "15-2011.00;15-2031.00;15-2041.00;15-2051.00"),
    "chem": (0.791, 0.849, 0.159, 0.073, 0.195, 0.585, "17-2041.00;17-2081.00;17-2131.00;19-2031.00"),
    "urban": (0.611, 0.694, 0.482, 0.290, 0.411, 0.491, "17-1011.00;17-1012.00;19-3051.00;19-3092.00"),
    "ie": (0.257, 0.541, 0.078, 0.243, 0.642, 0.766, "13-1081.00;13-1082.00;13-1111.00;17-2112.00"),
}

# Knowledge importance (0..1) of the quiz areas, from the real O*NET 31.0 data (data/major_knowledge.csv); mapping unverified.
_KNOWLEDGE_AREAS = {'2.C.4.a': 'Mathematics', '2.C.4.b': 'Physics', '2.C.4.c': 'Chemistry', '2.C.4.d': 'Biology', '2.C.3.a': 'Computers and Electronics', '2.C.3.b': 'Engineering and Technology', '2.C.3.c': 'Design', '2.C.3.d': 'Building and Construction', '2.C.3.e': 'Mechanical', '2.C.2.a': 'Production and Processing', '2.C.1.c': 'Economics and Accounting', '2.C.1.a': 'Administration and Management'}
_KNOWLEDGE = {
    "ce": (0.602, 0.232, 0.122, 0.046, 0.906, 0.709, 0.527, 0.084, 0.194, 0.377, 0.285, 0.465),
    "ee": (0.742, 0.598, 0.316, 0.076, 0.911, 0.929, 0.799, 0.221, 0.455, 0.492, 0.263, 0.444),
    "me": (0.738, 0.616, 0.352, 0.121, 0.652, 0.889, 0.845, 0.366, 0.801, 0.775, 0.304, 0.485),
    "civil": (0.824, 0.548, 0.390, 0.290, 0.631, 0.864, 0.795, 0.798, 0.491, 0.448, 0.532, 0.676),
    "arch": (0.533, 0.313, 0.218, 0.353, 0.584, 0.552, 0.783, 0.672, 0.308, 0.218, 0.391, 0.616),
    "math": (0.933, 0.247, 0.084, 0.091, 0.705, 0.452, 0.300, 0.052, 0.100, 0.284, 0.395, 0.376),
    "stats": (0.922, 0.166, 0.089, 0.133, 0.748, 0.416, 0.279, 0.052, 0.087, 0.325, 0.422, 0.423),
    "chem": (0.769, 0.687, 0.836, 0.352, 0.600, 0.839, 0.631, 0.369, 0.518, 0.623, 0.364, 0.512),
    "urban": (0.525, 0.304, 0.223, 0.370, 0.610, 0.497, 0.679, 0.532, 0.253, 0.199, 0.359, 0.565),
    "ie": (0.616, 0.211, 0.184, 0.105, 0.622, 0.463, 0.438, 0.229, 0.339, 0.531, 0.497, 0.722),
}

# generic university names and how selective each is (fraction of the major's easiest cutoff)
_UNIVERSITIES = [("دانشگاه نمونه‌ی الف", 0.12), ("دانشگاه نمونه‌ی ب", 0.30), ("دانشگاه نمونه‌ی ج", 0.55),
                 ("دانشگاه نمونه‌ی د", 0.80), ("دانشگاه نمونه‌ی ه", 1.00)]


def build_demo_db(path: str | Path) -> None:
    """Create a new database file filled with clearly marked synthetic data."""
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"{path} already exists; the demo builder never overwrites an existing file")

    conn = connect(path)
    try:
        init_db(conn)
        with conn:
            for major_id, name, holland, easiest in _MAJORS:
                conn.execute(
                    "INSERT INTO majors(id, name_fa, holland_code, holland_source, cutoff_rank, cutoff_source, "
                    "cutoff_date, status, verified_by, verified_date) VALUES (?, ?, ?, ?, ?, ?, ?, 'verified', 'demo', ?)",
                    (major_id, name, holland, _SOURCE, easiest, _SOURCE, _DATE, _DATE),
                )
            for market, metrics in _VALUES.items():
                for metric, values in metrics.items():
                    for (major_id, *_rest), value in zip(_MAJORS, values):
                        conn.execute(
                            "INSERT INTO metrics(major_id, market, metric, value, source_type, source, source_url, "
                            "date, confidence, status, verified_by, verified_date) "
                            "VALUES (?, ?, ?, ?, 'estimate', ?, NULL, ?, 'low', 'verified', 'demo', ?)",
                            (major_id, market, metric, float(value), _SOURCE, _DATE, _DATE),
                        )
            for major_id, jobs in _JOBS.items():
                for soc, title_en, title_fa in jobs:
                    conn.execute(
                        "INSERT INTO occupations(major_id, soc_code, title_en, title_fa, source, source_url, status, "
                        "verified_by, verified_date) VALUES (?, ?, ?, ?, ?, NULL, 'verified', 'demo', ?)",
                        (major_id, soc, title_en, title_fa, _JOB_SOURCE, _DATE),
                    )
            for major_id, (r, i, a, s, e, c, occupations) in _PROFILES.items():
                conn.execute(
                    "INSERT INTO interest_profiles(major_id, r, i, a, s, e, c, occupations, source, source_url, date, "
                    "status, verified_by, verified_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'verified', 'demo', ?)",
                    (major_id, r, i, a, s, e, c, occupations, _PROFILE_SOURCE, _PROFILE_URL, _DATE, _DATE),
                )
            area_ids = list(_KNOWLEDGE_AREAS)
            for major_id, values in _KNOWLEDGE.items():
                for area_id, value in zip(area_ids, values):
                    conn.execute(
                        "INSERT INTO knowledge_profiles(major_id, element_id, element_name, value, occupations, source, "
                        "source_url, date, status, verified_by, verified_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'verified', 'demo', ?)",
                        (major_id, area_id, _KNOWLEDGE_AREAS[area_id], float(value), "see interest profile mapping",
                         _KNOWLEDGE_SOURCE, _PROFILE_URL, _DATE, _DATE),
                    )
            for major_id, _name, _holland, easiest in _MAJORS:
                for university, fraction in _UNIVERSITIES:
                    conn.execute(
                        "INSERT INTO admissions(major_id, university_fa, cutoff_rank, source_type, source, source_url, "
                        "date, confidence, status, verified_by, verified_date) "
                        "VALUES (?, ?, ?, 'estimate', ?, NULL, ?, 'low', 'verified', 'demo', ?)",
                        (major_id, university, round(easiest * fraction), _SOURCE, _DATE, _DATE),
                    )
    finally:
        conn.close()
