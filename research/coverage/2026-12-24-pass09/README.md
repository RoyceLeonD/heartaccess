# December 24, 2026 · Pass 09

**Experimental only.** Parent 98af4366. Main 271f3a20 still pins build 78d0ed2a, release 2026.12.23, lookup 4ec576e7a1568e79. No active acquisition. Preserve production, all published grids, the Census default and all missing routes.

## Allegheny County, Pennsylvania

[Inventory and routing](allegheny.json) · [Building check](ways.json) · [Parcel grid comparison](allegheny_cells.csv) · [Building grid comparison](building_cells.csv)

The release has 125 parcel rows in this county. Census separately has 602,095 housing units with 594,373 paired. The experiment yielded **393,498 route pairs**, including 357,467 across 98 ZCTAs with no released parcel records nationwide. These are candidate parcels. No new homes, occupancy or observed trips claimed.

| Source | Count | Screening |
| --- | ---: | --- |
| [2026 assessments](https://data.wprdc.org/dataset/property-assessments) | 584,996 | Complete file, API total, unique PARID. November 30 as-of date throughout, December 1 export. |
| [March 2025 parcel points](https://data.wprdc.org/dataset/parcel-centroids-in-allegheny-county-with-geographic-identifiers) | 585,387 | Complete file and API total. Excluded 1,848 rows with repeated PIN. Rechecked point locations against newer polygons. |
| [December boundaries](https://data.wprdc.org/dataset/allegheny-county-parcel-boundaries1) | 587,066 per download | December 22 GeoJSON and December 23 shapefile matched on all GlobalIDs and municipality codes. CSV index count agrees. |
| [Indexed geometry table](https://data.wprdc.org/api/3/action/datastore_search?resource_id=3f50d47a-ab54-4da2-9f03-8519006e9fc9&limit=0) | 587,044 | All 30 pages, unique ordered IDs and repeat first page. 70 download rows without indexed keys and 48 indexed rows without download keys. |

- Verified four advertised byte sizes and recorded hashes. The shapefile catalog indexes nine archive members. The DBF and decoded rows give its feature total. File and index counts differ by 22. Keep the snapshots distinct. Duplicate key counts were 1,636 in the shapefile and 1,633 in the index. Excluded repeated keys on every side, eight blank or differing export keys, 63 invalid shapes and nonmatching municipality codes. After GDAL ring handling, all 587,003 valid polygon pairs agreed exactly after normalizing vertices in EPSG 2272. The two downloads derive from the same source. Neither proves a separate survey.
- Reviewed the [field dictionary](https://data.wprdc.org/dataset/2b3df818-601e-4f06-b150-643557229491/resource/c665470c-ee72-4f0d-b772-4f09c2145f2a/download/data-dictionary-open-data.csv) and assessment guide. Required residential class and matching single-family, townhouse or rowhouse use code and description, card 1, positive finished area, bedroom, full bath and building value, plausible year and five-digit Pennsylvania situs ZIP. A card can be one of several. No inference of dwelling counts from cards.
- 402,815 qualifying assessments, 402,370 matched across the required inventories, 402,104 with unique interior hits at original and rounded routing precision. Checked all valid polygons, including those screened out for attributes. No prior key or polygon hit among the 125 released records or coordinate collision against Pennsylvania parcels. Required whole polygon inside county and one 2020 ZCTA, point inside a unique positive-housing block, and agreement between situs ZIP, ZCTA and the release. Failures overlap, including 227 county, 5,025 ZCTA containment, 412 block and 3,791 postal disagreements. ZCTA boundaries approximate postal areas.
- Of 393,583 remaining origins across 113 ZCTAs, 58 had no road within 300 m and 27 had no path. Replayed all 278,324 Pennsylvania Census origins and repeated both trial destinations exactly. Paired road gaps had median 25 m and 95th percentile 55 m. 368,744 pairs within 50 m.
- **Keep private.** Assessments and historical points carry CC0 catalog labels. The boundary catalog leaves the license unspecified. The [separate county layer](https://www.arcgis.com/home/item.html?id=ebc3eb6a71dc4a60839b6eb80fa176aa) reports 580,039 records and has use and liability terms. No equivalence assumed. Reconcile dates, ID changes and rights before any promotion. PASDA service unavailable on this attempt. [Greenville SC](https://www.gcgis.org/arcgis3/rest/services/GCGIA/Greenville_Base/MapServer/37) advertised 244,967 tax rows versus 245,065 multipart and 249,464 parcel polygons. Kept only metadata given [data release restrictions](https://www.gcgis.org/website/Docs/CountyCity%20Data%20Release.pdf).

### Spatial coverage

Verified the 41,616 selected Pennsylvania grid keys and checked state sample and paired totals by area against the release. In the 98 overlapping areas, 357,467 pairs occupied 2,154 distinct 1 km cells. Of 2,099 paired grid cells, 310 had no candidate, including 79 with a representative block inside the county. All 98 areas passed the count comparison but 20 had fewer distinct cells and 48 lacked at least one grid cell. The residential-way subset would lose distinct coverage in 36 areas and miss 399 cells. Never replace the grid or add the two trials together.

### Withheld building experiment

[All comparisons](withheld.json) · [Tract test and uncertainty](intervals.json)

Hypothesis: on mapped parcels with explicit improvements, the historical point in the same polygon predicts a residential building's graph result more accurately than a representative point for the block. A parcel-specific estimator uses more information than a block estimator. This comparison does not permit using a parcel location where it is unknown.

- Found 247,985 unique residential way points, one per matched lot in the same block. Among 247,937 common pairs, 226 eligible destinations differed and zero accredited destinations differed. Both trips had 95th percentile absolute differences of 14 seconds and 89 m. Six centroid-only and 19 building-only pairs demonstrate that substituting a nearby point can change reachability.
- Withheld one way per block by stable key hash before inspecting status. For each block, excluded its lot from both peer estimators. Required at least three remaining parcels with all routes, a paired Census baseline, paired target and reference, and more than 63 microdegrees of separation between centroid and building. 7,360 blocks qualified, 5,823 under the additional size, spread and destination rules. In 117 sampled blocks with a Census miss, 114 had both proxies paired. Those blocks stay missing.
- Used 4,158 blocks for calibration and 3,202 in 169 disjoint test tracts. Calibrated a common margin per method on the worse of the two time errors with the finite-sample 90th percentile. Intervals below describe point-proxy error, conditional on matched support and the same road graph. No claim of accuracy against actual journeys.

| Test estimator | Eligible MAE s / mi | Accredited MAE s / mi | Wrong eligible % | Within 50 m % | Joint hit % | Full width s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Census | 16.49 / .132 | 16.65 / .124 | .718 | 75.98 | 91.97 | 94 |
| Geographic median point | 15.08 / .125 | 15.03 / .116 | .781 | 94.41 | 90.72 | 72 |
| Peer time medoid | 12.97 / .116 | 12.89 / .107 | .781 | 95.82 | 91.44 | 62 |
| Same-lot point | 3.92 / .028 | 3.86 / .023 | .187 | 94.82 | 90.63 | 26 |

Accredited MAE improved by 9.03 seconds versus medoid (95% paired tract bootstrap 7.87–10.27 s). All four had zero accredited destination errors on this test. The narrower interval missed 90% near roads, reaching 88.66% for Census gaps at most 50 m versus 96.88% farther away. Only seven test blocks exceeded one minute on either trip for the same-lot point versus 81 for medoid. No method establishes a driveway or actual access.

## Six new housing tests

[Paired replay](controls.json) · [Missing blocks](misses.json) · [Lafayette diagnostic](lafayette.json) · [Paired model contrasts](intervals.json)

Used unchanged published blocks, route labels and clinics. Excluded previously sampled missing-block ways, duplicate assessor IDs and repeated positions. Checked block and ZIP, and separation from the training ways and Census locations. All 206,563 independent assessor controls in paired blocks and 37,518 in missing blocks matched published graph status, gap, both destinations, times, distances and extra time within display rounding. Equal weight per evaluated block. Intervals use 5,000 paired tract resamples within the tested geography.

| Cohort | Blocks | Census | Geographic | Time medoid | Cell-weighted | New rule |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Jefferson MO, Marquette MI, Eaton MI](point_jefferson.json) | 835 | 14.48 | 12.08 | 11.13 | 11.12 | 11.21 |
| [Kendall IL, Kankakee IL, Lowndes GA](point_kendall.json) | 503 | 15.12 | 12.72 | 11.35 | 11.37 | 11.37 |

Accredited MAE in seconds on strict common support. Each method preserves both trips from one point. On the reserved second group, medoid improved by 3.77 s versus Census (2.55–4.98) and 1.37 s versus geographic (0.78–2.12). Its gap to the previous cell-weighted model was inconclusive. With Census fallback elsewhere Lowndes worsened by 0.005 s. Keep defaults unchanged.

1. [Short trips](guard_jefferson.json). To reduce underestimation, penalize short predictions more heavily when the Census accredited trip is at most 30 minutes. This shifted signed bias by +1.05 s and worsened absolute error by 0.077 s (0.009–0.158). Only Jefferson had affected blocks.
2. [Reserved test](guard_kendall.json). Removed directional weighting. Broke exact time-loss ties by absolute road-gap loss before distance. The 66 changed origins increased MAE by 0.020 s (−0.010 to +0.057). No reliable gain.
3. [Initial ranges](range_jefferson.json). Refit pass 08 on pass 06 and calibrate on pass 07 only. Require simultaneous coverage for all paired records, then repeat with one hashed reference. Applying a unit-band minimum below 25% tract support raised only 52 of 1,214 margins. Coverage rose 88.55% to 88.72% for 1.06 s additional width. The single-reference rate did not change.
4. [Reserved ranges](range_kendall.json). Extending the floor to all blocks raised 706 of 872 margins. Coverage rose 92.66% to 97.59% at a 29.72 s width cost. After local calibration on disjoint tracts the 472 held-out blocks fell from 90.68% to 87.71%. Single-reference coverage after local calibration fell from 93.01% to 88.98%. Reject the universal floor. Local results exclude groups with fewer than 40 blocks or five tracts on either side.
5. Availability. Of 2,443 missing blocks with 35,097 housing units, any-success selection offered 369, with 99 mixed and two wholly failed among 338 checked. The strict approach offered 85, with 11 mixed among 83 checked. The three Lafayette failures from pass 08 had no excluded segment within 300 m. Of all 486 Lafayette reference misses, 21 had an excluded segment nearby, all in one isolated two-node component. No relaxed snaps.

## Next work

1. Reconcile the WPRDC rolling index against another dated export by parcel ID and GlobalID, and check source terms and changed lot boundaries. Retain the earlier [holds](../2026-12-24-pass08/README.md). Keep analytical parcel and grid views separate, especially in shared ZIP areas.
2. Check the official Erie PA and Fort Bend TX appraisal layers and their complete rolls. Continue only with verified countywide totals, explicit use evidence and compatible road files. Preserve acquisition receipts and exclusions.
3. Test near-road versus far-road calibration using only development regions. Evaluate the same-lot hypothesis on a new county with independent location evidence before any default decision. Reserve Vermilion IL (17183, 471), Adams IL (17001, 436) and Bulloch GA (13031, 415) for fresh model comparison after checking prior overlap. Keep medoid, geographic and Census baselines and report abstentions.

## Private restore

| File | SHA-256 | Verified entries |
| --- | --- | ---: |
| HeartAccess-Coverage-2026.12.24-pass09.zip | `8c6d69b16aa3669f95478869eea810d0dfc70889b473e220daf431f18b8c5e6f` | 137 |
| HeartAccess-Allegheny-2026.12.24-source09.zip | `f5bb1ded84e030c896aea57d29a96c83d4406acc39b05830e8bf2bfb1850308c` | 7 |

Verified 3,971 parent entries. Unpack each checkpoint separately into p1 through p9 and check SHA256SUMS inside each. Verify manifest inputs, scripts and aggregates. Follow [pass 08 setup](../2026-12-24-pass08/README.md) with the six study volumes, Expansion, Analysis, Routes 1–3 and Census Housing. Restore all parcels and access/grid, and access/parcels for MO, MI, IL and GA. Use the manifest versions, including scikit-learn 1.8.0. The separate raw file is optional for replay. Keep it private, including all unselected columns. To rebuild selected columns run bulk09.py against a separate extraction of the verified raw archive and compare downloads.json. For a new live revision use new staging and inventory09.py only after checking schemas, dates, counts and terms.

```bash
set -eu
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
R=research/coverage
D=again/results
mkdir -p "$D"
mkdir again/p9
for d in p5 p6 p7; do ln -s ../$d again/$d; done
cp -r p9/{indexed,geo.parquet,shp.parquet,assess.parquet,points.parquet} again/p9/
python3 -m unittest discover -s "$R" -p 'test_*.py'
python3 "$R/boundaries.py" --cache bounds PA MI MO IL GA LA
g++ -std=c++17 -O3 -Iservices/routing "$R/components09.cpp" -o build/bin/components09
python3 "$R/allegheny09.py" screen again/p9 w bounds
python3 "$R/allegheny09.py" route again/p9 w "$D"
python3 "$R/corroborate09.py" again/p9 w bounds "$D"
python3 "$R/paired09.py" again/p9 w "$D"
for stage in paired miss; do
  python3 "$R/holdout09.py" again/p9 w bounds p1/cache "$D" "$stage"
done
for names in "jefferson marquette eaton" "kendall kankakee lowndes"; do
  python3 "$R/baseline09.py" again w "$D" $names
done
python3 "$R/guard09.py" again/p9 w "$D" sparse 1800 jefferson marquette eaton
python3 "$R/guard09.py" again/p9 w "$D" all 0 kendall kankakee lowndes
python3 "$R/lafayette09.py" p8 p1/cache again/p9 w "$D"
python3 "$R/interval09.py" again/p9 "$D"
for f in "$D"/*; do cmp "$f" "$R/2026-12-24-pass09/$(basename "$f")"; done
```

68 tests passed. A second staging run from the verified selected columns reproduced all 21 aggregate and 85 private outputs byte for byte. Sources include © OpenStreetMap contributors, U.S. Census Bureau, Allegheny County, Western Pennsylvania Regional Data Center and the original study sources.
