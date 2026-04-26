from __future__ import annotations

from dataclasses import dataclass
from statistics import mean, pstdev

from .models import WindowTemplateSummary


@dataclass(slots=True)
class Anomaly:
    template_id: str
    template: str
    reason: str
    score: float
    count: int


def _error_ratio(levels: dict[str, int]) -> float:
    total = sum(levels.values()) or 1
    err = levels.get("ERROR", 0) + levels.get("FATAL", 0)
    return err / total


def find_anomalies(
    summaries: list[WindowTemplateSummary],
    min_count: int = 3,
) -> list[Anomaly]:
    if not summaries:
        return []

    counts = [s.count for s in summaries]
    mu = mean(counts)
    sigma = pstdev(counts) or 1.0

    anomalies: list[Anomaly] = []
    total_events = sum(counts)

    for s in summaries:
        rarity = s.count / (total_events or 1)
        z = (s.count - mu) / sigma
        e_ratio = _error_ratio(s.levels)

        if s.count <= min_count and e_ratio > 0:
            anomalies.append(
                Anomaly(
                    template_id=s.template_id,
                    template=s.template,
                    reason="rare_error_template",
                    score=1.0 + e_ratio,
                    count=s.count,
                )
            )

        if e_ratio >= 0.8 and s.count >= min_count:
            anomalies.append(
                Anomaly(
                    template_id=s.template_id,
                    template=s.template,
                    reason="high_error_ratio",
                    score=1.5 + e_ratio,
                    count=s.count,
                )
            )

        if z >= 2.0 and s.count >= min_count:
            anomalies.append(
                Anomaly(
                    template_id=s.template_id,
                    template=s.template,
                    reason="count_spike",
                    score=1.0 + z,
                    count=s.count,
                )
            )

        if rarity < 0.001 and s.count >= min_count and e_ratio > 0.2:
            anomalies.append(
                Anomaly(
                    template_id=s.template_id,
                    template=s.template,
                    reason="rare_but_error_heavy",
                    score=1.0 + (1.0 - rarity) + e_ratio,
                    count=s.count,
                )
            )

    anomalies.sort(key=lambda a: a.score, reverse=True)

    dedup: dict[tuple[str, str], Anomaly] = {}
    for a in anomalies:
        key = (a.template_id, a.reason)
        if key not in dedup:
            dedup[key] = a
    return list(dedup.values())
