# Log Compression Agent

Compress large logs into a token-efficient JSON payload, then ask incident questions directly (CLI or GUI).

This project is designed for workflows where raw logs are too large/noisy for LLM context windows.

## Features

- Parses both raw text logs and NDJSON logs.
- Clusters repeated lines into templates (Drain3 + fallback miner).
- Aggregates templates by time window.
- Detects anomalies (error-heavy, rare, and spike patterns).
- Produces compact payloads for LLM ingestion.
- Answers operator questions like:
  - `what went wrong?`
  - `what time did the first error occur?`
  - `which service is most impacted?`
  - `what should I check next?`
- Includes both CLI and desktop GUI.

## Project Layout

- `src/log_agent/cli.py`: command-line interface
- `src/log_agent/gui.py`: desktop GUI (`tkinter`)
- `src/log_agent/pipeline.py`: shared processing pipeline
- `src/log_agent/qa.py`: local question answering over compressed payload
- `sample.log`, `sample_user.log`: example input files

## Installation

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Optional editable install:

```bash
pip install -e .
```

## CLI Usage

Basic compression:

```bash
python -m log_agent.cli --input sample.log --format raw --output llm_payload.json
```

Ask a question while processing:

```bash
python -m log_agent.cli --input sample.log --format raw --question "what went wrong?" --output llm_payload.json
```

Broader question examples:

```bash
python -m log_agent.cli --input sample_user.log --format raw --question "what time did the first error occur?"
python -m log_agent.cli --input sample_user.log --format raw --question "which service is most impacted?"
python -m log_agent.cli --input sample_user.log --format raw --question "what should I check next?"
```

JSON log input example:

```bash
python -m log_agent.cli --input app.ndjson --format json --message-field message --timestamp-field timestamp --level-field level --service-field service
```

## GUI Usage

Run desktop app:

```bash
python -m log_agent.gui
```

Or, after editable install:

```bash
log-agent-gui
```

In the GUI:

- Choose input and output files.
- Select `raw` or `json` format.
- For JSON logs, set field mappings.
- Enter a question in the **Ask** section.
- Click **Run Compression**.

## Supported Raw Log Shape

The raw parser supports timestamps like:

- `2026-04-22 14:10:01 ERROR checkout-service ...`
- `2026-04-22T14:10:01Z ERROR checkout-service ...`

It also attempts to infer service names from tokens like `checkout-service`.

## Output JSON Contract

Generated payload includes:

- `meta`: counts, ranges, approximate token stats
- `anomalies`: ranked anomaly records
- `templates`: compact template summaries + exemplars
- `drilldown`: top IDs for follow-up retrieval
- `prompt_hint`: suggested LLM instruction
- `qa` (optional): `question` and generated `answer`

## Notes

- If raw logs have no parseable timestamp, current ingestion time is used.
- Drain3 improves clustering quality but fallback miner works without it.
- This QA is heuristic and local; treat answers as triage guidance, not final RCA.
