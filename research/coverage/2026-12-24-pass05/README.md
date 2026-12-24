# December 24, 2026 · Pass 05

Research only. No active acquisition. Parent 35201a21, main 271f3a20, release 2026.12.23, lookup 4ec576e7a1568e79. Preserve published Census origins, grids and graph. All comparisons below use that release. Private sources, individual errors and observations stay out of Git.

## Two sparse counties

**66,217 experimental pairs across 82 ZCTAs, 63 with no published parcel records nationwide.** Those 63 contain 38,914 pairs. A ZCTA approximates a ZIP area. Neither county was completely absent. These are selected lots with a mapped residential building point. They provide no occupancy counts. No new Census housing units or grid cells claimed.

| County | Published parcels | Paired / total Census units | Trial lots | Both routes | No road within 300 m | No path | Trial / new ZCTAs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Travis, TX](tcad.json) | 48 | 548,982 / 562,488 | 48,648 | 48,612 | 28 | 8 | 54 / 44 |
| [DeKalb, GA](dk25.json) | 1 | 320,348 / 326,101 | 17,624 | 17,605 | 0 | 19 | 28 / 19 |

- [Austin TCAD polygons](https://www.arcgis.com/home/item.html?id=6f5f919cf5c948cfaa3b3c326af3fba3) revised Dec 7 UTC. Geographic reference only, approximate boundaries without warranty. [Travis County TNR](https://gis.traviscountytx.gov/server1/rest/services/Boundaries_and_Jurisdictions/TCAD_public/MapServer/0) describes monthly updates. Austin returned 386,682 records across 194 pages and the county returned 389,622 across 195. The county had 2,858 rows with primary keys absent from Austin. Require unique property and geographic IDs on both sides. Of 379,989 eligible primary matches, 12 had inconsistent secondary IDs. Reject 48 invalid geometries. The median and 95th percentile road gaps were 25 and 33 m.
- [DeKalb 2025](https://www.arcgis.com/home/item.html?id=7aa40e4967744cb0abadd6cb0dc23c97) has an April 7, 2026 data edit and July 15 schema edit. Informational use, no warranty. The [county service](https://dcgis.dekalbcountyga.gov/mapping/rest/services/TaxParcels/FeatureServer/0) supplied comparison attributes. 246,602 polygons across 124 pages and 245,755 comparison rows across 123. Remove malformed or duplicated normalized keys on both sides. 245,239 unique matches. Require R3 and status 7 on both, positive 2025 building value and separate residential way evidence. 216,526 keys passed. Reject 894 invalid geometries. Require service ZIP agreement with the point ZCTA. This conservative screen can discard real ZIP/ZCTA differences. Road gaps 28 and 41 m.
- All four inventories matched the advertised counts, distinct object IDs and exact page memberships. Rechecked IDs and exposed revisions after acquisition. Neither secondary county service supplied an edit timestamp. These are cross-source checks, with no proof of unchanged geometry across dates. Keep unmatched records and conflicting vintages quarantined. Hold both trials for source terms review and independent geometry checks.
- The [screen](../paired05.py) requires an explicitly residential OSM way other than a dormitory in just one valid polygon at routing precision, also inside at original precision. Retain lowest qualifying way ID per lot. Check whole county and ZCTA containment, a unique interior positive-housing block and released block ZCTA agreement. Screen against published county IDs, points in lots and state coordinates. No collisions detected. Travis also had zero matching pass 01 positions or overlapping new grid areas. Shifted duplicates remain possible. Counts of exclusion reasons overlap. Detached and house tags dominate both samples.
- [Second route pass](replay.json) reproduced all statuses, destinations, distances, times and gaps on both searches. Baseline replay covered 454,927 TX, 166,964 GA, 284,532 IL and 377,384 CA blocks across this work. Failed searches remain missing.

### Grid protection

[Travis](tcad_grid.csv) would replace 443 paired grid cells with 69 paired lots in eight areas. The largest losses are 78620 (122 to 2) and 78610 (116 to 1). [DeKalb](dk25_grid.csv) would replace 78 with five in 30039 and 30079. Preserve grid visibility in all ten. Even among areas with at least 30 pairs on both sides, median absolute differences in accredited medians were 1.92 minutes in Travis (19 areas, maximum 4.93) and 0.50 in DeKalb (11 areas, maximum 1.68). Different weighting and uneven mapping limit interpretation. Medians suppressed below five parcel pairs.

## Prior holds

**[Will County](will.json)** · Contains information licensed under the Open Geo-Spatial Data License – Will County. [County archive with license](https://webapp.willcountyillinois.com/WebsiteDataStore/WillCounty_Tax_Map_Parcels_LY.zip) and [February-named layer](https://gis.willcountyillinois.com/hosting/rest/services/Hosted/Map/FeatureServer/5). Verified all 282,294 geometries against pass 04's older attribute inventory. Use unique PIN and matching subtype, since GlobalIDs changed. All 72,034 crosswalk points were uniquely inside the older lots and inside November lots in EPSG 3435. Reject 26 with intersection over union below 0.999, including 20 below 0.99. The 72,008 retained lots reproduced 71,781 paired drives, 149 misses and 78 no-path cases. This is **32 fewer pairs** than the original diagnostic including the six prior key exclusions. Never add this subset to pass 04. The independent same-date count remains outstanding. Preserve [60407, 60408 and 60484](will_grid.csv).

**[Santa Clara](components.json)** · Investigated all 528 parcel and 56 block misses with nearby excluded road geometry from pass 04. Reproduced distances, joined graph endpoints on excluded California arcs and scanned retained edges for shared nodes. No shared indexed node or finite clinic label in any affected component. Flags 1 and 2 indicate finite eligible and accredited endpoint times and 4 indicates an indexed connection. All were zero. The largest affected components contained nine nodes for parcels and 16 for blocks. The 56 blocks represent 2,195 units. Do not lower the component threshold or invent a connector. The packed graph lacks original gate and access tags, so the reason for disconnection remains unknown.

## Withheld California geography

**Point hypothesis.** Minimizing total absolute disagreement with all training drives could outperform selecting the point closest to the three median times. The medoid minimizes summed absolute deviations for eligible, accredited and extra seconds, breaking ties by total distance deviations then way ID. Keep one actual origin and its two modeled drives. Compare against Census, nearest to geographic coordinate medians, pass 01 central and pass 03 distance tie on identical blocks. Use pass 04 strict criteria including unanimous destinations. The candidate abstains elsewhere.

| Independent assessor test | Checked / eligible blocks | Census | Geographic | Central | Distance tie | Medoid |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [San Bernardino, source 21](sb.json) | 1,470 / 1,613 | 13.962 | 14.044 | 12.672 | 12.689 | 12.649 |
| [Alameda, source 11](alameda.json) | 1,091 / 1,414 | 11.889 | 11.831 | 10.543 | 10.573 | 10.471 |
| [Sacramento, source 323](sac.json) | 1,012 / 1,386 | 10.413 | 10.577 | 9.452 | 9.439 | 9.428 |

Values are accredited MAE in seconds. References are released class-based assessor points on the same graph, with unique keys and locations, matching interior block and ZCTA and over 63 microdegrees from training points and own Census origin. Exclude prior pass 01 blocks and ways. Shared parcels or map bias remain possible. Average paired controls within blocks then equally across blocks. Uncertainty uses 5,000 paired tract bootstrap draws. The linked results include failures, both destinations, time, distance, extra time, threshold errors, bias, gap agreement and within-50 m rates. No observed trip validation or availability increase.

**Retain central.** Medoid reduced error vs Census by 0.98–1.42 s but gained only 0.023–0.072 s vs central, with all three intervals including zero. It worsened 45 of 154, 52 of 140 and 46 of 121 tracts vs Census respectively. It failed to replicate a clear advantage over the distance tie in Sacramento.

### Joint uncertainty

1. Test whether observed training ranges with one calibrated margin cover both route times for **every paired reference in 90% of blocks**. Use fully routed groups of at least three, allowing disagreement. Calibration uses the ceiling of the 0.9 × (n + 1) order statistic of worst block residuals, rounded up to whole seconds. Los Angeles supplied 56,560 calibration blocks. Its 3-second range margin and 44-second Census radius gave only 54.54% vs 76.32% coverage in San Bernardino and 55.73% vs 83.49% in Alameda. Reject pooled Los Angeles margins. Coverage depends on the number of references and mapped ways.
2. For discordant blocks, the observed set of joint clinic pairs included all paired reference destinations in these tests. Census missed 28.30%, 37.42% and 24.04% by block respectively. Only 5, 32 and 22 discordant blocks were checkable. A set of alternatives has more chances to match than one choice. Keep the default unchanged and test the set on broader geography.
3. **[Fresh Sacramento test](transfer.json)** after that failure. Freeze the larger San Bernardino or Alameda calibration margin within each unit band, separately for both methods. On 1,979 blocks, 219 tracts and 40,010 paired references, range coverage rose from 57.76% with Los Angeles margins to 92.62% (95% interval 90.74–94.23). The newly calibrated Census comparator covered 96.16%. Mean width across the two drives was 91.14 vs 126.45 s, 35.31 s narrower at a cost of 3.54 percentage points. Widths use untruncated bounds. **No promotion** — 50–199 unit blocks reached just 86.68% (398 blocks). For 200+ units the range was wider than the comparator and only 40 blocks qualified. These intervals describe selected modeled locations, with no guarantee for other counties.

## Next work

1. Freeze an independent out-of-state county before testing. Compare unit-band margins with a split by training points per housing unit, controlling for the number of references via deterministic one-per-block sampling as a second target. Require adequate mid-size coverage, compare interval widths at matched coverage and retain discordant abstentions.
2. Check Travis and DeKalb shape persistence against separate same-key geometry exports. Keep the 13 grid exceptions and earlier holds. Recheck Santa Clara APNs only on a new revision. Use dated road extracts with access tags before attributing any disconnection.
3. Riverside's county endpoint still returned non-JSON. [Western Riverside](https://www.arcgis.com/home/item.html?id=076c44db07834f839da9c87b0f5251ac) advertises 616,492 features but covers only a portion. Seek the eastern complement and a full county inventory. Fresno's state tax-rate areas cannot stand in for parcels. Prioritize an untouched no-source county in the pass 01 queue with pinned roads.

## Private replay

HeartAccess-Coverage-2026.12.24-pass05.zip SHA-256
`38a6f535083811eb3f4504ca32d0f019bc337016c59a61c4eedac6ba78156158`.
Verified 1,001 SHA256SUMS entries in the four parents and 823 in this incremental archive. Restore separate roots p1–p5. Follow [pass 04](../2026-12-23-pass04/README.md) for w, release shards, assign and ZCTA boundaries. Use all national parcel shards plus CA access. Dependencies and digests are in the private manifest. Reuse materialized shards. For the short replay copy the private training, control and county count files into an empty staging directory and run interval05, transfer05 and replay05. For the full repeat use fresh directories.

```sh
set -eu
R=research/coverage
D=build/pass05
mkdir -p "$D" replay05 build/bin
cp -r p5/will p5/tcad p5/travis p5/dk25 p5/dk replay05/
python3 -m unittest discover -s "$R" -p 'test_*.py'
python3 "$R/boundaries.py" --cache bounds CA IL GA TX
g++ -O3 -std=c++17 -Iservices/routing "$R/components05.cpp" -o build/bin/components05
python3 "$R/components05.py" p4 replay05 w "$D"
python3 "$R/will05.py" p4 replay05 w "$D"
for n in dk25 tcad; do python3 "$R/paired05.py" replay05 w bounds "$D" "$n"; done
for n in sb alameda sac; do python3 "$R/sb05.py" replay05 w bounds p1/cache "$n"; done
python3 "$R/interval05.py" p4 replay05 w "$D"
python3 "$R/transfer05.py" replay05 "$D"
python3 "$R/replay05.py" p1 replay05 w "$D" "$D"
for f in "$D"/*; do cmp "$f" "$R/2026-12-24-pass05/$(basename "$f")"; done
```

34 tests passed. Repeated model scoring reproduced four aggregate reports and seven private error and interval shards byte for byte. Re-routed all 138,280 screened origins across the three parcel cohorts. For acquisition into a separate private root use intake05.py with the source name then root and will_geom05.py with an empty folder. Revisions or counts that differ require a new inventory. Never refresh in place.

Data © OpenStreetMap contributors, U.S. Census Bureau, City of Austin, Travis County, Travis Central Appraisal District, DeKalb County GIS and Will County.
