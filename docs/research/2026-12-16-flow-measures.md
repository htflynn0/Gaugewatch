# Flow measures: data and failure modes (2026-12-16)

Ticket [T20](../prd/tickets/T20-research-other-measure-types.md) asks how rainfall, flow and groundwater measures fail
before M4 builds rules for them. This note covers river flow. It records what the live APIs returned on 2026-12-16 at
about 19:15 UTC, what published sources say, and the rules it suggests.

**Method:** polite single requests, two seconds apart, to the
[flood-monitoring API](https://environment.data.gov.uk/flood-monitoring/doc/reference) (one `readings?latest`,
`/id/measures?parameter=flow`, `/id/stations?parameter=flow`), and two to the
[Hydrology API](https://environment.data.gov.uk/hydrology/doc/reference) for one station (North Muskham, 4022): its
record, and its daily mean flow since 1 October. Sources on ratings: the EA's
[rating-curve extension manual](https://www.gov.uk/government/publications/extension-of-rating-curves-at-gauging-stations-best-practice-guidance-manual)
and the [NRFA API documentation](https://nrfaapps.ceh.ac.uk/nrfa/nrfa-api.html). The snapshot window wasn't available
(see [Limits](#limits-of-this-check)).

## Data available

| Question | Answer |
| --- | --- |
| How many measures? | **521** flow measures at **353** stations; **306** appeared in `readings?latest`. |
| Where does flow come from? | Mostly derived from river level through a rating (stage-discharge relationship); some stations measure velocity directly. The API reference says only that flow is "only available from some stations". |
| Period and type | Almost all 900 s (15 min) and `instantaneous`; **40 are `mean`**, 3 `total`. |
| Units | **453 `m3/s`, 32 `Ml/d`** (megalitres a day), and 36 others: 17 `---`, **8 `mBDAT`**, 4 `V`, 2 `mASD`, 2 `m/s`, 1 `l/s`, 1 `mAOD`, 1 `m`. A rule must convert `Ml/d` (1 m3/s = 86.4 Ml/d) and treat level units as bad records. |
| Miscoded measures | The 8 `mBDAT` measures are groundwater levels filed as flow, for example `2890-flow-groundwater-i-1_h-mBDAT` (Cotton Farm ABH). Seven measures are `Abstraction` (water taken from a reservoir or river, in Ml/d), not river flow. |
| Freshness | Same as river level: median **0.5 h** old, 9 over 6 h, 3 over 48 h, 1 over 4 weeks. |
| Typical values (latest) | Median **0.7 m3/s**, 95th percentile **22.6 m3/s**; 14 exactly 0; 2 negative. |
| Unit check | North Muskham (Trent) read **5,840.64 Ml/d = 67.6 m3/s**; the Hydrology API's daily means for 11 to 14 December were 73.7 to 88.5 m3/s. The two agree once converted. |
| Reference data (like `stageScale`) | **None for flow** in the flood-monitoring API. 88 of 353 flow stations have a `stageScale`, but it describes the river level in metres, not the flow. |
| Other reference data | The Hydrology API has daily mean, minimum and maximum flow for each station, with `quality` and `completeness` per reading. The NRFA lists per-station statistics (`gdf-max-flow`, `gdf-q95-flow`, `qmed` ...) for its stations. |
| Paired level | **82** of the 305 stations with a latest flow reading also have a `Stage` level measure. |

## Failure modes

| Failure | Evidence | Can we see it? |
| --- | --- | --- |
| **Silent gauge** | 3 flow measures over 48 h old in this snapshot. | Yes, with the existing freshness rule. |
| **Sentinel or error values** | Live: RYHALL PS (`E2834-flow-stage-i-15_min-Ml_d`) read **-10.0 Ml/d**, a round negative that looks like a logger's error code. | Yes: negative flow. |
| **Real negative flow** | Live: Plucks Gutter (`0900SO-flow--i-15_min-m3_s`) read **-3.065 m3/s**. I believe this reach of the Great Stour is tidal (not confirmed from an EA source), and velocity gauges in tidal reaches can measure flow running upstream, so a negative there may be genuine. The API doesn't mark it: the station has only two flow measures and no `Tidal Level` measure. | Partly: a negative isn't always a fault, and the API can't tell us which. |
| **Flow frozen while level moves** | A rated flow is computed from level; if the rating or the computation stalls, flow repeats while the stage changes. Not seen in one snapshot (needs the window). | Yes, at the 82 stations with both measures. |
| **Rating out of range** | Ratings are calibrated by gaugings mostly at in-bank flows; the EA manual exists because ratings must be _extended_ to high and low flows, where uncertainty is large. HR Wallingford's [SR195](https://eprints.hrwallingford.com/236/1/SR195.pdf) puts flow uncertainty at roughly 3 to 10% in bank and 30% or more out of bank. | Not as a fault: this is honest uncertainty, not a broken gauge. Say so on the method page. |
| **Unit or metadata errors** | Live: 36 flow measures in units that aren't flows, 8 of them groundwater. | Yes: a parse-time check. |
| **Unvalidated data** | The Hydrology API's quality flags are Good, Estimated, Suspect, Unchecked and Missing, but **every one of North Muskham's 75 daily means since 1 October was `Unchecked`**: recent data isn't quality-controlled yet. | No: there's no recent quality flag to compare against. |

The EA doesn't define the quality flags in the Hydrology API reference. A copy of the EA's help text, on a third-party
site ([Agrimetrics FAQ](https://dsp.agrimetrics.co.uk/support/faqs/275875350)), defines Unchecked as "raw input data
that has not been inspected manually"; I couldn't find that text on an EA page.

## Proposed rules

All rules apply only to measures with `parameter = flow` and unit `m3/s`, `Ml/d` or `l/s`, converted to m3/s.
Abstraction measures and others are listed as **unjudged** with the reason.

1. **Freshness (reuse).** The existing late and stale rule. _False positives:_ low; flow reports as promptly as level.
2. **Negative flow.** Flag a reading below **0** at a measure whose station isn't tidal (not `Coastal` in the station
   type list, and with no `Tidal Level` measure at the same station). _Test:_ -0.001 m3/s at a fixture river station is
   flagged; -3.0 at a station with a tidal measure is not; 0 is not. _False positives:_ medium. Tidal and backwater
   reaches aren't reliably marked: this rule would flag Plucks Gutter, which may be genuine. Keep a short, reviewed
   list of known two-way gauges in the repo, each with a reason, and word the flag as "negative flow" rather than a
   fault.
3. **Flow frozen while level moves.** At a station with both a flow and a `Stage` measure, flag the flow when its value
   is exactly unchanged across the last **N** hourly snapshots (N as in the [T15](../prd/tickets/T15-flat-line-rule.md)
   flat-line rule) while the stage changed by at least **0.05 m** (max minus min) over the same snapshots. _Test:_ a
   fixture with flow constant at 4.2 for N hours and stage rising 0.10 m is flagged; with stage changing 0.04 m, it is
   not. _False positives:_ low; a rating can be flat over a small stage band (for example a weir drowned at high
   tide), so the 0.05 m band and N should be checked on the window.
4. **Bad metadata (reuse the broken-records list).** List flow measures with a level unit (`mBDAT`, `mASD`, `mAOD`,
   `m`), a voltage, or no unit. _False positives:_ none as a fact about the record.

Not proposed now: an out-of-range rule. It would need a per-station flow record, from the Hydrology API (a one-off
download per station, about 300 calls) or the NRFA. Both are new data sources, so they deserve an ADR first; the
PRD also lists "a backfill" as a non-goal. NRFA terms are in its own API licence, which I didn't review.

## Limits of this check

- **The window wasn't used.** It lives in the Actions cache, not in this clone. The window does hold every measure's
  latest reading, so rule 3 can be tuned on it.
- **One snapshot, one season.** A wet December; low-flow failures (weed growth, siltation at low flows) won't show.
- **Not confirmed:** which flow measures are rated and which are measured by velocity gauges (the API doesn't say);
  whether -10.0 is a documented error code; and the official EA definitions of the Hydrology quality flags.
