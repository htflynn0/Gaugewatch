# Groundwater measures: data and failure modes (2026-12-16)

Ticket [T20](../prd/tickets/T20-research-other-measure-types.md) asks how rainfall, flow and groundwater measures fail
before M4 builds rules for them. This note covers groundwater levels in boreholes. It records what the live API
returned on 2026-12-16 at about 19:15 UTC, what published sources say, and the rules it suggests.

**Method:** polite single requests, two seconds apart, to the
[flood-monitoring API](https://environment.data.gov.uk/flood-monitoring/doc/reference): one `readings?latest`,
`/id/measures?parameter=level` and `?parameter=flow`, `/id/stations?type=Groundwater`, four station records and one
station in the full view (`_view=full`). Plus the British Geological Survey's
[Chilgrove House](https://www.bgs.ac.uk/groundwater/data/groundwater-levels/chilgrove-house/) record and
[groundwater levels](https://www.bgs.ac.uk/groundwater/data/groundwater-levels/) pages, its report on
[pressure transducers](https://nora.nerc.ac.uk/id/eprint/13076/) (Sorensen and Butcher, OR/10/060, 2010), and the
[Hydrology API](https://environment.data.gov.uk/hydrology/doc/reference). The snapshot window wasn't available (see
[Limits](#limits-of-this-check)). Gaugewatch's own `data` branch report for 2026-12-16 was also read.

## Data available

| Question | Answer |
| --- | --- |
| How are they coded? | As `parameter = level` with qualifier `Groundwater` ("for groundwater levels as opposed to river levels", API reference), plus **8 filed as `flow`** with unit `mBDAT` (see the [flow note](2026-12-16-flow-measures.md)). |
| How many? | **741** measures at **664** stations; **579** appeared in `readings?latest`, and 160 measures had no latest reading. |
| Station type | Only **49** stations are typed `Groundwater` ("A monitoring station for groundwater levels (a borehole)"), 47 of them active. The other 615 are plain `Station`s. Their names (from measure labels) include OBH (observation borehole) at 205, BH or "borehole" at 34, and ABH (abstraction borehole) at **49**; 331 follow no pattern. |
| Period | 3,600 s (hourly) for **522**, 900 s for 216, 1,800 s for 3. |
| Units | **431 `mAOD`** (metres above Ordnance Datum), **176 `m`**, **105 `mBDAT`**, 9 `mASD`, **20 `---`**. `mBDAT` is a depth _below_ a datum, so it rises as the water falls; the API reference itself defines BDAT only as "height below the ?? datum level". |
| Freshness | Median **9.25 h** old, 90th percentile **14.2 h**. **352 of 579 (61%) were over 6 hours old**; 13 over 48 h; 1 over 4 weeks. |
| Upload pattern | Latest reading times cluster at 05:00, 06:00, 07:00, 10:00 and 18:00 UTC (64 to 75 measures each), not at the last quarter-hour: readings arrive in batches once or twice a day. The API reference says transfer "is typically once or twice per day". |
| Typical values (latest) | Median **41 mAOD**, 5th to 95th percentile 1.5 to 125 (mixed units); **19 negative**. Negative `mAOD` can be real: a water table below sea level, for example in pumped or coastal aquifers. |
| Reference data (like `stageScale`) | **Only for the 49 `Groundwater` stations**, all of which have one. Example, Kingston Russell (44239): typical range 103.665 to 113 mAOD, minimum on record 101.873 (2011-10-07), maximum 121.733 (**2026-02-11**), datum 125.69. The other 615 stations have none. |
| Longer history | The Hydrology API offers `GroundwaterLevel` as "Groundwater Logged" (sub-daily) and "Groundwater Dipped" (manual) measures in mAOD, which could give a range for stations without a `stageScale`. |

### What Gaugewatch does today

Gaugewatch's station list is every station with a `level` measure, and the parser keeps every `level` measure, so
**groundwater boreholes are judged as river gauges today.** The range rule already skips them (only `Stage` and
`Downstream Stage` use a scale), but the freshness rule doesn't: with batched uploads, most groundwater measures are
"late" (over 6 h) every evening. The [2026-12-16 report](https://github.com/htflynn0/gaugewatch/blob/data/reports/2026-12-16.md)
lists 13 groundwater measures among its stale gauges, and many of its 437 "late" measures are likely boreholes (the
report doesn't split them, so that number is an inference from this snapshot's 352).

## Failure modes

| Failure | Evidence | Can we see it? |
| --- | --- | --- |
| **Silent logger** | 13 measures over 48 h old; for example six boreholes in Shropshire (Grinshill OBH, Hadnall OBH and others) all stopped on 2026-11-25, which suggests a shared telemetry fault rather than six failures. | Yes, but only with thresholds that allow for daily batches. |
| **Sentinel or error values** | Live: SHAFTENHOE END RRB (`E22034-level-groundwater-i-15_min-mAOD`) read **-24.998** and FOXTON BOREHOLE (`E21775-level-groundwater-i-15_min-mASD`) **-9.999**: values next to a round number, typical of a logger's out-of-range code. | Yes, as a sudden step. |
| **Dry borehole or sensor out of water** | BGS: at Chilgrove House, low levels in 1854 and 1934 "may have been truncated due to siltation". When the water falls below the sensor or the borehole bottom, the logger reads a constant floor. | Yes, as a flat line, but it's a real condition, not always a fault. |
| **Overflowing (artesian) borehole** | BGS records winter overflows at Chilgrove House (December 1852, January 1994, December 2000): the level can't rise above the top of the casing. | As a flat line at the ceiling; real, not a fault. |
| **Sensor drift** | BGS (Sorensen and Butcher): "specifications are rarely attainable in the field due to issues with transducer accuracy, precision, temperature compensation and drift." | No: slow drift is indistinguishable from real change without manual dips. |
| **Datum changes** | A re-surveyed or changed datum shifts every value by a constant. Not seen in one snapshot. | As a step; can't be told from a fault. |
| **Pumping** | Abstraction boreholes (ABH) are drawn down by pumps, so they can fall and recover by metres within hours. | Looks like a fault to a step rule; must be excluded or allowed for. |
| **Unit and coding errors** | Live: 20 measures with no unit, 8 groundwater measures filed as flow, and three different vertical references (`mAOD`, `mBDAT`, `m`). | Yes: parse-time checks. |

**Normal behaviour is large and seasonal.** BGS describes Chilgrove House (Chalk) as "an annual sinusoidal response
typical of the unconfined chalk", with "annual fluctuations ... usually around 20 to 30 m" and monthly rises over
34 m. So a borehole far from last month's level is normal in winter, and typical ranges are a poor alarm; records are
better, and even they move (Kingston Russell set its maximum in February 2026).

## Proposed rules

All rules apply only to measures with qualifier `Groundwater`. They replace, not add to, the river-level rules for
those measures.

1. **Route groundwater away from the river rules.** Judge `Groundwater` measures only by the rules below, and show
   them separately. _Test:_ a fixture station with a `Groundwater` level measure produces no river freshness
   judgement. _False positives:_ removes hundreds of "late" flags that are only batch uploads.
2. **Freshness for daily batches.** Late from **36 hours** (one missed daily upload plus margin), stale from **7
   days**. _Test:_ ages of 35 h 59 min, 36 h, 6 d 23 h and 7 d give fresh, late, late and stale. _False positives:_ low;
   the slowest batch in this snapshot was 14 h at the 90th percentile. Check on the window across seasons, as the API
   says uploads can be more frequent in flood risk.
3. **Range on record (49 stations).** Reuse the existing range rule (beyond the record by more than 50% of the range)
   with the station's `stageScale` for `Groundwater` measures in `mAOD` only. _Test:_ Kingston Russell (range 19.86 m) at
   131.6 mAOD (49.7% of the range above its maximum) isn't flagged; at 131.7 (50.2%) it is. _False positives:_ low; records are refreshed
   (a new maximum this year), and the 50% margin is wide.
4. **Sudden step.** Flag a measure whose value changes by more than **2 m** between two consecutive readings, except
   at abstraction boreholes (`ABH` in the station label). _Test:_ 41.20 then 38.10 is flagged; 41.20 then 39.30 is not; an
   `ABH` station is never flagged. _False positives:_ low for observation boreholes: a 34 m monthly rise is about
   0.05 m an hour, so 2 m between readings is 40 times faster than the fastest natural rise BGS records. Datum
   changes will be flagged too, which is right: someone should check them.
5. **Flat line (long).** Reuse T15's flat-line rule, but over **7 days** of new readings rather than T15's N hours,
   and word it "unchanged for 7 days" (it may be a dry or overflowing borehole). _Test:_ a fixture constant for 7 days
   of hourly readings is flagged; one that changes by 0.001 m once is not. _False positives:_ medium; confined
   aquifers can change very slowly, so check the share of flat boreholes on the window before turning it on.
6. **Bad metadata (reuse the broken-records list).** List groundwater measures with no unit, or filed under `flow`.

Not proposed: a rule for negative values (they can be real) or for drift (needs manual dips we don't have).

## Limits of this check

- **The window wasn't used.** It lives in the Actions cache, not in this clone. It holds every groundwater measure's
  latest reading, so rules 2, 4 and 5 can be tuned on it.
- **One snapshot, one season.** Winter, when chalk levels rise; summer recession and dry boreholes won't show here.
- **Not confirmed:** what `mBDAT`'s datum is (the API's own definition is unfinished); whether the `m` unit means
  above a local datum or below the top of the casing; whether -24.998 and -9.999 are documented error codes; how many
  of the 437 "late" measures in the 2026-12-16 report are boreholes; and that the Shropshire boreholes share a
  telemetry route.
