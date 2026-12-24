# December 24, 2026 · Pass 07

Research only. Parent 4b7f89a3. Main 271f3a20 pins the build from 78d0ed2a, release 2026.12.23, lookup 4ec576e7a1568e79. No active acquisition. No changes to production data, Census defaults, routing or workflows. All new lot and reference records stay private.

## Chatham County, Georgia

**[39,218 experimental route pairs](chatham.json) across 13 ZCTAs with no published parcel records.** A separate, stricter comparison using mapped residential building points has 3,956 pairs on a subset of the same lots. Never add them. The county has zero released parcels and 134,146 Census housing units including 126,476 paired. No new housing units, occupancy or measured trips claimed.

- [SAGIS](https://www.sagis.org/) [2024 and 2025 assessor digests](https://pub.sagis.org/arcgis/rest/services/OpenData/Parcels/MapServer) and [building footprints](https://pub.sagis.org/arcgis/rest/services/OpenData/Community/MapServer/8). Matched all advertised counts, page memberships and before/after object ID inventories for 122,834, 125,326 and 138,287 polygons (62, 63 and 70 pages). No service edit stamp. Identical inventories cannot rule out in-place edits. The [2025 item](https://www.arcgis.com/home/item.html?id=4468534af02640768b2038f0c2d080d8) allows public use with no accuracy warranty. The [footprint item](https://www.arcgis.com/home/item.html?id=a981c84ab5b24c4b83eb5d3f0e1f130f) has a 2022 catalog update, no explicit license and no verified observation date. Twelve retained lots have a build year after 2021. **Quarantine pending vintage and reuse verification.**
- Normalize PIN separators, preserving letters and leading zeros. Reject malformed and repeated keys including 32 repeated rows in 2024 and 38 in 2025. There are 2,602 current rows absent by key from the earlier roll and 113 in reverse. Require [Georgia R3 residential lot](https://rules.sos.ga.gov/gac/560-11-2/) plus positive building value, plausible build year and five-digit situs ZIP in each digest. R3 alone is insufficient. Require one unique, positive outline ID, matching unique PIN and known status. Test the full outline against all lots, rejecting shared or multiple structures and invalid geometry. Exclude centroids outside at full or routing precision.
- 43,664 links common to both years. Require matching year built, land-use field, outline, centroid and situs ZIP. Twenty remaining polygons missed the 0.999 projected intersection-over-union threshold in EPSG 26917. Of 42,770 entering geography, 42,210 passed. The union of both lots must be inside county and ZCTA and the origin inside one positive-housing block with matching release and source ZIP. ZCTAs approximate ZIP areas. No duplicate origin, key, outline or coordinate collision with released Georgia parcels.
- [Exact replay](check.json) retained 2,977 road misses and 15 no-path results. Median and 95th-percentile matched gaps were 22 and 43 m. The independent OSM check required one explicitly residential way point inside the same outline at both precisions with matching block and ZCTA. Of 4,013 matches, 57 had no road at that point. One more county centroid paired. No destination changes among the 3,956 common pairs. The 95th-percentile absolute difference was one second and four meters for each drive. Shared map sources can agree while both miss the actual entrance.
- Charleston's [land-use service](https://www.arcgis.com/home/item.html?id=c9d729b7203d4360b4383d5199afabbd) returned just 44 features with no parcel key. Distribution restrictions and no parcel crosswalk. Metadata only. The Brazoria lead returned 14,101 features without independent countywide confirmation. No parcel credit for either.

## Grid displacement

[Reconstructed the released selection](support.json) for all 33,300 Georgia, 18,439 South Carolina and 101,768 Texas grid cells using EPSG 6933 and the nearest housing block point to each cell center with block ID as tiebreaker. Verified the complete state cell, ZCTA and selected block key sets before inspecting outcomes. Compare only areas with existing paired grid estimates. Cell counts are distinct within ZCTA. One unmatched cell means the grid has a pair there and the candidate cohort has none.

| Trial | Grid areas | Paired grid cells | Trial pairs in those areas | Distinct paired trial cells | Unmatched grid cells | Areas losing by count / by cells |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Chatham digest](digest_cells.csv) | 13 | 540 | 39,218 | 505 | 130 | 0 / 7 |
| [Chatham stricter subset](corroborated_cells.csv) | 13 | 540 | 3,956 | 194 | 370 | 2 / 12 |
| [Horry](horry_cells.csv) | 16 | 1,382 | 59,114 | 1,896 | 259 | 0 / 3 |
| [DeKalb](dekalb_cells.csv) | 19 | 746 | 13,557 | 271 | 497 | 2 / 19 |
| [Travis](travis_cells.csv) | 44 | 1,806 | 24,884 | 666 | 1,205 | 8 / 44 |

**Keep all grids.** Across the four non-overlapping primary trials, 63 areas passed the old paired-count comparison while having fewer distinct trial cells. Horry's 29575, 29576 and 29577 are newly flagged. In [31302](digest_grid.csv), 260 Chatham pairs occupy 24 cells, only 17 shared with the 58 paired grid cells. The [stricter screen](corroborated_grid.csv) retains seven pairs there. Cells outside the trial county can be part of a shared ZCTA. This tests displacement at display scope, without implying that every unmatched cell contains a home. [Travis whole-union checks](travis.json) excluded zero additional lots. [All prior outcomes reproduced](travis_replay.json).

## Routing and availability

[31411](check.json) accounts for 2,786 of 2,977 Chatham parcel road misses. Of 3,538 trial lots there, 737 paired and 15 lacked a path. Separately, 3,768 of 4,547 Census units there had no indexed road within 300 m. Scanning excluded Georgia arcs found nearby geometry for 2,918 parcel misses and 66 of 107 block misses representing 4,536 units countywide. No component selected within 300 m shared a retained Georgia node or had finite endpoint clinic labels. Largest such component had 156 nodes, below the 200-node cutoff. Packed arcs cannot establish access permissions. Do not lower the threshold or infer a connector.

[Withhold one lot by hashed key per block](availability.json) before examining route status. Among 87 blocks with a Census road miss and trial references, 30 withheld lots paired. Accepting any other paired lot would offer 38 estimates, including 11 where the withheld point had no road. Requiring at least three training lots and every training lot paired gave 21 of 21. Strict support and destination agreement left seven of seven in six tracts. The all-success bootstrap is degenerate. This cannot justify imputation. On 787 strict blocks with paired Census origins, accredited time MAE was 13.72 s for Census, 13.50 for geography, 11.91 for central, 11.80 for medoid and 11.83 for the new gap penalty.

## Five new assessor tests

[535,462 control replays](controls.json) agreed with the release on status, gap, both destinations and both drives including extra time at published precision. Use the [pass 06 protocol](../2026-12-24-pass06/README.md), excluding pass 01 ways and blocks. Use class-based assessor locations with unique keys and coordinates, matching block and ZCTA and over 63 microdegrees from the training points and own Census origin. Restrict to paired Census blocks. These are same-graph spatial comparisons, with no observed trips. Compute paired control errors within block, then average equally across blocks. Intervals use 5,000 tract bootstrap draws. Three-value arrays for changes give the estimate then lower and upper 95% bounds. Tract arrays give total, improved and worsened tracts for the gap method vs the comparator. No multiple-testing correction.

**Point hypothesis.** Add one second per five meters of absolute road-gap disagreement to the previous medoid loss across eligible, accredited and extra time, breaking ties by paired mileage disagreement then way ID. Keep one actual modeled origin. Require three or more fully paired points, half to all of the unit count, unanimous destinations and time and distance spreads within five minutes and three miles. Retain Census on abstention. Geography selects the point nearest the coordinate medians. Values are accredited MAE in seconds.

| County and source | Checked / eligible | Census | Geography | Central | Distance tie | Medoid | Joint | Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [McHenry IL 61](mchenry.json) | 734 / 779 | 12.960 | 11.859 | 10.915 | 10.920 | 10.780 | 10.787 | 10.789 |
| [Williamson TX 160](williamson.json) | 1,326 / 1,555 | 9.813 | 8.886 | 8.167 | 8.175 | 8.115 | 8.127 | 8.131 |
| [Pinal AZ 9](pinal.json) | 263 / 474 | 15.776 | 15.929 | 14.125 | 14.092 | 14.080 | 14.113 | 14.099 |
| [St. Clair IL 63](stclair.json) | 118 / 132 | 9.639 | 9.038 | 8.090 | 8.044 | 8.044 | 8.044 | 8.261 |
| [Richmond GA 50](richmond.json) | 50 / 57 | 14.032 | 15.581 | 13.518 | 13.570 | 13.561 | 13.552 | 13.599 |

Reject the gap penalty. Gap MAE improved 0.35 m vs medoid in Williamson but accredited time lost ground in all five counties. St. Clair regressed by 0.218 s (0.008–0.638). Pinal's signed bias was −2.98 s. In Williamson 46 of 93 tracts worsened vs medoid and 27 improved. With fallback the Pinal Census MAE of 15.67 s fell to only 15.60 s. Reports include both time and mileage errors, destination and one-hour disagreements, failures, 50 m proximity and distance-to-road errors. No availability gain claimed.

**Joint uncertainty hypothesis.** Multiply the pass 06 density-split margin by the square root of 1 + Census gap in meters / 50 + mean training time span in seconds / 120, capped at three. Normalize with the larger of San Bernardino and Alameda 90% order statistics of the residual-to-margin ratios. Freeze before testing McHenry and Williamson. Both drives must cover every paired control within a block. Include training destination disagreements for intervals only. Also sample one control per block before excluding route failures. Widths at approximately matched 90% use test residuals for retrospective comparison only.

| County | Blocks | Census % | Unit bands % | Density split % | Gap and spread % |
| --- | ---: | ---: | ---: | ---: | ---: |
| McHenry | 1,040 | 87.79 | 90.67 | 91.15 | 90.38 |
| Williamson | 2,117 | 92.16 | 95.42 | 95.04 | 94.95 |
| Pinal | 481 | 90.02 | 91.27 | 85.65 | 84.41 |
| St. Clair | 229 | 93.01 | 86.46 | 87.77 | 86.46 |
| Richmond | 126 | 85.71 | 81.75 | 84.13 | 84.13 |

1. Reject the scale change. In the first two counties coverage fell and width grew by 1.28 and 1.54 seconds vs split. Tract-disjoint local scaling of the split covered just 80% of midsize blocks in each.
2. [Fit separate local scales](bands.json) per unit band with at least 40 calibration blocks, otherwise use the county scale. Midsize coverage improved to 90.77% and 91.88% in the two development counties at a cost of 87.45 and 44.75 seconds. Fresh Pinal had only 30 midsize calibration blocks. Fallback left that band unchanged and overall local split coverage was 77.32%. No confirmation.
3. [Fresh St. Clair and Richmond test](envelope.json) following Pinal's undercoverage. Take the larger unit-band or split margin. Coverage rose by 3.06 and 3.97 percentage points over split, costing 14.15 and 12.22 seconds. St. Clair reached 90.83% overall but only 60.87% in 23 midsize blocks. Richmond reached 88.10% overall. Reject promotion.

## Next work

1. Verify vintage and terms for the SAGIS outline layer. Seek a dated second building inventory and audit the 12 later build years and 31411 separately. On the pinned December 18–19 extracts inspect original segment access restrictions before proposing any graph edit. Retain all missing statuses.
2. Keep the [pass 06 holds](../2026-12-24-pass06/README.md), including Horry, El Paso and grid exceptions. Prioritize untouched high-unit counties with compatible roads. Check the current countywide Kent MI or Hidalgo TX roll and avoid municipal subsets. Extend the cell audit to the earlier California and Midwest trials and split unmatched cells by county before considering any substitution.
3. Reserve Hall GA (47) and Rock Island IL (467) for the next test. The wider uncertainty margins missed the target in particular regions. Use separate development counties to test whether tract-level reference scarcity and geographic coverage of training points predict those failures. Include a one-reference outcome, failure rates, matched-width comparisons and medoid as the strongest time comparator. Do not tune on the five counties above and then claim fresh validation there.

## Private restore

HeartAccess-Coverage-2026.12.24-pass07.zip SHA-256
`2c0ba59fcf5b104e613b21a44cc6777ab9067697f431c29cc5598e4d763b2968`.
Verified 3,324 parent entries and 277 entries here. Restore p1 through p7 separately and run sha256sum -c SHA256SUMS in each. Use [pass 06 setup](../2026-12-24-pass06/README.md) for w, assign, boundaries and the checksummed six research volumes. Restore all released parcel shards, access/parcels for GA, TX, IL and AZ, and access/grid for GA, TX and SC under build/research/2026.12.23. Keep all data local. Full replay uses fresh directories. For a shorter repeat copy the private county training, control and JSON files and start at model07. To test live revisions separately, run intake07.py NAME ROOT in new staging for cha24, chatham and structures. Changing revisions or inventories require a new version.

```bash
set -eu
R=research/coverage
D=build/pass07
mkdir -p build/bin "$D"
mkdir replay07
cp -r p7/{cha24,chatham,structures} replay07/
python3 -m unittest discover -s "$R" -p 'test_*.py'
python3 "$R/boundaries.py" --cache bounds GA AZ TX IL
g++ -std=c++17 -O3 -Iservices/routing "$R/components07.cpp" -o build/bin/components07
python3 "$R/chatham07.py" replay07 w bounds "$D"
python3 "$R/check07.py" replay07 w "$D"
python3 "$R/availability07.py" replay07 w "$D"
python3 "$R/travis07.py" p5 p6 replay07 w bounds "$D"
python3 "$R/grid07.py" p6 replay07 w "$D"
names="mchenry williamson pinal stclair richmond"
for n in $names; do python3 "$R/holdout07.py" replay07 w bounds p1/cache "$n"; done
python3 "$R/references07.py" replay07 w "$D"
python3 "$R/model07.py" p5 replay07 w "$D" $names
python3 "$R/bands07.py" replay07 "$D" $names
python3 "$R/envelope07.py" replay07 "$D"
for f in "$D"/*; do cmp "$f" "$R/2026-12-24-pass07/$(basename "$f")"; done
```

54 tests passed. Repeated scoring matched seven reports and 25 private result shards byte for byte. Data © OpenStreetMap contributors, U.S. Census Bureau, SAGIS, City of Austin, Travis County, Travis Central Appraisal District and the prior study sources.
