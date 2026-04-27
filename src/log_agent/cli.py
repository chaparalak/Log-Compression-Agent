from __future__ import annotations

import argparse
import json
from pathlib import Path

from .pipeline import PipelineOptions, run_pipeline
from .qa import answer_question


def _args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Token-efficient log compression agent")
    p.add_argument("--input", required=True, help="Path to log file")
    p.add_argument("--format", choices=["raw", "json"], default="raw")

    p.add_argument("--message-field", default="message")
    p.add_argument("--timestamp-field", default="timestamp")
    p.add_argument("--level-field", default="level")
    p.add_argument("--service-field", default="service")
    p.add_argument("--default-service", default="unknown")

    p.add_argument("--window-minutes", type=int, default=5)
    p.add_argument("--max-templates", type=int, default=80)
    p.add_argument("--max-anomalies", type=int, default=40)
    p.add_argument("--error-context-before", type=int, default=25)
    p.add_argument("--error-context-after", type=int, default=50)
    p.add_argument("--question", default="", help="Question to ask about the compressed logs")
    p.add_argument("--output", default="llm_payload.json")
    return p.parse_args()


def main() -> None:
    args = _args()
    in_path = Path(args.input)
    result = run_pipeline(
        PipelineOptions(
            input_path=in_path,
            format=args.format,
            message_field=args.message_field,
            timestamp_field=args.timestamp_field,
            level_field=args.level_field,
            service_field=args.service_field,
            default_service=args.default_service,
            window_minutes=args.window_minutes,
            max_templates=args.max_templates,
            max_anomalies=args.max_anomalies,
            error_context_before=args.error_context_before,
            error_context_after=args.error_context_after,
        )
    )

    payload = result.payload
    if args.question.strip():
        payload["qa"] = {
            "question": args.question.strip(),
            "answer": answer_question(payload, args.question),
        }

    out_path = Path(args.output)
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print(f"events={result.event_count} templates={result.template_count} anomalies={result.anomaly_count}")
    print(f"payload={out_path.resolve()}")
    if args.question.strip():
        print("\nquestion:")
        print(args.question.strip())
        print("\nanswer:")
        print(payload["qa"]["answer"])


if __name__ == "__main__":
    main()
