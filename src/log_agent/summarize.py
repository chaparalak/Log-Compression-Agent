from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Iterable

from .models import TemplateEvent, WindowTemplateSummary


def _floor_window(ts: datetime, minutes: int) -> datetime:
    ts = ts.astimezone(timezone.utc)
    floored_minute = ts.minute - (ts.minute % minutes)
    return ts.replace(minute=floored_minute, second=0, microsecond=0)


def summarize_by_window(
    template_events: Iterable[TemplateEvent],
    window_minutes: int,
    exemplars_per_template: int = 2,
) -> dict[datetime, list[WindowTemplateSummary]]:
    grouped: dict[datetime, dict[str, dict]] = defaultdict(dict)

    for te in template_events:
        window_start = _floor_window(te.event.timestamp, window_minutes)
        slot = grouped[window_start]
        record = slot.get(te.template_id)
        if record is None:
            record = {
                "template_id": te.template_id,
                "template": te.template,
                "count": 0,
                "first_seen": te.event.timestamp,
                "last_seen": te.event.timestamp,
                "levels": Counter(),
                "services": Counter(),
                "exemplars": [],
            }
            slot[te.template_id] = record

        record["count"] += 1
        record["first_seen"] = min(record["first_seen"], te.event.timestamp)
        record["last_seen"] = max(record["last_seen"], te.event.timestamp)
        record["levels"][te.event.level] += 1
        record["services"][te.event.service] += 1
        if len(record["exemplars"]) < exemplars_per_template:
            record["exemplars"].append(te.event.raw)

    result: dict[datetime, list[WindowTemplateSummary]] = {}
    for window_start, slot in grouped.items():
        summaries = [
            WindowTemplateSummary(
                template_id=r["template_id"],
                template=r["template"],
                count=r["count"],
                first_seen=r["first_seen"],
                last_seen=r["last_seen"],
                levels=dict(r["levels"]),
                services=dict(r["services"]),
                exemplars=r["exemplars"],
            )
            for r in slot.values()
        ]
        summaries.sort(key=lambda x: x.count, reverse=True)
        result[window_start] = summaries

    return dict(sorted(result.items(), key=lambda kv: kv[0]))


def flatten_summaries(
    windows: dict[datetime, list[WindowTemplateSummary]],
) -> list[WindowTemplateSummary]:
    merged: dict[str, WindowTemplateSummary] = {}
    for summaries in windows.values():
        for s in summaries:
            existing = merged.get(s.template_id)
            if existing is None:
                merged[s.template_id] = WindowTemplateSummary(
                    template_id=s.template_id,
                    template=s.template,
                    count=s.count,
                    first_seen=s.first_seen,
                    last_seen=s.last_seen,
                    levels=dict(s.levels),
                    services=dict(s.services),
                    exemplars=list(s.exemplars),
                )
                continue

            existing.count += s.count
            existing.first_seen = min(existing.first_seen, s.first_seen)
            existing.last_seen = max(existing.last_seen, s.last_seen)
            for k, v in s.levels.items():
                existing.levels[k] = existing.levels.get(k, 0) + v
            for k, v in s.services.items():
                existing.services[k] = existing.services.get(k, 0) + v
            remaining = 3 - len(existing.exemplars)
            if remaining > 0:
                existing.exemplars.extend(s.exemplars[:remaining])

    out = list(merged.values())
    out.sort(key=lambda x: x.count, reverse=True)
    return out


def total_window_range(
    windows: dict[datetime, list[WindowTemplateSummary]], window_minutes: int
) -> tuple[datetime | None, datetime | None]:
    if not windows:
        return None, None
    starts = list(windows.keys())
    start = starts[0]
    end = starts[-1] + timedelta(minutes=window_minutes)
    return start, end
