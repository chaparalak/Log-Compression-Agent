# MVP Agent Spec: Token-Efficient Log Triage

## Goal

Transform large, repetitive logs into a compact, high-signal payload for an LLM to perform incident triage.

## Inputs

- Raw log text file (`--format raw`)
- NDJSON log file (`--format json`)

## Pipeline

1. Parse + normalize events
2. Template mining (Drain3, fallback miner if unavailable)
3. Windowed aggregation (default 5 minutes)
4. Anomaly scoring
5. Payload packing under budget controls (`--max-templates`, `--max-anomalies`)

## Data schema

### Normalized event

- `timestamp` (UTC)
- `service`
- `level`
- `message`
- `raw`
- `fields` (original JSON object when available)

### Template summary

- `template_id`
- `template`
- `count`
- `first_seen`, `last_seen`
- `levels`, `services`
- `exemplars`

### Anomaly

- `template_id`
- `template`
- `reason`
- `score`
- `count`

## LLM prompt contract

Use the payload with this message template:

```text
System: You are an SRE performing incident triage.

User: Analyze this compressed log payload.
Tasks:
1) Rank likely root causes.
2) Identify affected services and blast radius.
3) Propose next 5 diagnostic queries and checks.
4) Mention confidence and unknowns.

Payload:
<JSON HERE>
```

## Success metrics

- Compression: 90%+ token reduction
- Fidelity: top incident pattern remains in payload
- Precision: anomaly list highlights meaningful outliers before high-volume noise

## Operational defaults

- Window size: 5 minutes
- Max templates in payload: 80
- Max anomalies in payload: 40
- Exemplars per template: 2-3
