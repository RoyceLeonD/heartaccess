# December 25, 2026 · Pass 11

**Research only.** Parent e3c82853, main 271f3a20, build 78d0ed2a, release 2026.12.23, lookup 4ec576e7a1568e79. Preserve production, the Census default, all grid cells and missing routes. No active acquisition.

## Kent County, Michigan

[Inventory and exclusions](kent.json) · [Parcel vs grid](kent_cells.csv) · [Matched building vs grid](kent_building_cells.csv)

The release contains zero Kent parcels. Of 174,638 screened experimental parcels in 6,608 blocks and 39 ZCTAs, **173,694 have both clinic routes**, including 152,419 across 30 ZCTAs with no released parcel records nationally. The other 943 had no indexed road within 300 m and one had no path. Median road gap 31 m, 95th percentile 111 m, 141,074 paired origins within 50 m. Verified the pinned network and 201,484 Michigan housing blocks, then repeated the parcel assignment exactly. The county's 265,002 Census units, including 251,943 paired units, are a separate population. No occupancy, new units or observed drives inferred.

- [County GIS](https://www.kentcountymi.gov/246/Geographic-Information-System-GIS) and [December 18 GDB](https://gis.kentcountymi.gov/agisportal/sharing/rest/content/items/ce7d5df4608846deaef15c16bb155362?f=json). Matched the advertised 40,252,649 bytes, all 50 archive members, CRC, SHA-256, unique feature IDs and GDB total of 273,292. The tax flag selected 232,317. Row-level tax identifiers can repeat on non-tax road pieces, which remain in the point overlap check.
- [County public layer](https://gis.kentcountymi.gov/agisprod/rest/services/ParcelsPublicView/FeatureServer/0). Retrieved **two 117-page inventories**, in server WGS84 and native coordinates. Both reconciled to 232,441 advertised features, before and after sorted IDs and exactly matching selected attributes. All 40,978 internal OBJECTID gaps were absent from the advertised list. The service item ID is stable but is not an edit timestamp. No transactional snapshot or same-day assessment provenance established.
- Required the 12-digit 41-prefixed PPN text, numeric PPN and unhyphenated PNUM to agree. Excluded all 3,028 repeated tax rows in each. Usable key differences were 19 monthly-only and 143 service-only. The service class count of 185,977 matched the separate count query. Required [Michigan improved residential class 401](https://www.michigan.gov/taxes/iit/tax-guidance/credits-exemptions/hptc/homeowners/property-class-codes) in both and excluded condos, common elements, hydro, rail and right-of-way flags. This classification supports a parcel candidate, without identifying a home or entrance.
- **Failed geometry check.** Comparing the service's WGS84 output to the transformed GDB produced median polygon intersection over union of 0.9233. No matched records passed both geometry limits. Kept this output for diagnosis. Re-requested the native coordinates and applied the same transformation to both inputs. Median overlap rose to 0.999999. Kept 178,669 of 178,680 matched records at overlap ≥0.995 and Hausdorff distance ≤0.000005 degree. No threshold relaxation or fitted translation. Absolute position still needs independent verification.
- Projected centroids must lie inside exactly one valid polygon of each inventory before and after rounding. Excluded repeated coordinates and tested statewide released coordinate collisions. Required county and ZCTA containment of the polygon union, unique point in a positive-housing Kent block, agreement with released block ZCTA and both property ZIP fields. 88 county, 2,091 ZCTA, 179 block and 1,384 property ZIP failures can overlap. ZCTA boundaries approximate postal geography.
- Keep sources quarantined for vintage, unmatched tax accounts, absolute location and reuse review. County open-data records state accuracy and fitness limitations. No redistribution permission assumed. Raw sources, address data and observations are private.

**Keep the grid.** In the 30 overlapping state and ZCTA areas, 2,179 distinct trial cells intersected only 1,257 of 1,736 existing paired 1 km equal-area cells. Replacement would lose 479 cells in 25 areas, including 51 inside and 428 outside Kent. Nine areas had fewer distinct cells and five of these passed a naive pair-count check.

## Location tests

The same-lot hypothesis predicts that the screened centroid approximates a separate location on that lot more closely than a neighborhood point. All tests use the pinned graph. Errors are against modeled proxy routes. The two reference sets have disjoint parcel keys.

- [Mapped buildings](kent_ways.json). One unique residential OpenStreetMap way point within both inventories, in the same block. 41,866 matches, 41,800 common pairs. Eligible destination differed 29 times and accredited destination never differed.
- [County address points](addresses/kent_ways.json). [December file](https://gis.kentcountymi.gov/agisportal/sharing/rest/content/items/0004966a46154bf8833b08f84bbe1792?f=json), 5,270,029 bytes, 256,810 rows matching the feature count. Required one point in the parcel, Kent County, no unit label, agreement on block and exclusion of the mapped reference lots. No address strings used. Of 129,163 matches, 128,198 had both pairs, 102 routed only at the centroid and 221 only at the address. Eligible destination differed 43 times. These points share county provenance with the parcels and need not represent entrances.

Stable hash sampling picked one reference per block before outcome screening. Each comparison required separation from the centroid by more than 63 microdegrees, common availability and at least three fully paired other lots. The geographic comparator picks the point nearest the coordinate medians. The medoid minimizes total absolute discrepancies in both times and their difference. Only the same-lot estimator knows the actual lot.

| Accredited MAE in seconds | Blocks | Census | Geographic | Medoid | Same lot | Reduction vs medoid, tract 95% interval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Mapped point](kent_withheld.json) | 916 | 17.49 | 16.27 | 13.53 | 2.15 | 11.38 [9.71, 13.36] |
| [Address point](addresses/kent_withheld.json) | 2,861 | 22.14 | 18.03 | 15.53 | 2.97 | 12.56 [10.88, 14.23] |

Eligible MAE on the same lot was 2.21 and 2.96 s. Eligible / accredited distance MAE was 0.0138 / 0.0120 and 0.0178 / 0.0186 mi. Mean absolute gap error fell from 37.30 to 11.17 m and 48.35 to 14.85 m. The pass 09 uniform ±13 s margin covered both times in 95.31% and 93.46%. The near/far split reduced coverage to 93.67% and 90.95%. Retain uniform margins as a reference. Neither proxy supports inferring an individual drive.

## Routing uncertainty

[Equal-budget comparison](warnings.json) · [Kent buildings](kent_shadow.json) · [Kent addresses](addresses_shadow.json) · [Erie](erie_shadow.json) · [Fort Bend](fortbend_shadow.json)

Test whether two almost equally close roads with conflicting route labels identify sensitive matches better than a large road gap alone. The diagnostic compiles a separate executable from the exact pinned assign source, skips the primary edge on a second search, keeps travel direction and the 300 m cap, and checks every primary result field. Flag only paired primaries whose nearest different indexed edge is within 10 m of the primary gap and fails to pair, changes either destination or differs by at least 60 s on either route. No reassignment. A different edge could be a segment of the same street.

On common pairs, compare the flags with the same number of largest road gaps. The event is a centroid vs reference difference of at least 60 seconds on either time. Tract bootstrap intervals condition on the selected reviews.

| Reference | Reviews | Events | Found by gap | Found by warning | Recall gain in percentage points, 95% interval |
| --- | ---: | ---: | ---: | ---: | ---: |
| Erie buildings | 44 | 25 | 4 | 18 | 56.0 [−50.0, 87.5] |
| Fort Bend buildings | 110 | 31 | 2 | 22 | 64.5 [30.8, 81.6] |
| Kent buildings | 91 | 37 | 4 | 16 | 32.4 [10.7, 52.8] |
| Kent addresses | 317 | 383 | 16 | 78 | 16.2 [10.8, 22.5] |

The Kent address review also found 21 of 43 destination mismatches compared with two by gap. The warning improved event capture in 36 tracts and worsened it in four. It still missed 305 events and 239 flagged cases had no minute-level difference. Keep this as an experimental review priority only. Check transfer outside Michigan before adopting a warning.

## Housing tests

[Paired blocks](controls.json) · [Missing blocks](misses.json) · [Kent reverse check](kent_other.json)

Replayed 38,272 assessor controls in paired blocks and 15,999 in missing blocks across Union GA, Midland MI and Antrim MI. Status, road gap, clinic IDs, both distances, times and extra time matched within released precision. Among 769 missing blocks with 15,126 units, four met strict support and one had mixed availability. Similarly, 162 of 501 Kent blocks lacking an indexed road at the Census point had both paired and unpaired parcel outcomes. No missing block receives an inferred route.

**Hypothesis.** Distinct occupied 100 m cells per mapped point, geographic dispersion, mapped-to-unit ratio, mapped count, nearest distance to Census and time spread can indicate where a paired medoid helps. Fit a shallow boosted absolute-loss model on 4,198 prior blocks from passes 08 and 09. Train on the reduction in mean paired time error plus mean paired distance error converted at 15 m/s for scoring only. Calibrate uncertainty on 359 pass 10 blocks. Evaluate fresh counties with at least three fully paired mapped origins and one paired control. Keep Census unless predicted gain exceeds one second-equivalent, mapped count does not exceed units, destination pairs are unanimous and agree with Census, time spreads are at most five minutes and distance spreads at most three miles. The simpler rule omits predicted gain. All choices preserve a single observed pair of graph routes.

| Accredited MAE in seconds | Blocks | Census | Geographic | Time medoid | Cell weighted | Worst discrepancy | Simple rule | Learned rule |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Three held-out counties](decision11.json) | 92 | 52.18 | 43.97 | 43.03 | 42.92 | 43.21 | 42.18 | 42.35 |
| [Kent other lots](decision12.json) | 974 | 19.62 | 20.03 | 18.57 | 18.34 | 18.79 | 18.59 | 18.71 |

- Three counties, 19 tracts. The learned rule switched 37 blocks. Eligible MAE fell from 52.17 to 43.77 s, distance errors from 0.383 / 0.370 to 0.343 / 0.343 mi. Mean absolute road-gap error fell from 64.69 to 37.76 m. Accredited bias improved from +31.15 to +9.65 s. Gains were concentrated beyond 50 m (13.93 s vs 1.35 s near). Only Antrim's county-level accredited improvement excluded zero. With Census fallback across 2,133 assessed paired blocks, the 9.83 s gain shrank to 0.424 s [0.148, 0.771].
- Kent stress test. Excluded matched way lots and required control separation from training and Census points. Using mapped points for training support and separate parcel centroids for reference, the learned rule switched 221 blocks. It beat geographic by 1.32 s [0.50, 2.11] but trailed cell weighting by 0.37 s [−0.38, 1.15]. Accredited bias remained +7.94 s. With Census fallback over 5,385 assessed blocks, gain vs Census was 0.165 s. Destination agreement by design preserved baseline errors, including 1.60% eligible mismatches on these 974 blocks.
- **No default change.** The added selection model failed to consistently beat the simpler rule or previous models. [Transferred uniform margins](width_11.json) for the learned rule covered all paired reference times in only 70.65% of the three counties' test blocks. Scaling with half the earlier spatial range width raised coverage to 88.04% while widening mean full width from 230 to 328 s. In [Kent](width_12.json) the same scale achieved 95.79% at 148 s. The 90% target still fails across geographies. The earlier spatial range results remain separate in [three counties](range_union.json) and [Kent](range_kent_other.json).

Each evaluated block has equal weight in the housing comparison. Intervals use 5,000 tract resamples, conditional on the fitted models. These exploratory contrasts do not adjust for multiple tests or estimate clinical travel behavior.

## Next work

1. Keep Kent on hold until an additional dated tax inventory reconciles the 19 and 143 unique-key gaps, the datum discrepancy and any updated classes. Compare controls with independent entrance locations if a suitable official source exists. Do not infer occupancy from class, address or an OSM tag.
2. [Gwinnett GA](https://www.gwinnettcounty.gov/government/departments/information-technology-services/geographic-systems/gis-browser) has a county map but the parcel service returned HTTP 403 here. [Hidalgo TX](https://www.hidalgoad.org/data-downloads) has a portal and both 2025 and 2026 [state inventories](https://geographic.texas.gov/stratmap/land-parcels) list county files. Both state download links returned HTTP 403. No partial sample used. Check an official downloadable release on the next pass. Check prior logs for Genesee MI (183,087 units) and St. Charles MO (161,144 units) as alternatives with study graphs. Carry forward [pass 10 holds](../2026-12-24-pass10/README.md).
3. For the missed routing events, test whether the nearest different edge is just another part of the same road. Compare a junction-aware flag with the frozen warning and a gap-only ranking. Reserve Georgia 13009 (413), 13299 (434), 13069 (416) and Michigan 26011 (485) subject to overlap and support checks. Geographic coverage and dispersion alone did not justify a learned default. Test a simpler approach retaining the destination agreement rule, with distance error and minimum per-region uncertainty coverage as explicit criteria. Keep fresh tests separate from passes 08–11.

## Private restore

| File | SHA-256 | Verified entries |
| --- | --- | ---: |
| HeartAccess-Coverage-2026.12.25-pass11.zip | `5a66e3944fbe602e010427ae12270b9ad6bd7852aa071b11eec246b595887a3b` | 62 |
| HeartAccess-Kent-2026.12.25-source11.zip | `6934d825904e81f6ba554016d2827a42feed810c474d456418105989e3099a21` | 268 |

Verified 4,344 parent entries. Restore as in [pass 10](../2026-12-24-pass10/README.md) with the six study volumes, ACHA-Expansion, Analysis, Routes 1–3 and Census Housing. Use separate p1 through p11 folders. Verify each archive hash, then SHA256SUMS and the pass 11 manifest inputs, code and aggregates. Use the recorded environment and pinned assign executable. No live access required. The separate raw archive is optional for rebuilding the three materialized geometry tables. In fresh staging with its contents run county11.py bulk, service and normalize respectively with the extraction directory as the second argument. For future revisions freeze new counts and dates in separate staging. kent11.py collects the WGS84 series and native11.py checks the second inventory against it.

```bash
set -eu
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
R=research/coverage
D=again/results
P=again/p11
mkdir -p "$D/addresses" "$P/addresses"
for p in p1 p5 p6 p7 p8 p9 p10; do ln -s ../$p again/$p; done
cp -r p11/{dec.parquet,common.parquet,service.parquet,address.zip,leads} "$P/"
python3 -m unittest discover -s "$R" -p 'test_*.py'
python3 "$R/boundaries.py" --cache bounds MI GA
python3 "$R/county11.py" screen "$P" w bounds
python3 "$R/county11.py" route "$P" w "$D"
for f in dec common kent screen; do ln -s ../$f.parquet "$P/addresses/$f.parquet"; done
for sub in '' /addresses; do
  python3 "$R/corroborate11.py" "$P$sub" w bounds "$D$sub"
  python3 "$R/paired11.py" "$P$sub" w "$D$sub"
done
python3 "$R/ambiguity11.py" again w "$D" erie fortbend kent addresses
python3 "$R/warning11.py" "$P" "$D"
for stage in paired miss; do python3 "$R/holdout11.py" again w bounds "$D" "$stage"; done
python3 "$R/holdout11.py" again w bounds "$D" baseline union midland antrim
python3 "$R/support11.py" again w
python3 "$R/abstain11.py" "$P" "$D"
python3 "$R/transfer11.py" "$P" "$D" 11
python3 "$R/reverse11.py" again w "$D"
for f in "$D"/*.{json,csv} "$D"/addresses/*; do cmp "$f" "$R/2026-12-25-pass11/${f#"$D"/}"; done
```

85 tests passed. From the verified materialized inputs, a second staging run matched all 27 public aggregate files and 54 private outputs byte for byte. Sources include Kent County, Michigan, the U.S. Census Bureau, © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) and the pinned study sources.
