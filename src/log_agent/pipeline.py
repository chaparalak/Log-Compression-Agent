from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .anomalies import find_anomalies
from .packer import build_llm_payload
from .parser import parse_json_logs, parse_raw_logs
from .summarize import flatten_summaries, summarize_by_window, total_window_range
from .templating import TemplateExtractor


FormatType = Literal["raw", "json"]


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
    )

    return PipelineResult(
        payload=payload,
        event_count=len(events),
        template_count=len(merged),
        anomaly_count=len(anomalies),
    )
