from __future__ import annotations

from collections import defaultdict
from datetime import datetime


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _fmt_pct(value: float) -> str:
    return f"{round(value * 100, 1)}%"


def _top_services(templates: list[dict], limit: int = 3) -> list[str]:
    totals: dict[str, int] = defaultdict(int)
    for t in templates:
        for service, count in t.get("services", {}).items():
            totals[service] += int(count)
    ranked = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)
    return [name for name, _ in ranked[:limit]]


def _find_error_heavy_templates(templates: list[dict], limit: int = 3) -> list[dict]:
    scored = []
    for t in templates:
        levels = t.get("levels", {})
        total = sum(int(v) for v in levels.values()) or 1
        err = int(levels.get("ERROR", 0)) + int(levels.get("FATAL", 0))
        ratio = err / total
        if err > 0:
            scored.append((ratio, err, t))
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [item[2] for item in scored[:limit]]


def _total_service_counts(templates: list[dict]) -> dict[str, int]:
    totals: dict[str, int] = defaultdict(int)
    for t in templates:
        for service, count in t.get("services", {}).items():
            totals[str(service)] += int(count)
    return dict(totals)


def _earliest_error_template(templates: list[dict]) -> dict | None:
    best: tuple[datetime, dict] | None = None
    for t in templates:
        levels = t.get("levels", {})
        err = int(levels.get("ERROR", 0)) + int(levels.get("FATAL", 0))
        if err <= 0:
            continue
        seen = _parse_iso(t.get("first_seen"))
        if seen is None:
            continue
        if best is None or seen < best[0]:
            best = (seen, t)
    return best[1] if best else None


def _next_checks() -> str:
    return (
        "check first occurrence timestamps for the top pattern; "
        "filter logs by trace/request ids from exemplar lines; "
        "correlate with deploys or dependency latency in the same window"
    )


def _first_error_context(payload: dict) -> dict | None:
    context = payload.get("first_error_fatal_context")
    return context if isinstance(context, dict) else None


def _format_first_error_block(payload: dict) -> list[str]:
    context = _first_error_context(payload)
    if context is None:
        return ["First failure signal: none found in raw line scan."]

    line_number = context.get("line_number", "unknown")
    keyword = context.get("keyword", "ERROR/FATAL")
    line = str(context.get("line", "")).strip() or "(empty line)"
    window = context.get("window", {}) if isinstance(context.get("window"), dict) else {}
    before = window.get("before_lines", 0)
    after = window.get("after_lines", 0)
    return [
        f"First failure signal: {keyword} at line {line_number}.",
        f"Context sent to LLM: {before} lines before, {after} lines after.",
        f"Trigger line: {line}",
    ]


def _answer_what_went_wrong(payload: dict) -> str:
    anomalies = payload.get("anomalies", [])
    templates = payload.get("templates", [])
    services = _top_services(templates)
    service_text = ", ".join(services) if services else "unknown"
    context_block = _format_first_error_block(payload)

    if anomalies:
        by_template: dict[str, dict] = {}
        for item in anomalies:
            tid = str(item.get("template_id", ""))
            existing = by_template.get(tid)
            if existing is None or float(item.get("score", 0.0)) > float(existing.get("score", 0.0)):
                by_template[tid] = item

        ranked = sorted(by_template.values(), key=lambda x: float(x.get("score", 0.0)), reverse=True)
        top = ranked[:3]
        lines = ["Incident triage (quick read):", "", "Likely causes:"]
        for i, item in enumerate(top, start=1):
            template = str(item.get("template", "unknown pattern"))
            reason = str(item.get("reason", "anomaly"))
            count = int(item.get("count", 0))
            lines.append(f"{i}. {reason} - '{template}' (count={count})")

        lines.append("")
        lines.append("First failure context:")
        lines.extend(f"- {line}" for line in context_block)
        lines.append("")
        lines.append(f"Affected services (estimated): {service_text}.")
        lines.append("Recommended next steps:")
        lines.append(f"- {_next_checks()}.")
        return "\n".join(lines)

    error_heavy = _find_error_heavy_templates(templates)
    if error_heavy:
        t = error_heavy[0]
        levels = t.get("levels", {})
        total = sum(int(v) for v in levels.values()) or 1
        err = int(levels.get("ERROR", 0)) + int(levels.get("FATAL", 0))
        ratio = err / total
        return (
            "Incident triage (quick read):\n"
            "No explicit anomalies were flagged, but one error-heavy pattern stands out.\n"
            f"- Pattern: '{t.get('template', 'unknown pattern')}'\n"
            f"- Error ratio: {err}/{total} ({_fmt_pct(ratio)})\n"
            f"- Affected services (estimated): {service_text}\n"
            + "\n".join(f"- {line}" for line in context_block)
        )

    total_events = payload.get("meta", {}).get("total_events", 0)
    return (
        f"I do not see a clear failure signal in this payload (events={total_events}).\n"
        "It looks mostly normal from template frequency and error ratio."
    )


def answer_question(payload: dict, question: str) -> str:
    q = (question or "").strip().lower()
    templates = payload.get("templates", [])

    if any(k in q for k in ["what went wrong", "root cause", "incident"]):
        return _answer_what_went_wrong(payload)

    if "first error" in q or "earliest error" in q or ("when" in q and "error" in q):
        first = _earliest_error_template(templates)
        context = _first_error_context(payload)
        if first is None and context is None:
            return "I could not find ERROR/FATAL signals in this payload or raw line scan."

        lines = ["First failure details:"]
        if first is not None:
            lines.append(f"- Earliest timestamp in compressed data: {first.get('first_seen', 'unknown time')}")
            lines.append(f"- Pattern: '{first.get('template', 'unknown pattern')}'")
        if context is not None:
            lines.extend(f"- {line}" for line in _format_first_error_block(payload))
        lines.append("- Next step: correlate this time window with deploys, upstream dependency errors, and request IDs.")
        return "\n".join(lines)

    if "affected service" in q or "which service" in q or "impacted service" in q:
        counts = _total_service_counts(templates)
        if not counts:
            return "I could not determine impacted services from this payload."
        ranked = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)
        top = ranked[:5]
        lines = ["Most impacted services by log volume:"]
        for idx, (service, count) in enumerate(top, start=1):
            lines.append(f"{idx}. {service} (events={count})")
        return "\n".join(lines)

    if "next" in q and ("check" in q or "step" in q):
        return "Recommended next checks: " + _next_checks() + "."

    return (
        "I can answer questions like:\n"
        "- what went wrong?\n"
        "- what time did the first error occur?\n"
        "- which service is most impacted?\n"
        "- what should I check next?"
    )
