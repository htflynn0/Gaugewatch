# T21: Judge each measure type by its own rules

- **Milestone:** M4
- **Blocked by:** [T20](T20-research-other-measure-types.md)
- **Blocks:** [T22](T22-groundwater-rules.md), [T23](T23-rainfall-rules.md), [T24](T24-flow-rules.md)
- **Touches:** `src/gaugewatch/models.py`, `src/gaugewatch/parse.py`, `src/gaugewatch/client.py`, `src/gaugewatch/collect.py`, `src/gaugewatch/stations.py`, `src/gaugewatch/site/model.py`, `src/gaugewatch/report.py`, `tests/`

## Goal

Classify every measure as river level, groundwater, rainfall or flow, so each type is judged only by its own rules,
and stop judging groundwater boreholes as river gauges.

## Acceptance criteria

- A measure type derived from `parameter` and `qualifier`: `Groundwater` is groundwater even when filed under `flow`
- The station refresh also fetches rainfall and flow stations (two more calls, at the same daily cadence)
- River-level rules judge only river-level measures; groundwater drops out of them, and the report and site say so
- Measures that can't be judged (wrong or missing unit, unexpected `valueType`) are listed with the reason, like
  broken records today, never silently skipped
- Fixtures recorded from the live API for each type
- `scripts/check.sh` passes, with 100% coverage of new code

## Notes

This changes the data model, so the shape of the measure type needs htflynn0's agreement (and perhaps an ADR) before
it's built. Evidence: [groundwater research](../../research/2026-12-16-groundwater-measures.md) (61% of boreholes are
"late" under the river rule only because they upload once or twice a day).
