# ADR-0001: Collect hourly from `readings?latest` and keep a rolling window

- **Status:** Accepted
- **Date:** 2026-12-15
- **Deciders:** htflynn0

## Context

Gaugewatch needs recent readings for every level gauge to judge staleness, flat-lining and out-of-range values. The
[API check](../research/2026-12-15-ea-api-check.md) found:

- `readings?latest` returns every station's latest reading in **one 1.8 MB call**; the API reference asks clients to
  use it instead of crawling station histories (about 4 GB in more than 4,000 calls).
- Gauges read every 15 minutes, and most report within the hour.
- One `stations?_view=full` call carries each station's typical range and its lowest and highest values on record.
- History is only about four weeks; older data is in daily archives of about 63 MB each.

The plan's first idea, a SQLite file committed to a `data` branch on every run, was flagged by the red team: git
stores each version of a binary file in full, so the repo grows without limit and cleaning up needs a history rewrite.

## Decision

1. **Collect** with one `readings?latest` call **every hour** from a scheduled workflow, and one
   `stations?parameter=level&_view=full` call **once a day**. Never more often than every 15 minutes.
2. **Working set:** keep a **rolling 14-day window** of the hourly snapshots (measure, time, value) in the GitHub
   Actions cache. It's restored and saved on every run, so it isn't evicted while runs continue.
3. **Durable record:** once a day the workflow commits two small text files to an orphan `data` branch - a gzipped
   per-station daily summary (readings seen, latest time, minimum, maximum, flags) and the published report. Only that
   job gets `contents: write`; `main` stays protected by its rulesets.
4. **Cold start:** if the cache is lost, the pipeline starts an empty window and reports stations as "insufficient
   data" until it has enough history. A one-off backfill from the daily archives is a manual, local job, never part of
   the schedule.

## Options considered

1. **Hourly snapshots in the Actions cache, daily summaries on a `data` branch** - polite to the API, no binary files in
   git, durable long-term record, rebuildable working set. Chosen.
2. **SQLite file committed to a `data` branch every run** - simple, but grows the repo by a full copy per run.
3. **Everything in the Actions cache** - nothing durable: an evicted cache loses all history and the published record.
4. **Every reading via `readings?since=` (full 15-minute resolution)** - exact flat-line detection, but about four times
   the data per run and a far bigger working set. Hourly sampling is enough to see a value that hasn't changed for a
   day.
5. **An external database or object store** - durable and queryable, but adds a service, a cost and a secret.

## Consequences

- Estimated sizes, to be measured in the first runs: a working set of about 14 × 24 × 4,200 rows, and a daily summary
  of tens of kilobytes gzipped, so the `data` branch grows by a few megabytes a month.
- **Flat-line detection works at hourly resolution:** it can say a value hasn't changed across N hourly samples, not
  that it was frozen at 15-minute resolution. The README must say so.
- **Out-of-range** uses each station's values on record from `_view=full`, not a hand-built baseline.
- The publish job needs `contents: write` (and `pages: write`, `id-token: write` to deploy Pages). Each write
  permission is commented in the workflow, as the CI/CD standard requires.
- GitHub disables scheduled workflows in public repos after 60 days without repository activity. Whether the daily
  commit to `data` counts as activity is unverified; if it doesn't, the README says runs pause while the repo is idle.
- Next: the collector and window store, built against the fixtures in `tests/data/ea/`.
