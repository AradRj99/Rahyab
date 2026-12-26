"""Shared fixtures for the web tests.

make_db builds a small SQLite file with SYNTHETIC test data (never real data).
Pass dicts to override the defaults of a major or a metric row.
"""
import pytest

from konkur.data.schema import connect, init_db

MAJOR_DEFAULTS = {
    "id": "ce",
    "name_fa": "مهندسی کامپیوتر",
    "holland_code": "IRC",
    "holland_source": "test",
    "cutoff_rank": 1000,
    "cutoff_source": "test",
    "cutoff_date": "2025-08-01",
    "status": "verified",
    "verified_by": "tester",
    "verified_date": "2026-10-01",
}

METRIC_DEFAULTS = {
    "major_id": "ce",
    "market": "iran",
    "metric": "income",
    "value": 5.0,
    "source_type": "official",
    "source": "Test Source",
    "source_url": "http://example.com",
    "date": "2026-06-01",
    "confidence": "medium",
    "status": "verified",
    "verified_by": "tester",
    "verified_date": "2026-10-01",
}

OCCUPATION_DEFAULTS = {
    "major_id": "ce",
    "soc_code": "15-1252.00",
    "title_en": "Software Developers",
    "title_fa": "توسعه‌دهنده‌ی نرم‌افزار",
    "source": "Test Source",
    "source_url": "http://example.com",
    "status": "verified",
    "verified_by": "tester",
    "verified_date": "2026-10-01",
}

ADMISSION_DEFAULTS = {
    "major_id": "ce",
    "university_fa": "دانشگاه آزمایشی",
    "cutoff_rank": 1000,
    "source_type": "official",
    "source": "Test Source",
    "source_url": "http://example.com",
    "date": "2026-06-01",
    "confidence": "medium",
    "status": "verified",
    "verified_by": "tester",
    "verified_date": "2026-10-01",
}

PROFILE_DEFAULTS = {
    "major_id": "ce", "r": 0.35, "i": 0.90, "a": 0.24, "s": 0.14, "e": 0.20, "c": 0.76,
    "occupations": "15-1252.00", "source": "Test Source", "source_url": "http://example.com",
    "date": "2026-02-01", "status": "verified", "verified_by": "tester", "verified_date": "2026-10-01",
}

_PROFILE_SQL = (
    "INSERT INTO interest_profiles(major_id, r, i, a, s, e, c, occupations, source, source_url, date, status, "
    "verified_by, verified_date) VALUES (:major_id, :r, :i, :a, :s, :e, :c, :occupations, :source, :source_url, "
    ":date, :status, :verified_by, :verified_date)"
)

KNOWLEDGE_DEFAULTS = {
    "major_id": "ce", "element_id": "2.C.4.a", "element_name": "Mathematics", "value": 0.7, "occupations": "15-1252.00",
    "source": "Test Source", "source_url": "http://example.com", "date": "2026-08-01", "status": "verified",
    "verified_by": "tester", "verified_date": "2026-10-01",
}

_KNOWLEDGE_SQL = (
    "INSERT INTO knowledge_profiles(major_id, element_id, element_name, value, occupations, source, source_url, "
    "date, status, verified_by, verified_date) VALUES (:major_id, :element_id, :element_name, :value, :occupations, "
    ":source, :source_url, :date, :status, :verified_by, :verified_date)"
)

_OCCUPATION_SQL = (
    "INSERT INTO occupations(major_id, soc_code, title_en, title_fa, source, source_url, status, "
    "verified_by, verified_date) VALUES (:major_id, :soc_code, :title_en, :title_fa, :source, "
    ":source_url, :status, :verified_by, :verified_date)"
)
_ADMISSION_SQL = (
    "INSERT INTO admissions(major_id, university_fa, cutoff_rank, source_type, source, source_url, date, "
    "confidence, status, verified_by, verified_date) VALUES (:major_id, :university_fa, :cutoff_rank, "
    ":source_type, :source, :source_url, :date, :confidence, :status, :verified_by, :verified_date)"
)

_MAJOR_SQL = (
    "INSERT INTO majors(id, name_fa, holland_code, holland_source, cutoff_rank, cutoff_source, "
    "cutoff_date, status, verified_by, verified_date) VALUES "
    "(:id, :name_fa, :holland_code, :holland_source, :cutoff_rank, :cutoff_source, "
    ":cutoff_date, :status, :verified_by, :verified_date)"
)
_METRIC_SQL = (
    "INSERT INTO metrics(major_id, market, metric, value, source_type, source, source_url, date, "
    "confidence, status, verified_by, verified_date) VALUES "
    "(:major_id, :market, :metric, :value, :source_type, :source, :source_url, :date, "
    ":confidence, :status, :verified_by, :verified_date)"
)


@pytest.fixture
def make_db(tmp_path):
    counter = {"n": 0}

    def factory(majors=(), metrics=(), occupations=(), admissions=(), profiles=(), knowledge=()):
        counter["n"] += 1
        path = tmp_path / f"test{counter['n']}.db"
        conn = connect(path)
        init_db(conn)
        with conn:
            for major in majors:
                conn.execute(_MAJOR_SQL, {**MAJOR_DEFAULTS, **major})
            for metric in metrics:
                conn.execute(_METRIC_SQL, {**METRIC_DEFAULTS, **metric})
            for occupation in occupations:
                conn.execute(_OCCUPATION_SQL, {**OCCUPATION_DEFAULTS, **occupation})
            for admission in admissions:
                conn.execute(_ADMISSION_SQL, {**ADMISSION_DEFAULTS, **admission})
            for profile in profiles:
                conn.execute(_PROFILE_SQL, {**PROFILE_DEFAULTS, **profile})
            for item in knowledge:
                conn.execute(_KNOWLEDGE_SQL, {**KNOWLEDGE_DEFAULTS, **item})
        conn.close()
        return path

    return factory
