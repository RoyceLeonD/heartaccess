# December 26, 2026 · Pass 17

**Experimental only. No active acquisition.** Keep Census housing, the existing road assignments, parcel points and the entire published grid. Both Texas sources remain quarantined. No new home, occupancy, destination or observed travel is inferred. Both route types are modeled on the pinned graph.

Started at research/coverage 7ea980eb and main 271f3a20. The main pin is 78d0ed2a, release 2026.12.23, lookup 4ec576e7a1568e79. Verified the pass 16 archive against its ledger and all 150 internal hashes. Checked 5,429 earlier entries through pass 15 including Jefferson KY, all 203 parent inputs, 185 code and 38 aggregate digests. Restored Analysis, Expansion, Census Housing, Routes 1–3 and six research volumes. Matched all 530 normalized parcel shards with the pinned research catalog. Verified all 12 boundary archives. No competing acquisition found.

## Parcel observations

Bell and Galveston have zero released parcel rows and earlier partial building-based trials. Each origin must return both eligible and accredited routes to count as paired. Full rechecks include earlier locations. Only the incremental rows may be considered additions. Do not sum these cohorts.

| County and cohort | Screened | Paired | No road within 300 m | No path | Paired within 50 m | Gap median / p95 |
|---|---:|---:|---:|---:|---:|---:|
| [Galveston full](galveston.json) | 61,024 | 60,857 | 60 | 107 | 58,893 | 27 / 42 m |
| [Galveston incremental](additional.json) | 52,119 | 52,022 | 55 | 42 | 50,444 | 27 / 41 m |
| [Bell full](bell.json) | 20,426 | 20,406 | 20 | 0 | 19,179 | 27 / 54 m |
| [Bell incremental](bell_additional.json) | 19,941 | 19,921 | 20 | 0 | 18,722 | 27 / 54 m |

Reproduced the Texas baseline on 454,927 block origins. Required identical repeat routes and destination IDs for both candidates and all incremental metrics to equal their full recheck values. From Galveston's 16,537 earlier trial points, 8,886 IDs matched the new screen. Another 19 were excluded by intersected lot or coordinates. Bell excluded 485 matches against 5,573 earlier points. Cross-checked coordinates against one another, the earlier Texas trial and the conservative Brazoria set. The resulting **71,943 additional pairs** include 2,016 in blocks with an unpaired Census origin. Retain the existing 152,309 paired of 156,191 housing units in Galveston and 137,981 of 147,599 in Bell.

Both screens use projected polygon centroids, valid positive-area geometry, unique containment at original and rounded precision, no overlap with published county parcel keys or locations and no repeated statewide published coordinate. Require county coverage of the full lot, unique ZCTA and full ZCTA coverage, a positive-housing block in the county and agreement between the situs ZIP, polygon ZCTA and block ZCTA. ZCTAs approximate postal areas. Matching them cannot establish deliverability.

### Galveston Central Appraisal District

[Certified export](https://galvestoncad.org/preliminary-and-certified-roll-export-data/) dated July 20, 2026 and [GIS](https://galvestoncad.org/gis-data/) posted October 6. Checked official byte lengths, SHA-256, ZIP inventories and CRCs. The district describes approximate boundaries for informational use. No express onward reuse grant confirmed. The GIS is later than the certified roll.

* Matched the 8.0.0.34 header, selected layout offsets, A1 definition and all 100 advertised entity totals. The 1,094,179 associations include 201,740 unique county keys. Fixed-width parsing recovered record alignment despite an internal line break. Exclude that property, retaining 202,064 of 202,065. One unmatched entity key, 442 orphan improvement rows of 199,742, no orphan details of 686,244. No repeated retained property IDs or improvement/detail composite keys.
* The SHX, DBF and GIS reader count 190,324. The separate DBF agrees on all selected attributes in order. It is a consistency check from the same publisher. Observed 30 invalid geometries, 7,371 rows with repeated PID, 7,294 with repeated GEOID, 11,363 GIS rows without matching roll PID and 26,215 roll rows without GIS PID. Exclude protected or unclassified records. Use the roll situs ZIP only, never the GIS mailing ZIP.
* Require two unique matching identifiers, county membership, real property, non-omitted A1 land and improvements, one positive residential improvement, one valued main area with construction year, compatible GIS residential use and matching improvement value. Of 63,513 dual-key matches, 63,378 agree on value and 63,273 have a usable situs ZIP. Spatial exclusions overlap, including 20 county, 166 ZCTA coverage, 789 block and 2,078 postal failures.

### Bell Central Appraisal District

[Data portal](https://bellcad.org/data-portal/) supplies a certified export with October 1 member dates, November 30 shapefiles and the December 7 certified spreadsheet. File modification dates differ from assessment dates. No explicit redistribution terms verified. File and shape totals are internal controls. No independent district-wide parcel total was confirmed.

* Verified all archive sizes and digests, ZIP CRCs, spreadsheet dimension and ordered rows, 161 RAR members and all 20 advertised shape layers. The spreadsheet has 195,159 certified 2026 rows, 751 repeated PID rows and 8,291 without a terminal Texas situs ZIP. Only extract the ZIP from the situs field. The narrower roll has 167,065 intact rows and 98 repeated PID rows. Exclude 19 physical lines with unexpected field counts (7 short fragments of each of two widths and 5 overlong). No assertion that these are 19 distinct properties. Of 736,025 building area records, 53 lack a retained roll PID.
* Counted 170,881 polygons in DBF, SHX and reader. Found 15 invalid geometries, 1,758 repeated PID rows, zero repeated GlobalIDs, 111,617 missing edits and 64,109 missing GEO_IDs. Latest edit November 13. Missing joins include 11,273 GIS and 7,409 roll rows. Use unique positive PID and GlobalID, unique ten-digit GEO_ID where present and dated features only. GlobalID persistence across vintages remains unverified.
* Both tables must identify A1 single-family real estate. Require positive living and heated area, exactly one residential RES component matching heated area, agreement on year and value, and living area at least as large as heated area. A blank value component contributes zero only when the other accounts for the positive total. Of 74,534 agreeing rows, 21,433 pass the dated GIS screen. Spatial checks include 2 county, 95 ZCTA coverage, 690 block and 928 postal failures. **16,517 incremental pairs lack GEO_ID**. Only 2,064 have equal living and heated areas and just 473 have both equality and GEO_ID. Treat the area distinction as unresolved. Do not extend the rule to undated records.

## Grid retention

[Coverage by cohort](union.json) uses ZCTA and 1 km equal-area cells. Full Galveston would miss 279 of 792 published paired cells in 17 ZCTAs (110 inside and 169 outside). Full Bell would miss 527 of 1,064 in 19 (297 inside and 230 outside). In 9 and 11 ZCTAs respectively the candidate count hides lower cell density. The incremental sets alone miss 291 and 533. Supplementing earlier trials leaves 267 and 502 missing. Including the pass 15 dated Brazoria LOT set still leaves 173 and 502 missing. In [77511](galveston_cross_county.csv), even 2,949 paired trial points miss 86 of 196 grid cells. Keep every published cell. These overlays measure coverage only, with no parcel-to-housing weighting.

## Routing and near-road review

Compare the parcel location with a uniquely contained residential building point in the same block. Both use the same graph. **None of these matched buildings is on an incremental lot** ([overlap](fresh.json)). They measure representation sensitivity on earlier trial lots only.

* [Galveston](galveston_ways.json) had 8,802 matched controls, 8,731 building pairs, 8,732 centroid pairs and 8,730 common pairs. Switching to the centroid would gain two pairs and lose one. Mean absolute eligible and accredited differences were 0.78 and 0.77 seconds, 9.55 and 8.86 meters. [Bell](bell_ways.json) paired all 485 at both positions, with 1.02 seconds and about 14 meters mean disagreement. Zero destination changes in either cohort.
* Withhold one building per block, require separation from its own parcel centroid and use other lots for the local estimates. In [105 Galveston blocks](galveston_withheld.json), time MAEs in eligible / accredited seconds were 17.08 / 16.82 Census, 15.70 / 15.22 geographic, 13.90 / 13.88 medoid and 1.61 / 1.90 same lot. In [14 Bell blocks](bell_withheld.json) they were 46.29 / 43.00, 17.64 / 17.43, 18.07 / 18.07 and 2.14 / 1.93 respectively. Never transfer same-lot results to other homes.
* Test whether prioritizing a plausible alternative edge with at least 60 seconds of route disagreement improves review recall. Preserve primary assignments, mandatory locks and the existing count of warnings. Restrict testing to tracts and ways outside the initial residential sample. In [Galveston](galveston_review.json), 31 reviews caught 8 of 8 minute discrepancies among 8,080 common pairs, tying pass 15 versus 7 with the old warning and 1 by road gap. In [Bell](bell_review.json), a budget of zero missed one event in 405. Neither cohort tested a destination error. On [original](control_review.json) and [additional](alpha_review.json) Tarrant development data, minute detections rose from 138 to 140 and 62 to 63 versus pass 15, but destination detections fell from 49 to 48 and 37 to 35. Reject this tradeoff.

## Housing model

**Hypothesis.** A near-road Census origin may be safer when every nearby building suggests a large travel shift in one direction. Keep Census within 50 m if at least three paired building ways all agree with its destinations and every way shifts both times by at least 30 s in the same direction. Otherwise keep pass 16, using a single intact route pair. No imputation. In the output, `prior` is pass 16, `rescue` is this pass and `direction` is the experimental review priority. Train the unchanged learned comparator on passes 8–9 and calibrate uncertainty on 10–11.

Lower loss is better. It averages absolute time error in seconds plus absolute distance error in meters divided by 15 across endpoints, weighting each block equally. Geographic selects the mapped point closest to the coordinate medians. All differences below have 95% tract bootstrap intervals. They describe proxy agreement, not observed trips.

| Evaluation | Blocks | Controls | Census | Geographic | Learned | Time | Joint | Pass 16 | New |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [Lubbock development](development.json) | 391 | 7,796 | 39.95 | 45.10 | 39.10 | 43.20 | 42.35 | 42.35 | 40.59 |
| [Reserved Illinois assessor](shift19.json) | 21 | 207 | 24.94 | 20.44 | 21.89 | 19.24 | 20.31 | 20.31 | 20.31 |
| [Galveston other lots](galveston/shift20.json) | 169 | 3,901 | 36.78 | 43.37 | 40.79 | 38.97 | 39.24 | 39.46 | 41.50 |
| [Bell other lots](bell/shift20.json) | 13 | 251 | 34.68 | 48.97 | 42.65 | 47.28 | 46.59 | 46.59 | 46.59 |

The new veto improved Lubbock by 1.76 against pass 16 (−2.89 to −0.65 difference), changing 37 blocks, but trailed learned. It changed zero Illinois blocks. In Galveston it changed seven blocks, worsening loss by 2.04 against pass 16 (−0.75 to +5.52) and **4.72 against unchanged Census (+0.32 to +9.41)**. Excluding the 31 blocks containing any earlier trial control leaves 138 blocks, 3,687 controls and a [6.42 regression](fresh.json) against Census (+1.36 to +11.65). This is a sensitivity check within the same test.

* Replayed [17,609 controls](controls.json) and [7,324 controls on missing blocks](misses.json) within published rounding. Preserve 1,422 unpaired blocks and 8,507 units. Screven GA had zero eligible training origins and Telfair one. Neither supports a test. Douglas IL supplied all 14 near blocks and Edgar IL all seven far blocks, so geography and road proximity are confounded. Illinois loss versus geographic differed by −0.13 (−0.43 to +0.27). Equal county scores were 25.90 Census, 20.16 geographic, 19.32 time and 20.13 new.
* Illinois eligible and accredited time MAEs moved from 12.96 / 14.41 to 9.99 / 10.45 s, distances from 0.115 / 0.095 to 0.098 / 0.091 mi. Signed time bias moved from +7.08 / +2.61 to −1.63 / −0.96 s. Near-road share rose from 66.67% to 95.24%. Across 1,778 assessed blocks with unchanged fallback, savings were only 0.035 / 0.047 s.
* Texas transfer excludes pass 1 residential ways and tracts, the training lots and controls too close to training or Census points. Use the broader three-way minimum with all ways paired. The stricter density, spread and destination test had 42 assessed blocks in Galveston. In Bell none of its nine eligible blocks had a retained control. The 13 broader Bell blocks span only three tracts. The code now reports zero strict support separately and continues the broader test.
* Galveston near-road share rose from 69.82% to 96.45% while time MAEs rose from 19.32 / 19.17 to 20.18 / 20.85 s and distance MAEs from 0.159 / 0.168 to 0.189 / 0.202 mi. Signed bias fell from +6.34 / +5.29 to +2.01 / +0.53 s. In Bell the near-road share rose from 76.92% to 100% as eligible time bias reversed from +8.10 to −7.90 s. No destination mistakes for Census or the candidate on the scored blocks.
* [Simultaneous intervals](bands.json) require both times and distances for every paired reference in a block. Candidate coverage was 100% Illinois, 97.63% Galveston and 100% Bell. Mean full widths were 124 s and 5,464 m, 190 s and 8,399 m, and 294 s and 13,005 m respectively. Recalibration did not widen the margins. Wide bands, limited support and geographic differences argue against promotion.

## Next work

1. Keep both districts on hold. Resolve Bell's malformed lines, missing dates, identifier persistence, area definitions and the source totals. Reconcile Galveston's later GIS with certified dates and orphan improvements. Confirm reuse before consideration. If blocked, check official McLennan and Nueces exports on the same graph after consulting the intervening passes.
2. Reject the directional veto. In development, test whether the *spatial distribution* of building points within a block predicts when Census is safer, conditioning on sample size and road gap. Freeze the rule before testing. Compare with Census, geographic, learned, time and joint and report changes on strict and broader support separately. Reserve Fayette IL (448), Ford IL (449), Warren IL (472) and Wayne IL (473), subject to totals and prior overlap checks. Seek more competitive destinations before any review change. Keep destination detections as a separate constraint.

## Private checkpoint and replay

Use the [pass 16 restoration chain](../2026-12-25-pass16/README.md) including the pinned routing sources, materialized work tree, research catalog and verified boundaries. Verify HeartAccess-Coverage-2026.12.26-pass17.zip against SHA256 `c6b5189a2279b2fb05d449e35f66644f969ef1579073f7b04ce1f11da825efe7`. Extract to a new p17 and run `(cd p17 && sha256sum --quiet -c SHA256SUMS)`. Checked 94 internal hashes, 214 inputs, 201 scripts and 49 aggregate hashes. All 120 tests passed. Fourteen aggregate outputs matched on repeat scoring or grid audit.

Reuse the private projections. Original owner-bearing archives are excluded from the checkpoint. Exact archive locations, sizes and digests are in its manifest. For optional reingestion use gcad17.py and bcad17.py with the source directory followed by a fresh projection directory. The latter requires libarchive-c. Never put any private file on the branch. Keep the original six research volumes and verify each parcel shard against research.json before the nationwide ZCTA comparison.

```bash
set -eu
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
R=research/coverage
L=again
D=$L/results
mkdir -p "$D" "$L/p17/bell"
for n in p1 p5 p6 p7 p9 p10 p11 p14 p15 p16; do ln -s ../$n "$L/$n"; done
cp p17/{property,entity,detail,improvement,gis,cross}.parquet p17/source.json "$L/p17/"
cp p17/bell/{gis,nal,bldsar,cond}.parquet p17/bell/source.json "$L/p17/bell/"
python -m unittest discover -s "$R" -p 'test_*.py'
for mode in build score; do python "$R/reserve17.py" "$L" w bounds "$D" "$mode"; done
python "$R/diagnose17.py" "$L" w "$D"
for name in galveston bell; do
 P="$L/p17"
 if [ "$name" = bell ]; then P="$P/bell"; fi
 python "$R/${name}17.py" "$L" w bounds "$D"
 python "$R/mapped17.py" "$P" w bounds "$D" "$name"
 python "$R/paired17.py" "$L" w "$D" "$name"
 python "$R/reverse17.py" "$L" w "$D" "$name"
 python "$R/approaches17.py" "$L" w "$D" "$name"
done
python "$R/review17.py" "$L" "$D" galveston bell control alpha
python "$R/bands17.py" "$L" w "$D"
python "$R/fresh17.py" "$L" "$D"
python "$R/audit17.py" "$L" w "$D"
diff -qr -x README.md "$D" "$R/2026-12-26-pass17"
```

Sources include both appraisal districts, the U.S. Census Bureau, © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) and the pinned study sources.
