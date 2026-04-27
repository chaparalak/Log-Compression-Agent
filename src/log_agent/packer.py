from __future__ import annotations

from datetime import datetime

from .anomalies import Anomaly
from .models import WindowTemplateSummary


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


def _approx_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def build_llm_payload(
    summaries: list[WindowTemplateSummary],
    anomalies: list[Anomaly],
    total_events: int,
    raw_char_count: int,
    unique_templates: int,
    window_minutes: int,
    range_start: datetime | None,
    range_end: datetime | None,
    max_templates: int,
    max_anomalies: int,
    first_error_context: dict | None,
) -> dict:
    top_templates = summaries[:max_templates]
    top_anomalies = anomalies[:max_anomalies]

    templates_json = []
    represented_events = 0
    for s in top_templates:
        represented_events += s.count
        templates_json.append(
            {
                "template_id": s.template_id,
                "template": s.template,
                "count": s.count,
                "first_seen": _iso(s.first_seen),
                "last_seen": _iso(s.last_seen),
                "levels": s.levels,
                "services": s.services,
                "exemplars": s.exemplars[:2],
            }
        )

    anomalies_json = [
        {
            "template_id": a.template_id,
            "template": a.template,
            "reason": a.reason,
            "score": round(a.score, 3),
            "count": a.count,
        }
        for a in top_anomalies
    ]

    prompt_hint = (
        "You are a reliability engineer. Start with first_error_fatal_context when present, then validate "
        "against anomalies and dominant templates. Explain likely causes, confidence, affected services, and "
        "the next checks to run. Keep the answer user-friendly and action-oriented."
    )

    compression_ratio = (represented_events / total_events) if total_events else 0.0
    approx_raw_tokens = max(1, raw_char_count // 4)
    approx_payload_tokens = _approx_tokens(str(templates_json) + str(anomalies_json) + prompt_hint)

    return {
        "meta": {
            "window_minutes": window_minutes,
            "time_range": {"start": _iso(range_start), "end": _iso(range_end)},
            "total_events": total_events,
            "unique_templates": unique_templates,
            "templates_in_payload": len(templates_json),
            "anomalies_in_payload": len(anomalies_json),
            "represented_event_ratio": round(compression_ratio, 4),
            "approx_token_estimate": {
                "raw": approx_raw_tokens,
                "payload": approx_payload_tokens,
                "reduction_ratio": round(
                    (1 - (approx_payload_tokens / approx_raw_tokens)) if approx_raw_tokens else 0.0,
                    4,
                ),
            },
        },
        "anomalies": anomalies_json,
        "templates": templates_json,
        "first_error_fatal_context": first_error_context,
        "drilldown": {
            "top_template_ids": [t["template_id"] for t in templates_json[:10]],
            "top_anomaly_template_ids": [a["template_id"] for a in anomalies_json[:10]],
        },
        "prompt_hint": prompt_hint,
    }
