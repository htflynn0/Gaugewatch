# T12: Daily per-gauge summary on the data branch

- **Milestone:** M2
- **Blocked by:** [T05](T05-site-data-model.md)
- **Blocks:** [T13](T13-change-tracking.md)
- **Touches:** `src/gaugewatch/summary.py`, `src/gaugewatch/commands/summarise.py`, `.github/workflows/collect.yml`, `tests/test_summary.py`

## Goal

Once a day, record every judged gauge's state for each rule as `summaries/YYYY-MM-DD.csv.gz` on `data`, kept forever.

## Acceptance criteria

- One row per (measure, rule): state, latest value, last reading time, plus the run time in the file
- Byte-identical output for identical input (sorted rows, fixed gzip time)
- The daily publish job commits it alongside the report
- A reader function loads any day's summary back, reporting bad rows rather than failing
- `scripts/check.sh` passes, with 100% coverage of new code
