# T14: Show history on the site

- **Milestone:** M2
- **Blocked by:** [T13](T13-change-tracking.md), [T06](T06-overview-page.md), [T07](T07-gauge-pages.md), [T10](T10-deploy-site-hourly.md)
- **Blocks:** nothing
- **Touches:** `src/gaugewatch/site/pages/`, `src/gaugewatch/site/model.py`, `.github/workflows/collect.yml`

## Goal

Bring the history to readers: "new today" and "resolved" on the overview, and "unhealthy for N days" with a start date on gauge pages.

## Acceptance criteria

- The hourly build fetches `data` read-only (shallow clone) and passes the summaries folder to `build-site`
- Overview gains a "changes since yesterday" section; gauge pages show when the problem started
- Without history (new repo or failed fetch) the site still builds and says so
- `scripts/check.sh` passes, with 100% coverage of new code
