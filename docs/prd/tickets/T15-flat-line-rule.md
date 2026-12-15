# T15: Flat-line rule

- **Milestone:** M3
- **Blocked by:** [T05](T05-site-data-model.md)
- **Blocks:** nothing
- **Touches:** `src/gaugewatch/rules.py`, `src/gaugewatch/site/model.py`, `docs/research/`, `tests/test_rules.py`

## Goal

Flag a gauge whose value hasn't changed across N hourly samples, with N chosen from several days of real window data.

## Acceptance criteria

- A short research note: how long values stay exactly constant on gauges that look healthy, and the N chosen
- The rule ignores gauges already stale (their value repeats because nothing new arrives)
- Shown on the overview, map and gauge pages like the other rules
- `scripts/check.sh` passes, with 100% coverage of new code

## Notes

Starts once the window holds several days; by M3 it will.
