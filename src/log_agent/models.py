from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(slots=True)
class Event:
    timestamp: datetime
    service: str
    level: str
    message: str
    raw: str
    fields: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class TemplateEvent:
    template_id: str
    template: str
    event: Event


@dataclass(slots=True)
class WindowTemplateSummary:
    template_id: str
    template: str
    count: int
    first_seen: datetime
    last_seen: datetime
    levels: dict[str, int]
    services: dict[str, int]
    exemplars: list[str]
