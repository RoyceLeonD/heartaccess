# December 25, 2026 · Pass 15

**Private candidates only. No active acquisition.** Keep all published parcel, Census housing and grid outputs unchanged. Brazoria TX now has 40,198 paired routes in the conservative trial. All remain quarantined. No estimator or review policy is ready to promote.

Started at e74b242b on research/coverage and 271f3a20 on main. Release 2026.12.23, build 78d0ed2a, lookup 4ec576e7a1568e79. Restored 14 checkpoints and the Jefferson KY companion with 5,309 internal checksums. Verified the pass 14 manifest against 173 input, 156 code and 35 aggregate hashes including the six study volumes, Expansion, Analysis, Routes 1–3 and Census Housing. No concurrent pass found. All results below use the frozen graph and clinic labels. Texas assignment replays reproduced 454,927 original block records. Each pair contains time, distance and destination for both eligible and accredited care.

## Parcel evidence

[Brazoria Central Appraisal District](https://brazoriacad.org/public-gis-and-property-data-downloads/) lists its information as public domain, without warranty and subject to change. Keep linked exports private pending separate review. Verified advertised sizes, digests and all ZIP member CRCs on June 9 and September 9 polygons, the September dissolved layer and July 23 certified roll. SHX, DBF and reader counts match at 280,274, 280,818 and 177,257. There are no separate certified parcel geometry totals. The district's layout and header agree with version 8.0.0.34. The 157 advertised entity counts, including 30 zeros, reconcile exactly to 1,930,865 unique entity and property combinations. The county has 251,835 records in a 252,098-property export. The 260,921 improvement and 775,727 detail rows have unique composite keys.

[Audit](audit.json) found 1,495 improvements outside the property file on 867 keys, including 1,181 A1 rows. No orphan detail or admitted orphan improvement. September has 25,012 nonpositive IDs, 133,353 repeated PID rows, 5,087 absent GlobalIDs and 166 rows with repeated non-null GlobalIDs. Exclusions overlap. 1,616 A1 properties lack a September polygon. The reader reported ring ordering and polygon organization warnings. Reject nonpolygonal, invalid and zero-area features after decoding and transformation. Excluded 41 invalid June, 45 September and 289 dissolved features. The geometry checks apply to decoded features. Inventory checks alone cannot establish full coverage.

Require county and district membership, unique geographic and property IDs, real property, certified supplement zero, both A1 codes, positive improvement value, one non-omitted A1 residential improvement and a single matching valued MAIN AREA with positive area and plausible year. Require a positive integral PID unique across each layer, stable unique GlobalID and equal June and September geometry. Exact equality to the dissolved file failed on all 50,915 initial matches. Tiny coordinate differences persisted despite a common CRS. Require a discrete Hausdorff difference of at most 1 mm using 111,320 m per degree and symmetric area difference at most 0.01% of September area. This is a numeric check, not survey accuracy. All 50,915 passed both. Require exclusive centroid containment at both precisions, whole polygon in county and ZCTA, positive-housing block, five-digit situs ZIP matching point and block ZCTA, and no released coordinate. A ZCTA is a postal approximation.

| Nested screen | Lots | Paired | No road within 300 m | No path | Paired within 50 m |
|---|---:|---:|---:|---:|---:|
| [Single improvement](brazoria.json) | 47,764 | 47,210 | 515 | 39 | 43,848 |
| [Allow A1 miscellaneous rows](expanded/brazoria.json) | 60,300 | 59,724 | 533 | 43 | 54,785 |
| [Dated LOT subset](lot.json) | 40,242 | 40,198 | 15 | 29 | 37,559 |

**Use the last row alone for follow-up.** The expanded rule ignores only non-omitted A1 Misc Imp rows when counting residential improvements. It retains all 47,764 initial rows with identical routes. Its 20,055 rows without explicit LOT type and 25 missing edit dates prompted the third screen. Require LOT and subtype 0 in both vintages, matching edit dates by June 9 and exclusive centroid checks in all three layers. Replayed this subset against the pinned graph. Median and p95 road gaps are 27 and 59 m. Of the 40,198 pairs, 29,665 also pass the single improvement rule. The other 10,533 are the gain from allowing ancillary records under the same LOT restriction. No duplicate blocks or coordinates with earlier Texas trials. There were no previously released county parcel rows. Neither occupancy nor a driveway is verified.

[Mapped building check](typed_ways.json) found 801 uniquely linked residential ways in the same lot and block across 112 blocks and 11 areas. All paired at both points with zero clinic changes. For the 209 newly admitted matches across 63 blocks in 23 tracts, 205 parcel origins are within 50 m. Mean absolute time differences were 0.72 / 0.72 seconds and distance differences 4.86 / 4.84 m. Sparse corroboration and shared graph errors limit this check. In the [initial withheld comparison](brazoria_withheld.json), only 21 blocks across 13 tracts had separated points and enough paired neighboring lots. Eligible / accredited absolute errors in seconds were 16.86 / 17.05 for Census, 32.95 / 32.67 geographic, 34.67 / 35.00 medoid and 1.00 / 1.14 same-lot. Same-lot performance cannot be extrapolated to missing lots.

## Grid substitution would lose support

[Typed lots](lot_cells.csv) touch 19 areas. Of the pairs, 34,023 are in 17 ZCTAs without published parcel coverage. Five overlap the Fort Bend experiment. That leaves 18,527 pairs in 12 additional ZCTAs. Compare 1 km equal-area cells, preserving each ZCTA and county attribution. Typed lots cover 598 of 1,140 routed grid cells. **Keep the other 542**, including 398 in Brazoria. In 12 areas raw counts would hide a reduction in cell density. The expanded screen recovers 64 cells on the original 16 areas but also encounters 36 unmatched cells in another area. It still misses 369 cells. [Combining Fort Bend and typed lots](union.json) leaves 469 missing even after deduplicating six shared trial cells. Keep grid estimates separate across all areas. Census housing stays at 132,708 paired of 141,493 units. No credit for other points in unrouted blocks.

## Road uncertainty

Hypothesis from pass 14 — an alternative excluding edges incident to either of the first two endpoint-disjoint matches can identify extra large disagreements. Replay the actual primary unchanged, then compare the nearest different edge, the first nonincident edge and this third independent choice. Rank the minimum relative distance to a potentially consequential match boundary over these searches. Preserve all prior failure and destination locks and the original review count. Use only masked features before scoring. Include unreachable references in cost. A one-minute event means at least 60 s difference on either route. Destination errors compare either endpoint. These are model disagreements.

| Tract screen | Reviews | Events | Gap | Prior warning | Voting | Pass 13 | Pass 14 | Third |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [Fresh Brazoria](brazoria_blind.json) | 2 | 3 | 0 | 2 | 2 | 2 | 2 | 2 |
| [Earlier Tarrant](control_blind.json) | 547 | 165 | 5 | 123 | 130 | 135 | 134 | 138 |
| [Earlier Tarrant additional blocks](alpha_blind.json) | 365 | 72 | 6 | 52 | 56 | 58 | 58 | 62 |

Brazoria retained 577 paired primaries after excluding old ways and pass 1 tracts. No destination events. The Tarrant rows are development checks only. Destination detections versus pass 13 changed from 49 to 49 of 65 and 33 to 37 of 46. The latter gain and all four additional minute events concentrate in one tract. The 95% tract bootstrap intervals for change in event recall include zero (−0.68 to 4.64 and 0 to 16.22 percentage points). No robust transfer. Never use alternative matches to fill missing drives.

## Census housing candidates

Hypothesis — if travel uses a common approach, the additional time and distance for accredited care may be stable. Filter the earlier joint estimator to same-destination pairs whose accredited minus eligible increments agree with Census within 30 s and 300 m. Retain an intact mapped pair or keep Census. This tests an indirect proxy for approach, with no observed path labels. Fit the earlier gain model on passes 8–9, calibrate on 10–11, require 90% simultaneous coverage for both times on all paired controls per block in each county, and report thin strata separately. Lower loss is better. It averages the two absolute time errors plus the average absolute distance error in meters divided by 15 m/s. Weight each supported block equally.

| Separate test | Blocks / controls | Census | Geographic | Time | Joint | Learned | Increment filter | Hybrid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [Lee, Christian, McDuffie, Morgan](aligned19.json) | 234 / 3,890 | 27.87 | 28.15 | 27.44 | 27.36 | 25.90 | 26.23 | 25.82 |
| [Other Brazoria lots](aligned20.json) | 37 / 1,643 | 34.54 | 33.69 | 30.65 | 30.65 | 33.79 | 30.22 | 33.53 |
| [Fresh Pierce, Randolph, McDonough, Worth](confirm/aligned19.json) | 289 / 2,138 | 18.40 | 17.26 | 15.92 | 15.85 | 15.71 | 16.69 | 16.71 |

The first filter changed 18 blocks versus joint. Loss fell in Lee but rose in Christian, which supplies 198 blocks. The difference versus joint was −1.12 with 95% tract bootstrap interval [−5.70, 0.58]. The smaller Texas comparison excluded old tracts and training lots and used separate expanded-trial parcel controls. Only one block changed versus joint. Paired eligible / accredited time errors fell from 17.50 / 17.92 s for Census to 14.93 / 15.36 s with the filter. Distance errors fell from 0.166 / 0.147 to 0.150 / 0.131 miles. Eligible destination error stayed at 1.04% and accredited at zero. Treat as exploratory.

Because the filter trailed the earlier learned policy on the first four counties, test a hybrid that applies it only where the frozen model recommends switching. Only the last row tests the hybrid on fresh geography. It switches conditionally on 36 blocks. The filter changed two joint choices, both in Worth. For those two, reverting to Census raised loss from 143.72 to 264.31. Across all 289 blocks the hybrid improved on Census by 1.68 [0.96, 5.13] but trailed learned by 1.01 [−0.16, 9.80]. Geographic bias matters. Randolph supplies 260 blocks, with 5, 9 and 15 in the other counties. The hybrid beat Census within 50 m (11.10 vs 11.50) but trailed joint farther out (40.58 vs 34.36).

| Fresh four | Eligible / accredited MAE in s | MAE in miles | Signed bias in s | Within 50 m |
|---|---|---|---|---:|
| Census | 9.53 / 9.50 | 0.098 / 0.067 | +1.94 / +1.91 | 80.97% |
| Geographic | 9.54 / 9.34 | 0.077 / 0.068 | −2.68 / −1.98 | 97.58% |
| Joint | 8.64 / 8.40 | 0.073 / 0.064 | −2.55 / −1.86 | 96.19% |
| Learned | 8.59 / 8.47 | 0.071 / 0.062 | −0.09 / +0.19 | 88.24% |
| Hybrid | 8.53 / 8.51 | 0.092 / 0.061 | +0.05 / +0.02 | 87.54% |

All five have 0.154% eligible destination disagreement and zero accredited disagreement. Including unchanged blocks, the hybrid saves only 0.09 s per endpoint over 3,120 assessed blocks. The regionally calibrated time band covered 100% with mean full width 106 s, versus 96.19% at 74 s for pooled scaling. In the first four counties, pooled scaling for the increment filter missed the county target in Lee (85%) and McDuffie (88.89%). Regional calibration reached at least 95%, widening the mean band from 117 to 149 s. Small samples cannot establish conditional calibration.

[First](controls.json) and [fresh](confirm/controls.json) assessor replays matched 57,926 records within rounding. The [two](misses.json) [missing-block audits](confirm/misses.json) separately replayed 16,707 controls in counties with 2,423 unpaired blocks representing 21,499 units. Mixed routing outcomes exist. Different origins never restore a failed block. Keep Census and reject both changes for promotion.

## Next work

1. Resolve the 867 orphan improvement keys, 1,616 missing A1 geometries and ambiguous legal types against a common dated Brazoria roll and GIS inventory. Verify source rights before any redistribution. Preserve every unmatched grid cell. [Lubbock](https://www.lubbockcad.org/Data-Export) has 13,385 release records against 132,209 units. Its certified folder advertised five items but the returned directory did not expose file links. Verify the official monthly export and matching GIS inventory before ingest. [Hidalgo](https://www.hidalgoad.org/data-downloads) has 294,902 units and no released parcels. Its client-rendered download page still needs a confirmed static export.
2. Leave the Tarrant development cohorts and Brazoria out of future fresh review tests. A third disjoint edge had little transfer evidence. Test whether several competing projections lead to the same alternative destination, grouping alerts by distinct road approach. Measure incremental recall and destination losses by tract under the same review budget. Preserve mandatory locks.
3. The increment threshold discarded two helpful choices in Worth. Compare retaining joint when the Census increments are isolated from all mapped choices against the learned and joint policies. Freeze before testing. Reserve Ben Hill GA (414), Cook GA (417), Hancock IL (451) and Shelby IL (468) subject to overlap and support checks. Report county-balanced sensitivity and retain the regional uncertainty target.

## Private restore and replay

Restore [pass 14 and its ancestors](../2026-12-25-pass14/README.md) first. Verify HeartAccess-Coverage-2026.12.25-pass15.zip against SHA-256 `dd59d48013bb9785715faf6587e130c0e6111efc341f0f56a51f9d940bf59e9f` before extraction to p15. Run `(cd p15 && sha256sum --quiet -c SHA256SUMS)`. Verified 120 internal entries, 191 inputs, 171 scripts and 43 aggregate hashes. Keep private file paths, keys, points, polygons, review decisions and observation shards private. Raw owner-bearing exports are excluded. The private manifest gives district folder references, file IDs, dates and hashes. For optional raw reprojection, place the four archives under the names in bcad15.py and run that script with the input and empty output directories. Prefer materialized projections.

112 tests passed. Recomputed all three housing comparisons and all three blind rankings with byte-identical aggregate files. Full replay uses the parent Python environment, compiled pinned assign binary, verified bounds, work files and original research volumes. Use an empty private replay directory. For scoring alone, reuse p15 and rerun aligned15.py, confirm15.py score and transfer15.py into a separate results directory.

```bash
set -eu
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
R=research/coverage
L=again
D=$L/results
mkdir -p "$D" "$L/p15"
for n in p1 p5 p6 p7 p9 p10 p11 p13 p14; do ln -s ../$n "$L/$n"; done
cp p15/{property,entity,detail,improvement,sept,june,diss}.parquet p15/source.json "$L/p15/"
python -m unittest discover -s "$R" -p 'test_*.py'
for k in paired miss;do python "$R/holdout15.py" "$L" w bounds "$D" "$k";done
python "$R/holdout15.py" "$L" w bounds "$D" baseline lee_ga christian mcduffie morgan
python "$R/support15.py" "$L" w "$D" assessor
python "$R/aligned15.py" "$L" w "$D"
python "$R/brazoria15.py" "$L/p15" w bounds "$D"
python "$R/brazoria15.py" "$L/p15" w bounds "$D" expanded
python "$R/corroborate15.py" "$L/p15" w bounds "$D"
python "$R/paired15.py" "$L/p15" w "$D"
python "$R/lot15.py" "$L/p15" w "$D"
python "$R/checklots15.py" "$L/p15" w bounds "$D"
python "$R/union15.py" "$L" w "$D"
python "$R/audit15.py" "$L" "$D" w
python "$R/direction15.py" "$L" w "$D" brazoria control alpha
python "$R/transfer15.py" "$L" "$D" brazoria control alpha
python "$R/support15.py" "$L" w "$D" reverse
python "$R/aligned15.py" "$L" w "$D" 20
for mode in build score; do python "$R/confirm15.py" "$L" w bounds "$D" "$mode"; done
diff -qr -x README.md "$D" "$R/2026-12-25-pass15"
```

Sources include Brazoria Central Appraisal District, the U.S. Census Bureau, © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) and the pinned study sources.
