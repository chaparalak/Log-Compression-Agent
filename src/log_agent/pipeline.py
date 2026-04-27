from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Literal

from .anomalies import find_anomalies
from .packer import build_llm_payload
from .parser import parse_json_logs, parse_raw_logs
from .summarize import flatten_summaries, summarize_by_window, total_window_range
from .templating import TemplateExtractor


FormatType = Literal["raw", "json"]
ERROR_FATAL_PATTERN = re.compile(r"\b(error|fatal)\b", re.IGNORECASE)


def _extract_first_error_fatal_context(
    input_path: Path,
    before_lines: int,
    after_lines: int,
) -> dict | None:
    lines = input_path.read_text(encoding="utf-8", errors="replace").splitlines()
    for idx, line in enumerate(lines):
        match = ERROR_FATAL_PATTERN.search(line)
        if match is None:
            continue

        start = max(0, idx - before_lines)
        end = min(len(lines), idx + after_lines + 1)
        excerpt = []
        for i in range(start, end):
            marker = ">>" if i == idx else "  "
            excerpt.append(f"{marker} {i + 1}: {lines[i]}")

        return {
            "line_number": idx + 1,
            "keyword": match.group(1).upper(),
            "line": line,
            "window": {
                "before_lines": before_lines,
                "after_lines": after_lines,
                "start_line": start + 1,
                "end_line": end,
            },
            "excerpt": excerpt,
        }

    return None


@dataclass(slots=True)
class PipelineOptions:
    input_path: Path
    format: FormatType = "raw"
    message_field: str = "message"
    timestamp_field: str = "timestamp"
    level_field: str = "level"
    service_field: str = "service"
    default_service: str = "unknown"
    window_minutes: int = 5
    max_templates: int = 80
    max_anomalies: int = 40
    error_context_before: int = 25
    error_context_after: int = 50


@dataclass(slots=True)
class PipelineResult:
    payload: dict
    event_count: int
    template_count: int
    anomaly_count: int


def run_pipeline(options: PipelineOptions) -> PipelineResult:
    if not options.input_path.exists():
        raise FileNotFoundError(f"Input file not found: {options.input_path}")

    if options.format == "json":
        events = list(
            parse_json_logs(
                path=options.input_path,
                message_field=options.message_field,
                timestamp_field=options.timestamp_field,
                level_field=options.level_field,
                service_field=options.service_field,
            )
        )
    else:
        events = list(parse_raw_logs(path=options.input_path, default_service=options.default_service))

    extractor = TemplateExtractor()
    template_events = list(extractor.process(events))

    windows = summarize_by_window(
        template_events,
        window_minutes=options.window_minutes,
        exemplars_per_template=3,
    )
    merged = flatten_summaries(windows)
    anomalies = find_anomalies(merged)
    range_start, range_end = total_window_range(windows, options.window_minutes)
    first_error_context = _extract_first_error_fatal_context(
        input_path=options.input_path,
        before_lines=max(0, options.error_context_before),
        after_lines=max(0, options.error_context_after),
    )

    payload = build_llm_payload(
        summaries=merged,
        anomalies=anomalies,
        total_events=len(events),
        raw_char_count=sum(len(e.raw) for e in events),
        unique_templates=len({s.template_id for s in merged}),
        window_minutes=options.window_minutes,
        range_start=range_start,
        range_end=range_end,
        max_templates=options.max_templates,
        max_anomalies=options.max_anomalies,
        first_error_context=first_error_context,
    )

    return PipelineResult(
        payload=payload,
        event_count=len(events),
        template_count=len(merged),
        anomaly_count=len(anomalies),
    )
