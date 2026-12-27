# How HeartAccess measures driving access

**Study version 2026.12.26** · [Input checksums](releases/2026.12.26/manifest.json) · [Research catalog](releases/2026.12.26/research.json) · [Return to the atlas guide](README.md)

## How to read the difference

For each starting point, find the fastest eligible ACHA site and then the fastest individually accredited site. Keep the two times together. Compute the extra minutes for that same point before taking the median across pairs. The closest eligible site can itself be accredited, so a zero difference is a valid result.

In [Annandale, VA 22003](datasets/access/parcels/2026.12.26/zip/south-atlantic.csv), source 290 contributed 16,538 parcel records. Eight lacked a connected path. Among the 16,530 pairs, the median additional time was **17.63 minutes**. The separate destination medians were 6.60 and 24.06 minutes. Subtracting those two summaries gives 17.46 because different parcels can occupy the two middle ranks.

| National measure | Residential parcels | 2020 housing units |
| --- | ---: | ---: |
| Records or units | 64,501,483 | 140,498,736 |
| Any eligible drive | 63,520,754 | 128,389,021 |
| Both drives | 63,246,855 | 127,823,395 |
| Median minutes to any eligible site | 20.18 | 21.65 |
| Median minutes to an accredited site | 44.67 | 48.78 |
| Median additional minutes among pairs | 13.63 | 12.63 |
| Any-site drives longer than one hour | 16.35% | 22.75% |
| Accredited drives longer than one hour | 40.12% | 43.73% |

The [parcel](datasets/access/parcels/2026.12.26/national.csv) and [housing](datasets/access/housing/2026.12.26/national.csv) results answer different questions. Grid estimates apply only to ZIP areas. Never add counts across layers.

## What the inputs represent

**Locations.** The December 19, 2026 [ACHA directory](https://www.achaheart.org/your-heart/resources/clinic-directory/) snapshot contains 393 listings. The [clinic register](datasets/clinics/sources/2026.12.26/clinics.csv) retains Scarsdale listing 7673 as excluded because the location information conflicted. The other 392 sites include 100 main sites and 292 satellites. Only the 62 individually accredited locations enter the restricted search. Affiliation alone does not confer accreditation.

**Parcels.** The [source register](datasets/parcels/sources/2026.12.26/sources.csv) identifies 531 contributing sources. Join each row's source IDs to the [selection rules](datasets/parcels/sources/2026.12.26/selection.csv) and [validation counts](datasets/parcels/sources/2026.12.26/validation.csv). The rules use local use or class codes, descriptions, improvement or housing fields and homestead exemptions. For boundary-only sources, 3,194,910 records qualified through an explicitly residential OpenStreetMap building point inside a parcel. A generic building tag alone was insufficient. Missing building tags and exemptions can leave large gaps.

Where usable identifiers exist, the standard deduplication rule retains the lowest feature ID for a repeated local identifier, locality, county and rounded point within a source. The separately prepared D.C. input has its own preparation. Condo interests, shared addresses and inconsistent tax records can still change the number of records per structure. Source IDs and feature IDs are snapshot-specific. Dates and coverage vary. At least one record appears in 1,921 of 3,144 counties or equivalents, and in 21,121 of 33,642 distinct ZCTAs. A single record can put an area on the map.

**San Francisco.** Source 815 matches the [planning inventory](https://data.sf.gov/d/c5ge-t6pj) with the [2025 secured roll](https://data.sf.gov/d/wv5m-vpq2). The residential and geographic checks retained 128,412 records. Both drives were available for 128,357. The remaining 55 records stay in the denominator. These are parcel records, and a multifamily property can contain many homes.

**Geography.** [2020 Census ZCTAs](https://www.census.gov/programs-surveys/geography/guidance/geo-areas/zctas.html) from 2025 TIGER/Line approximate postal ZIP codes. They can cross state lines. Keep state and ZCTA together and preserve leading zeroes. Parcel points on boundaries take the lowest matching ZCTA. The county match uses 2024 cartographic boundaries and permits a flagged in-state fallback within 0.015 degrees. Records without a ZCTA remain in state and national summaries. The [map tables](datasets/zip/boundaries/2025/) contain generalized paths and labels for display.

**Housing.** The [2020 Census block files](datasets/housing/sources/2026.12.26/sources.csv) provide 5,879,041 internal points for blocks containing housing. Assign the drive at each point to every housing unit in its block, including vacant units. A block with ten units contributes ten observations to the weighted distribution. Use this common basis when comparing states with uneven parcel coverage.

## Where the map estimates a gap

The grid originally sampled state and ZCTA combinations without qualifying parcels. A parcel with a missing route still counts as a parcel. When coverage expands, the parcel map shows the parcel result first. The original grid stays available separately through **View retained grid estimate**. The gap index includes only areas that still lack parcels. Grid cells never enter parcel or housing totals.

1. Link blocks with housing to the [Census block and ZCTA relationship file](https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_tabblock20_natl.txt). Keep eligible gaps.
2. Project block points to EPSG 6933. Divide each projected coordinate by 1,000 meters and round down to select the cell.
3. Within each state, ZCTA and occupied cell, choose the point nearest the cell center. Resolve ties by Census block ID. Select before checking the roads.
4. Weight each selected cell once. Report eligible points, sample size, routes, missing shares and the two reliability flags.

At the December 23 baseline, 12,686 of 33,867 state and ZCTA pairs lacked parcels. The [grid calculation](services/geography/grid.py) selected 714,778 points from 1,750,459 candidates. Both drives existed in 12,066 pairs, only the any-site drive in 27, no drive in 385 and no sample in 208. Across distinct national ZCTAs, 11,991 gained a drive where no state had parcels and 555 had neither parcels nor a grid drive. The December 26 update adds parcels to 25 areas and retains their 228 sampled cells separately. This leaves 12,661 state and ZCTA pairs without parcels. Across distinct ZCTAs, grid estimates now add a drive in 11,966 areas. [Compare the two layers in San Francisco](https://heartaccess.org/?basis=grid#CA/94102).

Treat 1–4 paired routes (`few_paired_routes`, 2,322 areas) and positive paired coverage below 50% (`low_paired_coverage`, 4,477 areas) as separate cautions. The groups overlap. A blank result with no pairs carries neither flag. Points far from mapped roads can be underrepresented among successful drives.

[TX 77833](datasets/access/grid/2026.12.26/zip/west-south-central.csv) illustrates the difference. Of 820 block points, 352 represented occupied cells and 202 yielded paired drives. The other 150 were beyond the road limit. The two medians were 59.23 and 75.96 minutes. The [housing calculation](datasets/access/housing/2026.12.26/zip/west-south-central.csv) counted 13,034 units, including 10,212 pairs, with medians of 53.43 and 69.43 minutes.

## How the drives are modeled

The [road register](datasets/roads/sources/2026.12.26/road_extracts.csv) identifies 51 U.S. extracts from December 18–19, 2026. The [extractor](datasets/roads/extract.cpp) and [router](services/routing/) use shared OpenStreetMap nodes, road class, speed, access and direction. They allow interstate travel. Endpoint matching requires a suitable segment within 300 meters of an origin and 500 meters of a clinic. Access gaps between a point and the matched segment contribute no time or distance.

Two reverse multi-source Dijkstra searches minimize drive time. Shorter distance breaks a time tie, followed by the lower clinic ID. Miles follow the fastest route. The model omits congestion, parking, turn restrictions, ferries and international roads. It has no calibration against observed patient journeys. It cannot determine demand, quality, referrals, appointment availability or the route from an individual home.

Each destination distribution uses its own successful drives. The over-hour percentage counts trips strictly over 60 minutes. Paired measures use origins with both routes. Parcel extra time uses the difference in whole seconds before rounding to hundredths of a minute. Route coverage and missingness include all eligible origins in the denominator. The model distinguishes missing positions, road matches and connected paths. Blank values stay unavailable. State and national statistics come from underlying observations, so averaging ZIP medians cannot reproduce them.

## Reconstruct the research tables

The [release manifest](releases/2026.12.26/manifest.json) pins the public inputs. The separate [research inventory](releases/2026.12.26/research.json) identifies each normalized Parquet shard, primary key, row count, size, SHA-256 and archive volume. The six December 23 archives and the December 26 San Francisco update contain separate origins and trips. They are stored outside Git and Pages. The first volume includes provenance. The public repository can rebuild the atlas without these archives.

With all seven volumes in one directory, verify their checksums, extract to an empty directory and verify the tables. Run from the repository root with Python 3.11 or later.

```sh
python3 -m services.validation.research --volumes /path/to/volumes
mkdir -p build/research/2026.12.26
for part in /path/to/volumes/HeartAccess-Research-2026.12.23-*-of-06.zip /path/to/volumes/HeartAccess-Research-2026.12.26-delta.zip
do
  unzip -qn "$part" -d build/research/2026.12.26
done
python3 -m services.validation.research --extracted build/research/2026.12.26
```

Start DuckDB in the extracted directory. The [SQL views](datasets/access/views.sql) join each result to its origin. Parcel times and distances use minutes and miles. Census block and grid routes store seconds and meters. Convert by dividing by 60 and 1,609.344 respectively.

```sql
.read views.sql
SELECT count(*) AS records, count(accredited_id) AS paired,
       median(extra_minutes) AS median_extra
FROM parcel_trips WHERE state = 'VA' AND zcta = '22003';
SELECT count(*) AS blocks, sum(housing_units) AS units
FROM block_trips WHERE state = 'TX' AND zcta = '77833';
SELECT count(*) AS cells, count(accredited_id) AS paired
FROM grid_trips WHERE state = 'TX' AND zcta = '77833';
```

With the original December 23 calculation checkpoint, use a fresh output directory and the matching atlas. The checkpoint must include `nat/summary`, `nat/zout` and `block/results`. The research tools require the dependencies in [requirements.txt](requirements.txt).

```sh
python3 -m pip install -r requirements.txt
python3 -m datasets.access.migrate /path/to/study /path/to/atlas/dist build/research/2026.12.23
python3 -m services.validation.roundtrip /path/to/study build/research/2026.12.23
python3 -m datasets.lookups.build --version 2026.12.23
python3 -m services.validation.compare_grid /path/to/study build/site
```

For this migration, every column matched across 581 input files and 70,252,112 parcel and block observations. The independent grid check reproduced all 12,686 grid rows. The public build matched 162 reference JSON feeds across 67,998 rows after accounting for order and the two new caution fields. The source register is built separately from the publisher and selection tables. Public credits omit personal account emails.

For work on the earlier calculation pipeline, `python3 scripts/prepare_checkpoint.py build/compat` assembles the original flat module layout. Use `make routing` for the two C++ programs and `make extract` with libosmium, protozero, zlib and zstd development files for the extractor. Rebuilding from raw sources requires the captured inputs. Historical services and extracts can change or disappear.

## Credits and reuse

The study uses the ACHA directory, U.S. Census Bureau geography and housing, [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under ODbL via [Geofabrik](https://download.geofabrik.de/north-america/us.html), and [GeoNames](https://www.geonames.org/) place names under CC BY. The OpenAddresses catalog helps discover candidate sources. Inclusion in the catalog alone establishes neither study participation nor reuse rights. See [publisher credits](datasets/parcels/sources/2026.12.26/credits.csv) and the [source-specific notices](datasets/parcels/sources/2026.12.26/) before reusing data.
