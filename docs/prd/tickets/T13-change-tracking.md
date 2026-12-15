# T13: New, ongoing and resolved problems

- **Milestone:** M2
- **Blocked by:** [T12](T12-daily-summary.md)
- **Blocks:** [T14](T14-history-on-the-site.md)
- **Touches:** `src/gaugewatch/history.py`, `tests/test_history.py`

## Goal

Compare consecutive daily summaries to classify each problem as new, ongoing or resolved, and count days unhealthy.

## Acceptance criteria

- New: flagged today, not yesterday. Resolved: flagged yesterday, not today. Days unhealthy: consecutive flagged days up to today
- Handles a missing day (a failed run) by saying the count is uncertain rather than resetting it
- Reads summaries from a folder, so the workflow can supply a shallow clone of `data`
- `scripts/check.sh` passes, with 100% coverage of new code
