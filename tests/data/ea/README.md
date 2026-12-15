# Environment Agency fixtures

Small samples of the Environment Agency's
[real-time flood-monitoring API](https://environment.data.gov.uk/flood-monitoring/doc/reference), fetched on
2026-12-15, for offline tests. They contain Environment Agency flood and river level data from the real-time data API
(Beta), used under the
[Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

| File | Source | What it shows |
| --- | --- | --- |
| `stations-sample.json` | `/id/stations?parameter=level` | 7 stations, covering every `status` shape seen: a string, missing, and a list of statuses |
| `stations-full-sample.json` | `/id/stations?parameter=level&_view=full&_limit=5` | 4 stations (the API returned 4 for `_limit=5`) with `stageScale` embedded: typical range and values on record, and each measure's `period` |
| `readings-latest-sample.json` | `/data/readings?latest` | 8 latest level readings, from minutes old to weeks old |
| `station-4087-readings.json` | `/id/stations/4087/readings` | The last 96 readings (24 h) of a healthy 15-minute gauge |
| `station-E4405-readings.json` | `/id/stations/E4405/readings` | The last 96 readings of a gauge that stopped reporting on 2026-12-12 at 08:00 |
| `archive-sample.csv` | `/archive/readings-2026-12-13.csv` | The header and first 3 rows of a daily archive (the full file is about 63 MB) |

Each JSON file keeps the API's `items` array unchanged; `_note` records where it came from.
