# Rainfall measures: data and failure modes (2026-12-16)

Ticket [T20](../prd/tickets/T20-research-other-measure-types.md) asks how rainfall, flow and groundwater measures fail
before M4 builds rules for them. This note covers rainfall. It records what the live API returned on 2026-12-16 at
about 19:15 UTC, what published quality-control work says, and the rules it suggests.

**Method:** polite single requests, two seconds apart, to the
[flood-monitoring API](https://environment.data.gov.uk/flood-monitoring/doc/reference): one `readings?latest`,
`/id/measures?parameter=rainfall`, `/id/stations?parameter=rainfall` and one station record. Plus the API's
[rainfall page](https://environment.data.gov.uk/flood-monitoring/doc/rainfall), the Met Office's
[UK climate extremes](https://www.metoffice.gov.uk/research/climate/maps-and-data/uk-climate-extremes), and the source
of the open-source [intense-qc](https://github.com/nclwater/intense-qc) checks (Newcastle University). The snapshot
window wasn't available: it lives in the Actions cache, not in this clone (see [Limits](#limits-of-this-check)).

## Data available

| Question | Answer |
| --- | --- |
| How many measures? | **1,159** rainfall measures at **1,045** stations. **936** appeared in `readings?latest`; 223 measures had no latest reading at all. |
| What kind of gauge? | Almost all are qualified `Tipping Bucket Raingauge`. The rainfall page: "Measurements of the amount of precipitation (mm) are captured in Tipping Bucket Raingauges (TBR)". |
| What does a value mean? | An accumulated total per period, not a rate: the rainfall page says the data "gives accumulated totals for each 15 min period". |
| Period | 900 s (15 min) for 1,014 + 66 + 18 measures; 3,600 s (1 hour) for 16; 12 have no period (`valueType` `event`). |
| `valueType` | Mostly `total`, but **66 say `instantaneous`**, 3 `cumulative total` and 12 `event`. A rule must not assume every rainfall value is a 15-minute total. |
| Units | `mm`, except **11 with `---`** and **4 with `V`** (volts). One `V` measure (E7070) last reported on 2026-11-18. |
| Freshness | Same as river level: median **0.5 h** old, 14 over 6 h, 6 over 48 h, 1 over 4 weeks. |
| Typical values (latest, 15 min, December evening) | 62% exactly **0**; 95th percentile **0.69 mm**; maximum **2.08 mm**; no negatives. |
| Resolution | 126 of 356 non-zero values are multiples of 0.2 mm, consistent with a 0.2 mm bucket, but many are not (0.01, 0.04, 0.31 ...). The bucket size isn't published in the API. |
| Reference data (like `stageScale`) | **None in practice.** Only 3 of 1,045 rainfall stations have a `stageScale`, and a rainfall total has no meaningful "range on record" in the API. Stations have no names, and locations are reduced to a 100 m grid (rainfall page). |
| Neighbours | Using station eastings and northings, the median gauge has **11** other gauges reporting within 25 km; 13 of 766 have fewer than 3. |

## Failure modes

| Failure | Evidence | Can we see it? |
| --- | --- | --- |
| **Silent gauge** (no new readings) | Same as river level: 6 rainfall measures over 48 h old in this snapshot. | Yes, with the existing freshness rule. |
| **Stuck at zero** (blocked funnel or jammed bucket: reports, but every value is 0) | Blenkinsop et al., summarised by [Manchester research](https://research.manchester.ac.uk/en/publications/quality-control-of-an-hourly-rainfall-dataset-and-climatology-of-/), list "the non-operation of gauges" among EA tipping-bucket problems; the [RainGaugeQC paper](https://amt.copernicus.org/articles/15/5581/2022/) notes "partial or total blockages of the mechanism". In this snapshot, **7 gauges read 0 while the median of their neighbours within 25 km was at least 0.4 mm**. | Only against neighbours. A run of zeros alone is normal in a dry spell. |
| **Accumulated totals** (rain held back, then released in one value) | Listed by Blenkinsop et al. (same source). intense-qc flags a daily total preceded by 23 dry hours when it exceeds twice the mean wet-day amount (`daily_accums_check` in [qc.py](https://github.com/nclwater/intense-qc/blob/master/intense/qc.py)). | Partly: a large value after a long run of zeros. Needs climatology we don't have. |
| **Spurious high values** ("high frequency bucket tips", recording errors) | Blenkinsop et al. (same source). intense-qc compares hourly values with the world record (401 mm/h) and flags 2+ consecutive equal values over twice the wet-day mean (`streaks_check`). | Yes, against UK records (below). |
| **Wrong metadata** | Live: 4 measures in volts, 11 with no unit, 66 rainfall totals labelled `instantaneous`. | Yes: a parse-time check, like the existing broken-record list. |
| **Frozen precipitation** | RainGaugeQC notes gauges "partially or completely stuck during winter precipitation events", then reporting rain as they thaw. | Not separately: looks like stuck-at-zero then a burst. |

**UK records for a hard ceiling** (Met Office climate extremes): 32 mm in 5 minutes (approximate, 1893), **80 mm in
30 minutes** (Eskdalemuir, 1953), **92 mm in 60 minutes** (Maidenhead, 1901). A 15-minute total above the 30-minute
record, or an hourly total above the 60-minute record, is not credible.

## Proposed rules

All rules apply only to measures with `parameter = rainfall`, unit `mm`, `valueType` `total`, and period 900 or 3,600
seconds. Others are listed as **unjudged** with the reason, never silently skipped.

1. **Freshness (reuse).** The existing late and stale rule, unchanged. _False positives:_ low; rainfall reports as
   promptly as river level in this snapshot.
2. **Impossible value.** Flag a reading that is negative, or above **80 mm** for a 15-minute measure or **92 mm** for a
   1-hour measure. _Test:_ -0.2, 80.01 (15 min) and 92.01 (1 h) are flagged; 0, 80 and 92 are not. _False positives:_
   effectively none; a new UK record would be national news.
3. **Dry while neighbours are wet (stuck at zero).** Over the last **24 hours** of the window, flag a gauge whose total
   is **0 mm** when at least **3** other judged gauges within **25 km** each reported, and the median of their 24-hour
   totals is at least **5 mm**. _Test:_ a fixture with a zero gauge and three neighbours at 4, 6 and 8 mm is flagged;
   with only two neighbours, or a neighbour median of 4.9 mm, it is not. _False positives:_ medium. Convective showers
   can be very local in summer; the 24-hour total and the 5 mm median make this rarer, and the thresholds should be
   tuned on the window and measured in a later evaluation. Intense-qc's daily neighbour check uses neighbours within
   50 km (`find_neighbours`, same file); 25 km is tighter because England's network is dense (median 11 within 25 km).
4. **Bad metadata (reuse the broken-records list).** List rainfall measures whose unit isn't `mm`, or whose
   `valueType` is `instantaneous` or missing, as records that can't be judged. _False positives:_ none as a fact
   about the record; it says nothing about the gauge.

Not proposed now: an accumulation rule and a wet-streak rule. Both need climatology (mean wet-day amount per month)
that the API doesn't give, and a 14-day window can't provide.

## Limits of this check

- **The window wasn't used.** Snapshots live in the GitHub Actions cache of the Collect workflow, which isn't in this
  clone, and the `data` branch holds only reports. The window does store every measure's latest reading (not only
  level), so the rules above can be tuned on it once M4 starts.
- **One snapshot, one season, one time of day.** A December evening with light rain. The 7 "dry while wet" gauges
  come from one 15-minute value, not the 24-hour rule proposed, and aren't evidence that those gauges are faulty.
- **Not confirmed:** the bucket size of EA gauges; what `instantaneous` and `event` mean for rainfall; whether the
  `V` and `---` measures are miscoded rainfall or another quantity. I couldn't read the full text of
  [Lewis et al. (2018)](https://nora.nerc.ac.uk/id/eprint/520666/) (the CEH-GEAR1hr quality control of EA hourly data)
  or Blenkinsop et al.; the claims above rely on their published summaries and on the intense-qc source code.
