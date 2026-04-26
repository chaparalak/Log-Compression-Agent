from __future__ import annotations

import re
from hashlib import sha1
from typing import Iterable, Iterator

from .models import Event, TemplateEvent

try:
    from drain3 import TemplateMiner  # type: ignore
    from drain3.template_miner_config import TemplateMinerConfig  # type: ignore

    HAS_DRAIN3 = True
except Exception:
    HAS_DRAIN3 = False


FALLBACK_PATTERNS = [
    (re.compile(r"\b\d+\b"), "<NUM>"),
    (re.compile(r"\b[0-9a-f]{8,}\b", flags=re.IGNORECASE), "<HEX>"),
    (re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b"), "<IP>"),
    (re.compile(r"\b[a-f0-9]{8}-[a-f0-9-]{27,}\b", flags=re.IGNORECASE), "<UUID>"),
]


def _fallback_template(message: str) -> str:
    template = message
    for pattern, token in FALLBACK_PATTERNS:
        template = pattern.sub(token, template)
    return template


def _id(text: str) -> str:
    return sha1(text.encode("utf-8")).hexdigest()[:12]


class TemplateExtractor:
    def __init__(self) -> None:
        self._miner = None
        if HAS_DRAIN3:
            cfg = TemplateMinerConfig()
            cfg.profiling_enabled = False
            self._miner = TemplateMiner(config=cfg)

    def process(self, events: Iterable[Event]) -> Iterator[TemplateEvent]:
        for event in events:
            if self._miner is None:
                template = _fallback_template(event.message)
                template_id = _id(template)
                yield TemplateEvent(template_id=template_id, template=template, event=event)
                continue

            result = self._miner.add_log_message(event.message)
            cluster = result.get("cluster")
            if cluster is None:
                template = _fallback_template(event.message)
                template_id = _id(template)
            else:
                template = cluster.get_template()
                template_id = str(cluster.cluster_id)

            yield TemplateEvent(template_id=template_id, template=template, event=event)
