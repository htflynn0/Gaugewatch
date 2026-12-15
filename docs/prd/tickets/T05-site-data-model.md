# T05: One health record per gauge for every page

- **Milestone:** M1
- **Blocked by:** [T01](T01-split-cli-and-add-site-package.md)
- **Blocks:** [T06](T06-overview-page.md), [T07](T07-gauge-pages.md), [T12](T12-daily-summary.md), [T15](T15-flat-line-rule.md)
- **Touches:** `src/gaugewatch/site/model.py`, `tests/test_site_model.py`

## Goal

Combine stations, the newest snapshot, the freshness and range rules, and the 14-day window into a `GaugeHealth` record per level measure, so pages never call the rules directly.

## Acceptance criteria

- `GaugeHealth` holds station, measure, freshness judgement, range judgement (if any), the hourly series from the window, and a single overall status
- Built only from level measures at stations that aren't suspended or closed, matching the report
- Works with no station list (the overview says so) and with a short window ("insufficient history")
- Headline counts for the overview are computed here, once
- `scripts/check.sh` passes, with 100% coverage of new code
