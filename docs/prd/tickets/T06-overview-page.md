# T06: Overview page: headline, map and flagged lists

- **Milestone:** M1
- **Blocked by:** [T02](T02-design-system.md), [T04](T04-svg-map.md), [T05](T05-site-data-model.md)
- **Blocks:** [T09](T09-progressive-javascript.md), [T14](T14-history-on-the-site.md)
- **Touches:** `src/gaugewatch/site/pages/overview.py`, `tests/test_site_overview.py`

## Goal

The landing page: one headline sentence with the key number, the map, short explanatory text, and lists of gauges flagged as silent and far outside their record.

## Acceptance criteria

- Headline wording follows the PRD's careful-wording rule, with a visible note that accuracy isn't measured yet
- Lists are tables with station, river, rule, evidence and a link to the gauge page; longest silent or furthest out first
- Shows when the data was collected, and says plainly if it's older than 2 hours
- Builds and passes the HTML checks with an empty flag list
- `scripts/check.sh` passes, with 100% coverage of new code
