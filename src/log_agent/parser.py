from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from dateutil import parser as date_parser

from .models import Event


LEVELS = {"TRACE", "DEBUG", "INFO", "WARN", "WARNING", "ERROR", "FATAL"}


def _coerce_ts(value: str | None, *, default_now: bool = True) -> datetime | None:
    if not value:
        return datetime.now(timezone.utc) if default_now else None
    try:
        dt = date_parser.parse(value)
    except (ValueError, TypeError):
        return datetime.now(timezone.utc) if default_now else None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def parse_json_logs(
    path: Path,
    message_field: str,
    timestamp_field: str,
    level_field: str,
    service_field: str,
) -> Iterator[Event]:
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue

            message = str(obj.get(message_field, "")).strip()
            if not message:
                continue

            timestamp = _coerce_ts(str(obj.get(timestamp_field, "")))
            if timestamp is None:
                timestamp = datetime.now(timezone.utc)
            level = str(obj.get(level_field, "INFO")).upper()
            service = str(obj.get(service_field, "unknown"))

            yield Event(
                timestamp=timestamp,
                service=service,
                level=level,
                message=message,
                raw=line,
                fields=obj,
            )


def parse_raw_logs(path: Path, default_service: str = "unknown") -> Iterator[Event]:
    with path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            original = line.rstrip("\n")
            if not original.strip():
                continue

            parts = original.split()
            timestamp = datetime.now(timezone.utc)
            level = "INFO"
            msg = original
            service = default_service
            consumed = 0

            if len(parts) >= 2:
                ts2 = _coerce_ts(f"{parts[0]} {parts[1]}", default_now=False)
                if ts2 is not None:
                    timestamp = ts2
                    consumed = 2

            if consumed == 0 and parts:
                ts1 = _coerce_ts(parts[0], default_now=False)
                if ts1 is not None:
                    timestamp = ts1
                    consumed = 1

            if consumed > 0:
                if len(parts) > consumed and parts[consumed].upper() in LEVELS:
                    level = parts[consumed].upper()
                    consumed += 1
                msg = " ".join(parts[consumed:]).strip()

            if not msg:
                msg = original

            msg_parts = msg.split(maxsplit=1)
            if msg_parts:
                token = msg_parts[0].strip().lower()
                if token.endswith("-service") or token.endswith("_service"):
                    service = msg_parts[0]

            yield Event(
                timestamp=timestamp,
                service=service,
                level=level,
                message=msg,
                raw=original,
                fields={},
            )
