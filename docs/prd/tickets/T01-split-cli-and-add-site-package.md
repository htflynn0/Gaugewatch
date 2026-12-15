# T01: Split the CLI into command modules and add the site package

- **Milestone:** M1
- **Blocked by:** nothing
- **Blocks:** [T02](T02-design-system.md), [T03](T03-svg-line-chart.md), [T04](T04-svg-map.md), [T05](T05-site-data-model.md), [T10](T10-deploy-site-hourly.md)
- **Touches:** `src/gaugewatch/cli.py`, `src/gaugewatch/commands/`, `src/gaugewatch/site/`, `tests/test_cli.py`, `tests/test_site_build.py`

## Goal

Make later tickets parallel: each command in its own module, and a `gaugewatch.site` package with a `build-site` command that writes a placeholder `index.html`.

## Acceptance criteria

- `collect` and `report` move to `commands/collect.py` and `commands/report.py`, with behaviour and output unchanged (existing tests pass unchanged or with import paths updated only)
- `gaugewatch build-site --snapshots DIR --output DIR` writes `index.html` with the OGL attribution, from the newest snapshot, without network access
- `site/build.py` exposes one function that later tickets register pages with, so page tickets add files rather than edit shared ones
- 100% coverage kept
- `scripts/check.sh` passes, with 100% coverage of new code
