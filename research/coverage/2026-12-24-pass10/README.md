# December 24, 2026 · Pass 10

**Experimental only.** Parent 8fd72a8a. Main 271f3a20 still pins build 78d0ed2a, release 2026.12.23, lookup 4ec576e7a1568e79. No active acquisition. Keep the Census default, grid and every published route status unchanged.

**308,496 parcel candidates have both routes.** Of these, 223,739 are in 52 ZCTAs with no released parcel records nationwide. ZCTAs approximate ZIP geography. No additional homes, occupancy or observed drives are counted. All source records and observation shards remain private and quarantined.

## Coverage and evidence

| County | Released parcels | Census units | Census units paired | Screened parcels | Both routes | Within 50 m, paired | Pairs in new areas |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Fort Bend TX](fortbend.json) | 109 | 277,910 | 269,938 | 244,758 | 242,791 | 230,170 | 160,129 in 23 |
| [Erie PA](erie.json) | 0 | 119,791 | 108,022 | 65,804 | 65,705 | 56,503 | 63,610 in 29 |

### Fort Bend

[Certified GIS](https://www.fbcad.org/gis-data/) and [roll exports](https://www.fbcad.org/certified-and-supplements-reports/) from Fort Bend Central Appraisal District.

- The certified 2026 archive has 917 entries, latest member July 9. File geodatabase counts, decoded geometries, DBF and SHX counts agreed at 385,212 CAMA and 388,182 lot features. Excluded 32 and 36 invalid geometries respectively. The GDB reader required curve linearization. With Arrow disabled, both layers could be decoded. Required topological equality across layers.
- December 1 residential segments numbered 1,533,850. December 10 exports had 442,169 properties and 309,831 improvements. These are member dates and complete file counts. Verified exact download lengths, hashes, CRCs, ID uniqueness where expected, residential tax years and cardinality. An independent certified residential total for the same vintage remains outstanding. The December roll and July geometry have different coverage.
- Required agreement on property ID, quick reference and property number. Excluded all copies of repeated keys. Required residential A1 land and building codes, positive improvement and living area, consistent class, year and square footage, one residential improvement and an active RR main segment with bedrooms and area. Excluded explicitly incomplete records. Blank completion fields do not establish occupancy or completion. Of 273,795 joined December records, 86 lacked a certified quick reference. The three-key join to qualified CAMA retained 272,152.
- Checked lot identifiers and nonblank situs fields, unique interior at original and rounded precision in both layers, 91 prior-key or prior-point lot collisions and all Texas coordinate collisions. Required current situs ZIP to agree with ZCTA and block assignment. 8,663 failed postal agreement, including blocks missing from the housing file. The GIS page includes warranty limitations and confidentiality provisions. Hold for comparable dates, independent totals, suppressed records and reuse review.

### Erie

[County tax parcel layer](https://gis.eriecountypa.gov/server/rest/services/Hosted/TaxParcel049_Final_WFL1/FeatureServer/1) and [public layer](https://gis.eriecountypa.gov/server/rest/services/Hosted/TP049_PublicM/FeatureServer/0). Portal edit dates were September 2 and December 18 UTC. They do not establish assessment effective dates.

- Retrieved 57 ordered pages per layer. Exact count queries, ID inventories before and after, stable edit stamps and decoded page IDs agreed at 113,168 and 112,682. No FID gaps. FID is a page key only. Excluded 126 and 123 malformed tax pins, 26 and 38 repeated valid-pin rows, and 31 and 34 invalid shapes. Among usable unique pins, 957 were older-only and 459 newer-only.
- Required R, R-10, SINGLE FAMILY, positive building value and positive recorded square footage. Of 69,415 eligible, 69,366 matched by pin, 68,592 agreed on square footage. No exact topological matches across the two services. Required normalized vertices within 0.000001 degree and relative area difference below 0.1%, leaving 67,019. Both polygons must contain the centroid before and after rounding. Test the union for county and ZCTA containment. No independent situs ZIP on these layers. Owner mailing ZIP is never a substitute.
- [County GIS](https://eriecountypa.gov/geographic-information-system-gis/) describes public map access. Service item terms were empty or placeholders. The [separate data request](https://eriecountypa.gov/wp-content/uploads/2026/06/GIS-AND-CAMA-DAT-REQUEST-2026.pdf) does not establish reuse rights for these endpoints. Hold for terms, vintage reconciliation, postal evidence and geometry precision.

Both screens require a unique rounded point inside a positive-housing block of the target county, county and ZCTA containment of the parcel, and agreement with the released block ZCTA. Exclusions can overlap. Centroids are projected area centers, with no relocation to a road or assumed dwelling.

## Routing and the grid

Verified graph files and replayed all 454,927 Texas and 278,324 Pennsylvania baseline blocks. Both parcel runs repeated exactly. Each matched origin keeps the eligible and accredited destinations, time and distance together. Fort Bend had 1,323 without an indexed road in 300 m and 644 without a path. Erie had 99 without a road.

[Independent segment audit](proximity.json) reproduced the 300 m decision and rounded gap for every county Census point, parcel and matched building. At all 644 Fort Bend parcel path failures the nearest retained segment had a labeled endpoint but travel direction excluded all usable labeled ends. This also occurred at 24 of 25 Fort Bend Census path failures. Do not reverse one-way travel. Of the no-road parcels, 228 and 19 respectively had an excluded segment in 300 m. Those excluded components had at most six and three nodes. Among paired parcels, 530 and 124 had an excluded segment closer by more than half a meter. Only 34 and 51 of these had paired building comparisons. There is insufficient evidence to reassign them.

| Paired grid overlap | Areas | Released cells | Matched cells | Unmatched inside / outside county | Fewer distinct trial cells | Hidden by pair count |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Fort Bend](fortbend_cells.csv) | 23 | 1,298 | 819 | 97 / 382 | 8 | 7 |
| [Erie](erie_cells.csv) | 29 | 1,151 | 913 | 96 / 142 | 5 | 3 |

In **45 of 52** areas replacement would drop at least one paired 1 km grid cell. Even with enough parcel pairs, ten areas have fewer distinct cells. Preserve all 717 unmatched cells. Compare the same state, ZCTA and EPSG:6933 cell. The separate [Texas](fortbend_building_cells.csv) and [Pennsylvania](erie_building_cells.csv) mapped building subsets are much sparser.

## Location validation

The pass 09 hypothesis was that the point on the same lot predicts a withheld mapped building's graph route better than a representative peer. A building point is a proxy on the same graph. This tests origin sensitivity, with no independent trip observations.

[Fort Bend matches](fortbend_ways.json) and [Erie matches](erie_ways.json) required a unique mapped residential way point on a screened lot and agreement on block. There were 9,811 and 15,181 common pairs. Three additional way points routed where the parcel did not. Eligible clinic differed eight times in Texas, accredited destination never differed across common pairs.

Select one mapped observation per block by a stable hash before testing outcomes. Exclude its lot from all peer methods. Require more than 63 microdegrees of separation from its centroid, at least three fully paired peers and common route availability. Geographic selects the peer closest to the coordinate medians. The time medoid minimizes summed absolute differences for both travel times and their difference, breaking ties by distance. The same-lot estimator has information unavailable to generic housing predictions.

| Accredited MAE in seconds | Blocks / tracts | Census | Geographic | Medoid | Same lot | Reduction vs medoid, 95% interval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Fort Bend](fortbend_withheld.json) | 128 / 46 | 25.22 | 24.06 | 21.59 | 2.27 | 19.32 [14.97, 24.37] |
| [Erie](erie_withheld.json) | 586 / 53 | 18.29 | 15.22 | 13.90 | 1.75 | 12.16 [10.08, 14.70] |

Same-lot eligible MAE was 1.98 and 1.56 s. Eligible / accredited distance MAE was 0.0168 / 0.0145 and 0.0094 / 0.0155 miles. Absolute road-gap error fell from 32.95 to 8.16 m and 44.76 to 10.97 m. One eligible destination mismatch remained in Texas. Results held for near and far strata and stricter peer screens. Among 902 and 1,154 sampled blocks before filtering, 21 and 59 lacked Census pairs. Both proxies routed in 17 and 56 of those. Preserve missing Census routes.

[Uncertainty transfer](lot_transfer.json) calibrated the larger of two absolute time errors on 7,360 pass 09 blocks. A uniform ±13 s same-lot margin covered both times in 94.53% and 96.59%. Splitting at a Census road gap of 50 m gave ±14 s near and ±5 s far, reducing mean width by 5.03 and 5.89 s with coverage of 93.75% and 93.86%. The peer medoid split still covered only 77.34% in Texas. These are empirical results on selected locations.

## Housing model decisions

[Control replay](controls.json) matched 103,587 released assessor controls in paired blocks and [23,708 more](misses.json) in missing blocks, including status, gap, destinations, extra time and displayed precision. For 3,470 missing blocks with 29,172 units only 15 met strict mapped support. Fourteen had controls, five with mixed availability. Do not fill them.

Compare equal-weight block means on identical strict support. At least three mapped origins, all paired, between half and all of the unit count, unanimous destinations and spreads at most five minutes and three miles. Report signed bias, near-road match, absolute gap error, extra time, both time and distance errors and destination changes in the linked tables. Intervals resample tracts 5,000 times with fitted parameters fixed. No multiple-comparison adjustment.

1. Test whether minimizing the sum of each peer's worst discrepancy across both times and distances protects the paired estimate. Convert distances to seconds at 15 m/s for loss only. Keep both routes from a single mapped origin.
2. The pilot showed nearer Census points beating the medoid on accredited time, while the cell-weighted model did well farther away. Freeze a rule keeping Census within 50 m and using inverse-root cell weighting elsewhere. Evaluate on Henry, Hillsdale and Emmet without fitting on their outcomes.
3. Reverse the location experiment in the two new parcel counties. Predict different lots using matched mapped ways only. Remove all mapped training lots and exclude references within 63 microdegrees of a training point or the block point. This is a secondary stress test with selected mapping coverage.

| Accredited MAE, seconds | Blocks | Census | Geographic | Medoid | Cell-weighted | Worst discrepancy | 50 m rule |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Vermilion, Adams, Bulloch](transfer_vermilion.json) | 71 | 16.06 | 15.07 | 14.09 | 13.96 | 14.15 | 13.57 |
| [Henry, Hillsdale, Emmet](transfer_henry.json) | 142 | 13.50 | 12.00 | 11.26 | 11.23 | 11.19 | 12.08 |
| [Different lots](transfer_bend_other.json) | 210 | 15.04 | 17.22 | 16.07 | 16.12 | 16.26 | 15.87 |

- On the reserved group the worst-discrepancy rule improved by 2.30 s vs Census and 0.81 s vs geographic. The 0.04 s gain vs cell weighting was inconclusive (candidate minus previous −0.45 to +0.15 s). Eligible MAE fell from 13.49 to 11.18 s, accredited distance MAE from 0.0971 to 0.0842 miles, gap error from 33.11 to 16.34 m. Accredited bias moved from +3.67 to −0.71 s. No destination mistakes on that restricted sample. Only four Henry blocks qualified.
- **Reject the 50 m rule.** It worsened accredited MAE by 0.82 s vs medoid [0.21, 1.95], including 1.65 s in Emmet. The different-lot experiment favored Census on average in both counties. [With unchanged Census fallback](fallback.json) the worst-discrepancy gain shrank to 0.107 s across 3,068 reserved assessed blocks, and reversed to a 0.028 s loss on 9,325 different-lot blocks. No default change.
- [Pilot](range_vermilion.json), [reserved](range_henry.json) and [different-lot](range_bend_other.json) ranges assess both routes across all paired references and one hashed reference separately. Fit near/far multipliers on pass 09 only. On 225 reserved blocks the all-reference spatial model covered 88.89% at 122.59 s mean width. The split achieved 89.33% at 132.13 s, one extra block. Single-reference coverage fell from 89.33% to 86.67%. Reject the split for housing.

## Next work

1. Preserve the [earlier holds](../2026-12-24-pass09/README.md). Reconcile Erie pins with an independent dated residential roll and situs ZIP. Check Fort Bend completion, suppression and certified totals against a matching roll. Inspect directional access and endpoint labels on Texas path failures before considering any match change.
2. Check previous acquisition logs first for Gwinnett GA (13135, 330,569 units, 107 released parcels), Hidalgo TX (48215, 294,902 units, zero) and Kent MI (26081, 265,002 units, zero). All have state files in this study. Recheck network digests before testing. Keep El Paso quarantined.
3. The 50 m cutoff failed and mapped samples did poorly on other lots. Test whether coverage of distinct cells and geographic dispersion predict when to abstain. Train on earlier geography only. Reserve 13291 GA (source 433), 26111 MI (487) and 26009 MI (484) after checking overlap. Require full-fallback benefit against Census, geographic, medoid and cell weighting, including the missing-support audit. Do not reuse pass 10 as fresh geography.

## Private restore

| File | SHA-256 | Verified entries |
| --- | --- | ---: |
| HeartAccess-Coverage-2026.12.24-pass10.zip | `bd0a2a53fbe139ad593fd6cc5a1f1687d9e9ffcd533012c5994e2b18c4edf6a8` | 236 |
| HeartAccess-FortBend-2026.12.24-gis10.zip | `39189352f731efa752e7a456b5cee121d4d64e699bd72028b350d74f977e38e8` | 3 |
| HeartAccess-FortBend-2026.12.24-roll10.zip | `65bf87b685a40a9342a2f1d8bf00bc045d3c4ce66304f69164711204a89a9e4c` | 4 |

Verified 4,108 earlier entries. Follow [pass 09 restoration](../2026-12-24-pass09/README.md) with all six study volumes, Expansion, Analysis, Routes 1–3 and Census Housing. Restore all parcel and grid inputs and access/parcels for IL, MI and GA. Unpack passes separately in p1 through p10. Verify SHA256SUMS inside each and the inputs, code and aggregate hashes in the manifest. Use the recorded versions and compiled assign binary. No live acquisition needed. The two raw archives are optional. In separate private staging, fort10.py rebuilds selected fields from cert.zip, props.zip and res.zip. For a future revision use fresh staging and recheck totals, revision stamps and terms before using erie10.py.

```bash
set -eu
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
R=research/coverage
D=again/results
mkdir -p "$D" again/p10/pa
for d in p1 p5 p6 p7 p9; do ln -s ../$d again/$d; done
cp -r p10/{erie,second,CamaSummary.parquet,Tier1Lot.parquet,Improvement.parquet,Property.parquet,res.parquet} again/p10/
python3 -m unittest discover -s "$R" -p 'test_*.py'
python3 "$R/boundaries.py" --cache bounds PA TX IL MI GA
g++ -std=c++17 -O3 -Iservices/routing "$R/proximity10.cpp" -o build/bin/proximity10
for item in screen10:p10 county10:p10/pa; do
  f="$R/${item%:*}.py"
  p="again/${item#*:}"
  python3 "$f" screen "$p" w bounds
  python3 "$f" route "$p" w "$D"
  python3 "$R/corroborate10.py" "$p" w bounds "$D"
  python3 "$R/paired10.py" "$p" w "$D"
done
for stage in paired miss; do python3 "$R/holdout10.py" again w bounds "$D" "$stage"; done
for names in 'vermilion adams bulloch' 'henry hillsdale emmet'; do
  python3 "$R/holdout10.py" again w bounds "$D" baseline $names
  python3 "$R/risk10.py" again "$D" 15 $names
done
python3 "$R/cross10.py" again w "$D"
python3 "$R/proximity10.py" again/p10 w "$D"
python3 "$R/finish10.py" again/p10 w "$D"
for f in "$D"/*; do cmp "$f" "$R/2026-12-24-pass10/$(basename "$f")"; done
```

78 tests passed. Fresh staging reproduced 32 aggregate files and all 87 private outputs byte for byte from 123 staged inputs. Sources also include © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), U.S. Census Bureau and the pinned study sources.
