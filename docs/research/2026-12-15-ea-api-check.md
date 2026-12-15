# EA flood-monitoring API: read-only check (2026-12-15)

The plan's milestone 1 asks for a read-only check of the Environment Agency API before any rules are built. This
records what the live API returned on 2026-12-15 at about 18:36 UTC, and what it means for Gaugewatch's design.

**Method:** seven polite requests (two seconds apart) to the
[flood-monitoring API](https://environment.data.gov.uk/flood-monitoring/doc/reference): the level-station list, one
`readings?latest`, one `readings` call without `_limit`, a byte range of one daily archive, the history of two
stations, and a few stations in the full view (`_view=full`). The samples kept for tests are in [`tests/data/ea/`](../../tests/data/ea/).

## Findings

| Question | Answer |
| --- | --- |
| How many level stations? | **4,252** from `/id/stations?parameter=level`. |
| How big is `readings?latest`? | 5,424 items (4,162 level measures), **1.8 MB**, in one call. |
| How fresh are the latest level readings? | Median **0.6 h** old. 84% are under 1 h old; 10.7% over 6 h; 1.5% over 24 h; **1.4% (about 58) over 48 h**; 0.1% over 4 weeks. |
| How often do gauges read? | Every **15 minutes** (both stations sampled: median gap 15 min). |
| How much history? | About **4 weeks**: station 4087 returned 2,871 readings over 29 days (about 0.9 MB). |
| Default page size? | A `readings` call without `_limit` returned exactly **500** items. |
| Daily archives? | `/archive/readings-YYYY-MM-DD.csv` exists: columns `dateTime,measure,value`, about **63 MB** per day, supports byte ranges. |
| Typical ranges in bulk? | **Yes:** `stations?parameter=level&_view=full` embeds each station's `stageScale` with `typicalRangeLow`, `typicalRangeHigh`, `highestRecent` and `minOnRecord` (4 stations sampled; `_limit=5` returned 4, so the API can return fewer items than the limit). Without the full view, `stageScale` is only a link (2,566 of 4,252 stations have one). |
| Station `status` field? | Three shapes: a URI string, **missing** (1,686 stations), or a **list** of URIs (3 stations). |

**A real stale gauge, for comparison:** station E4405 reported every 15 minutes (largest gap 45 minutes) until
2026-12-12 08:00 UTC, then nothing for over three days. That's the kind of fault Gaugewatch should flag.

## What it means for the design

- **Upload batching is a minority case, not the norm - at least today.** The API reference says data is "typically"
  transferred "once or twice per day, but usually increases during times of heightened flood risk". In this December
  snapshot most gauges were current within the hour. Mid-December is a high-flood-risk season, so a dry summer may
  look very different. _Design:_ judge staleness against each station's own observed reporting gap, never a fixed
  clock, and keep the freshness distribution as a tracked metric across seasons.
- **Collect forward with `readings?latest`, don't crawl.** One 1.8 MB call covers every station. Crawling station
  histories would be about 4 GB in more than 4,000 calls, which the API reference asks clients to avoid.
- **Backfill only from the daily archives, and only once.** At about 63 MB a day, seven days is about 440 MB. That's
  acceptable as a one-off local or manual job, but not on every scheduled run.
- **Storage stays small if we keep only what the rules need.** Per run, a compact record of each station's latest
  reading (about 4,000 rows) is tiny compared with the raw API response. This makes compact daily snapshots, rather
  than a binary SQLite file in git, a realistic answer to the storage decision.
- **Out-of-range needs no hand-built baseline.** The full station view gives each station's typical range and its
  values on record in one call (about 7 MB for all stations, estimated from the sample), so once a day is enough.
- **Always pass `_limit`.** The default of 500 silently truncates results.
- **The parser must accept every `status` shape** (string, missing, list), and the fixtures now cover all three.

## Limits of this check

One snapshot, at one time of day, in one season. The freshness figures are a starting point to be tracked over time,
not a constant. The archive was checked through a byte range and its headers only. No conclusions are drawn about
individual stations' reliability from this sample.
