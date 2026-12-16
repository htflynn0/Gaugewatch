# Gaugewatch

Gaugewatch audits the sensors behind England's river-level data. It reads the Environment Agency's open
flood-monitoring API, flags gauges that look broken - stale, flat-lined or out of range - with the evidence for each
flag, and publishes a static health report. How well it detects real faults is measured against hand-labelled
stations, not just claimed.

**Status: early.** Gaugewatch collects data every hour and flags **stale** gauges (no reading for 48 hours, or
"late" after 6) and readings **far outside their range on record** (beyond it by more than half the range). It also
lists stations whose EA record is itself inconsistent. Flat-line checks, and measuring accuracy against labelled
stations, are next.

## How it runs

```mermaid
flowchart LR
    API["EA flood-monitoring API"] -- "readings?latest, hourly" --> C["collect"]
    API -- "station list, daily" --> C
    C --> W[("14-day window<br>Actions cache")]
    W --> R["report, daily"]
    R --> D["data branch"]
    W --> S["build-site, hourly"]
    S --> P["GitHub Pages"]
```

- **Every hour** the [Collect workflow](.github/workflows/collect.yml) makes one `readings?latest` request (and,
  once a day, one station-list request) and adds a small snapshot to a 14-day window kept in the Actions cache.
  [ADR-0001](docs/adr/0001-collect-hourly-and-keep-a-rolling-window.md) explains why.
- **Every day at 06:53 UTC** it writes the report and a summary, and commits them to the
  [`data` branch](https://github.com/htflynn0/gaugewatch/tree/data): `README.md` is the latest report,
  `reports/` keeps one per day, and `summaries/` keeps each day's state of every judged gauge for each rule, as
  gzipped CSV (`measure, rule, state, value, last_reading, run_at`). Only that job can write to the repo, and never to
  `main`.
- **After every collect** the workflow builds the site from the window and deploys it to GitHub Pages from Actions
  ([ADR-0003](docs/adr/0003-publish-a-static-site-with-pages.md)). Nothing generated is committed. The live site
  will be at <https://htflynn0.github.io/gaugewatch/> once Pages is switched on: htflynn0 sets
  **Settings -> Pages -> Source: GitHub Actions** once. Only the deploy job can write to Pages.
- If the cache is lost, the window starts again from empty.
- If a scheduled run fails, an issue labelled `collect-failure` opens, and it closes itself on the next
  successful run.

## Run it locally

You need [uv](https://docs.astral.sh/uv/getting-started/installation/); it installs the right Python itself.

```bash
uv sync                    # create .venv from uv.lock
uv run gaugewatch --help   # the command line
uv run gaugewatch collect  # fetch the latest readings into data/snapshots (two requests at most)
uv run gaugewatch report   # judge the newest snapshot and print the report (no requests)
scripts/check.sh           # every check, the same as CI
```

## Data and licence

Readings come from the Environment Agency's
[real-time flood-monitoring API](https://environment.data.gov.uk/flood-monitoring/doc/reference).
This uses Environment Agency flood and river level data from the real-time data API (Beta), under the
[Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
Gaugewatch is not affiliated with or endorsed by the Environment Agency, and its report is not for safety-critical
use.

The code is under the [MIT licence](LICENSE).

## How this was built

Gaugewatch is built with [Claude Code](https://docs.anthropic.com/en/docs/claude-code/overview), an AI coding agent,
under the rules in [`AGENTS.md`](AGENTS.md) and my
[engineering handbook](https://htflynn0.github.io/engineering-handbook/). The agent writes the changes and explains
them; I review every one, and I'm the only one who merges. Agents work as a separate account with Write access only,
and rulesets on `main` require a pull request, passing checks and my approval. The
[AI-use policy](https://htflynn0.github.io/engineering-handbook/principles/ai-use-policy/) explains each layer.
