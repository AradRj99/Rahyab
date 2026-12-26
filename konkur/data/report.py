"""Coverage report: how much of the data is filled in, verified, fresh and trustworthy."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from konkur.data.csv_import import KNOWN_METRICS, MajorRow, MetricRow
from konkur.data.staleness import STALE_AFTER_DAYS, effective_confidence

ALL_METRICS: tuple[str, ...] = tuple(sorted(KNOWN_METRICS))
DEFAULT_MARKETS: tuple[str, ...] = ("iran", "abroad")


@dataclass(frozen=True)
class Coverage:
    total_cells: int
    verified_cells: int
    draft_cells: int
    missing: list[str]
    stale: list[str]
    low_confidence: list[str]

    @property
    def verified_share(self) -> float:
        return self.verified_cells / self.total_cells if self.total_cells else 0.0


def build_report(
    majors: list[MajorRow],
    metrics: list[MetricRow],
    required_metrics: list[str] | tuple[str, ...],
    today: date,
    markets: tuple[str, ...] = DEFAULT_MARKETS,
) -> Coverage:
    """Summarise coverage. A "cell" is one (major, market, metric) combination.

    - missing: cells without any row, plus per-major gaps ("<id> / cutoff_rank" when
      the cutoff rank is empty, "<id> / holland (draft)" when the major row is not verified)
    - stale: verified rows older than STALE_AFTER_DAYS
    - low_confidence: rows whose confidence is low today (after the staleness rule)
    """
    by_key = {(row.major_id, row.market, row.metric): row for row in metrics}
    missing: list[str] = []
    stale: list[str] = []
    low_confidence: list[str] = []
    verified = 0
    draft = 0

    for major in majors:
        if major.cutoff_rank is None:
            missing.append(f"{major.id} / cutoff_rank")
        if major.status != "verified":
            missing.append(f"{major.id} / holland (draft)")
        for market in markets:
            for name in required_metrics:
                label = f"{major.id} / {market} / {name}"
                row = by_key.get((major.id, market, name))
                if row is None:
                    missing.append(label)
                    continue
                if row.status == "verified":
                    verified += 1
                    if (today - date.fromisoformat(row.date)).days > STALE_AFTER_DAYS:
                        stale.append(label)
                else:
                    draft += 1
                if effective_confidence(row.confidence, row.date, today) == "low":
                    low_confidence.append(label)

    return Coverage(
        total_cells=len(majors) * len(markets) * len(required_metrics),
        verified_cells=verified,
        draft_cells=draft,
        missing=sorted(missing),
        stale=sorted(stale),
        low_confidence=sorted(low_confidence),
    )
