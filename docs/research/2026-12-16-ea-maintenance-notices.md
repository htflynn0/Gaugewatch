# EA maintenance and outage notices: can they confirm labels? (2026-12-16)

[T18](../prd/tickets/T18-research-ea-maintenance-notices.md) asks whether the Environment Agency publishes maintenance
or outage notices for its gauges that could confirm or challenge Gaugewatch's labels ("flagged as silent", "far
outside its record") during the M3 accuracy work. This records what the EA's documentation and live APIs showed on
2026-12-16 at about 19:15 UTC.

**Method:** the API references and data.gov.uk listings, plus ten polite requests (single calls, timeouts, a few
seconds apart): the flood-monitoring level-station list, one station in detail, one `readings?latest`, the hydrology
level-station list, one hydrology station's measures and three weeks of its readings, the AIMS asset service's
collection list and two of its features, and two public Check for Flooding station pages. No samples were kept for tests.

## Short answer

There is **no published list of maintenance or outage notices** for river-level gauges. The nearest things are
status fields in two EA APIs, a free-text reason on a few dozen stations, and quality codes on hydrology readings.
None of them is an independent, current record of faults: they cover a few percent of stations at most, and on
2026-12-16 they said nothing about 46 of the 47 stations Gaugewatch would flag as silent.

## Candidate sources

### 1. Flood-monitoring API station `status`, `statusReason`, `statusDate`

- **What:** each station may carry `status` (`statusActive`, `statusSuspended`, `statusClosed`), and, "where
  available", `statusReason` ("some explanation of the status or change in status") and `statusDate` (the
  [API reference](https://environment.data.gov.uk/flood-monitoring/doc/reference), version 0.7 notes).
- **Coverage:** of 4,252 level stations, 2,517 are Active, **24 Suspended**, **22 Closed**, 3 have both Active and
  Suspended (two stations sharing one reference), and **1,686 have no status at all**.
- **Where the reason appears:** the list view (`/id/stations?parameter=level`) returned no `statusReason` or
  `statusDate` for any station. The single-station view does: Hammersmith (`0010`) is Suspended with the reason "This
  station is temporarily unavailable due to an equipment fault. We are working to get the station back online.",
  dated **2023-09-25**. So reasons can be over three years old. Reading reasons for every station would mean one call
  per station, which the reference asks clients not to do. Calling only the few dozen Suspended stations would be
  acceptable, but I did not check how many of them carry a reason.
- **Currency:** unknown in general; the one date seen was 2023.
- **Licence and format:** OGL v3.0, JSON, the same API Gaugewatch already uses.
- **Against today's labels:** 54 level measures (47 stations) had a latest reading over 48 hours old. Their
  flood-monitoring status was Active for 24 stations and missing for 23; **none was Suspended or Closed**. Conversely,
  24 of the 27 Suspended stations and all 22 Closed stations had no latest reading at all, and 3 Suspended stations
  were reporting normally within the last few hours.
- **Gaugewatch already uses it:** `report.py` skips Suspended and Closed stations (`NOT_JUDGED`), so this status
  can't challenge a silent label: a gauge it covers is never labelled.

### 2. Hydrology API station `status`, `statusReason`, `dateClosed`

- **What:** the [hydrology API](https://environment.data.gov.uk/hydrology/doc/reference) is a separate EA service
  ("nearly eight thousand monitoring stations") with `status` (Active, Suspended, Closed, and in practice also "Level
  Suspended" and "Flow Suspended"), `statusReason`, `dateOpened` and `dateClosed`. Stations carry
  `stationReference`, `RLOIid` and `wiskiID`, so they join to flood-monitoring stations.
- **Coverage:** 2,638 stations measure water level. Status labels: 2,548 Active, 50 Suspended, 40 Closed, 34 Level
  Suspended, 22 Flow Suspended (a station can have several). Only 2,214 of the 4,252 flood-monitoring level stations
  have a hydrology station with the same `stationReference`.
- **Reasons are mostly caveats, not outages:** 13 distinct `statusReason` texts in the list view. Only one says
  anything about an outage, "Data Temporarily Suspended" (23 stations). Others say level data "is only updated
  monthly" (19), is "no longer recorded" (19), or warn about abstraction, trash screens or sites that dry out.
- **Against today's labels:** of the 47 silent stations, 22 are in the hydrology list: 21 Active and **one Suspended**
  (Brimscombe, `2205`, "Data Temporarily Suspended"), which is Active in flood-monitoring. So the two EA APIs can
  disagree, and the hydrology status can occasionally confirm a silent label.
- **Licence and format:** OGL v3.0, JSON or CSV.
- **Currency:** not documented. Brimscombe's suspension has no date in the list view.

### 3. Hydrology reading quality codes

- **What:** each hydrology reading has `quality` (Good, Estimated, Suspect, Unchecked, Missing), `completeness` and up
  to three qualifier flags (the [hydrology API reference](https://environment.data.gov.uk/hydrology/doc/reference)).
  A mirror of the EA's FAQ defines _Unchecked_ as data "recorded at the gauging station and transferred straight to
  the website" and _Suspect_ as a value believed inaccurate where no correction can be made
  ([Agrimetrics Data Service Platform FAQ](https://dsp.agrimetrics.co.uk/support/faqs/275875350)). I could not find
  the EA's own copy of that FAQ, or any published timescale for when checking happens.
- **What the live data showed:** for Leehamford (`50130`), silent in flood-monitoring since about 2026-12-03, the
  hydrology 15-minute level series from 2026-11-20 had 1,254 readings, **all Unchecked**, ending at 2026-12-03 09:00.
  The gap simply ends the series: no Missing or Suspect rows, and no qualifier.
- **Verdict for M3:** recent data is unchecked, so quality codes can't confirm labels made from current data. Months
  later, once the EA has checked a period, Suspect or Missing codes could be compared with what Gaugewatch said at the
  time. I did not confirm how long checking takes.

### 4. Check for Flooding station pages

- **What:** the public [Check for Flooding](https://check-for-flooding.service.gov.uk/) service shows each station.
  Hammersmith's page ([station 7392](https://check-for-flooding.service.gov.uk/station/7392)) says "This measuring
  station is offline" and repeats the flood-monitoring `statusReason`, with no date. Leehamford's page
  ([station 9339](https://check-for-flooding.service.gov.uk/station/9339)) says "There's a problem with the data" and
  "There's no recent data", with no reason.
- **Verdict:** not independent. The offline message is the same `statusReason` as source 1, and "no recent data" is
  computed from the same readings Gaugewatch reads. HTML only, so not a machine-readable source either.

### 5. AIMS Instrument asset data

- **What:** the EA's asset register for level and flow instruments
  ([data.gov.uk](https://www.data.gov.uk/dataset/a157e969-5d6e-49fb-b04b-a596b83ca2c1/aims-instrument)), OGL, "updated
  daily", with an [OGC API - Features service](https://environment.data.gov.uk/spatialdata/aims-instrument/ogc/features/v1).
  It has 11,563 features with `current_condition`, `target_condition`, `last_inspection_date` and
  `next_inspection_date`.
- **Verdict:** not usable. The condition grades describe the physical asset, not whether it is sending data, both
  sampled features had empty inspection dates, and there is no `stationReference` to join on, only `asset_id` and a
  location.

### 6. Navigation notices on GOV.UK

- **What:** the EA publishes river closure and restriction notices for work on a handful of Thames flow gauges, for
  example [Maidenhead gauging station repair, 2021](https://www.gov.uk/government/publications/repair-of-maidenhead-gauging-station-2021-river-restriction-notice/repair-of-maidenhead-gauging-station-2021-river-restriction-notice).
- **Verdict:** not usable. They exist because the work affects boats, cover a few navigable sites, and are free-text
  web pages.

### 7. Other places looked at

- **EA statements on faults:** the EA says equipment "is monitored continuously for faults" and that "sometimes polling
  is delayed due to maintenance, system outages or telemetry failure"
  ([Defra Digital blog, 2019](https://defradigital.blog.gov.uk/2019/02/05/turning-river-level-data-into-meaningful-content)).
  The older paid hydrometric data feed's
  [user manual](https://assets.publishing.service.gov.uk/media/5a7cde67ed915d71e1e4e203/Hydrometric_data_feed_User_Manual_v1.0.pdf)
  (first drafted in 2011) says plainly: "We are unable to notify you when data from a particular site is missing or
  contains errors." I found nothing newer saying this has changed.
- **data.gov.uk:** the [real-time river level](https://www.data.gov.uk/dataset/real-time-flood-data-river-levels) and
  [Hydrometric Monitoring Points](https://www.data.gov.uk/dataset/hydrometric-monitoring-points1) datasets describe
  stations and locations, with no maintenance or outage fields.
- **FOI:** a web search found no published Freedom of Information response listing faulty or out-of-service river
  gauges. I did not search WhatDoTheyKnow directly, so one may exist.

## Verdict

- **No source can serve as ground truth for M3.** Blind hand labels stay the only measure of precision and recall.
- **Use the hydrology status as a cross-check, not a label.** For each sampled gauge, record its flood-monitoring and
  hydrology status and reason next to the hand label. Where the EA marks a silent gauge "Data Temporarily Suspended",
  that confirms it. An Active status confirms nothing: on 2026-12-16 it covered almost every silent gauge.
- **Nothing here touches "far outside its record".** No source flags implausible values in current data. Hydrology
  Suspect codes could, but only after the EA checks the data.
- **A possible later check:** a few months after labelling, fetch the hydrology quality codes for the labelled
  periods and see whether Suspect and Missing agree with the labels. This needs no new tools (the same API and the
  standard library), but would be a separate ticket.

## Limits of this check

One snapshot, one evening. The station counts and the 47 silent stations are from that snapshot. I read
`statusReason` for one flood-monitoring station only, and looked at hydrology quality codes for one station only. The
join between the two APIs used `stationReference` alone; joining by `RLOIid` or `wiskiID` might match more stations. I
could not confirm how often the EA updates status fields, or how long hydrology data stays Unchecked.
