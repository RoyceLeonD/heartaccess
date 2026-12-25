# December 25, 2026 · Pass 14

**Private experiments only. No active acquisition.** Preserve all published parcel, housing and grid results. The strongest routing finding is better identification of destination disagreements on withheld Tarrant building points. The proposed housing rule failed to beat the previous joint estimator.

Parent e825f1a1, main 271f3a20, pinned release 2026.12.23, build 78d0ed2a and lookup 4ec576e7a1568e79. The main manifest and routing sources match the pin. Verified the 13 prior checkpoints plus Jefferson KY companion (5,216 internal checksums), six study volumes, Expansion, Analysis, three Routes archives and Census Housing. All 159 inputs, 141 code and 37 aggregate hashes in the parent manifest matched. No overlapping work found. The Texas graph and clinic labels reproduce all original assignment fields on 454,927 housing block points. Both eligible and accredited routes are required for the counts below.

## Actual parcel candidates

| County | Housing units | Released parcels | New trial lots | Paired | No road within 300 m | No path | Paired within 50 m |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Tarrant TX](dual/tarrant.json) | 808,364 | 439,065 | 121,276 | 120,407 | 653 | 216 | 111,558 |
| [Jefferson TX](jefferson_tx.json) | 108,330 | 0 | 43,131 | 43,104 | 21 | 6 | 39,941 |

**163,511 additional modeled pairs in quarantine.** Of these, 43,220 fall in 18 ZCTAs without prior parcel coverage. Tarrant contributes 116 of them. All 17 Jefferson areas are new. Other Tarrant additions deepen existing coverage. No credit for additional housing units or for mapped points already represented in the release. Median / p95 road gaps were 26 / 60 m and 29 / 57 m respectively. [Overlap audit](audit.json) excludes earlier trial coordinates and checks previously used blocks. No duplicate trial coordinates across the two counties. Existing county housing pairs remain 800,292 and 105,213. New locations pairing in blocks without Census routes leave the block status unchanged.

### Tarrant

The [official TAD downloads](https://www.tad.org/resources/data-downloads) include July 30 parcel polygons and two December 25 exports labeled 2026 certified. The revision field on the site is TBD. The July shape index, DBF and reader agree on 696,473 records. The separate county service used in the release had 758,632 records. Different inventories and dates preclude treating one as complete backfill for the other. Verify ZIP lengths, hashes and every member CRC. The full text has 2,295,426 well-formed rows plus one malformed P row with 59 fields. Exclude that row and retain the hold. All 670,591 R records match the separate residential file with multiplicity on the projected fields.

Require unique account, PIDN, exact GIS link and tax pin, positive improvement value, area, plausible build year, residential file and both A codes. The full export has 46,842 R rows with repeated GIS links. The polygon layer has 33 invalid, 14 missing-pin and 46 repeated-pin rows, with overlapping exclusions. The [first numeric-only screen](tarrant.json) was too narrow. The revised rule permits alphanumeric segments, requires unique agreement after stripping hyphens from PIDN and GIS link, and still joins only by the exact original GIS link. The two trials share 57,218 lots with bit-identical routes. The revised screen loses 3,413 and adds 64,058 lots, a net gain of 59,884 paired routes over the first trial. **Use dual/tarrant alone.** Keep the numeric cohort for sensitivity and housing validation only.

Require projected centroid inside the unique parcel before and after rounding, entire lot within county and ZCTA, and positive Census block with matching published ZCTA. Remove prior parcel IDs, prior points in the lot and prior Texas coordinates. A current situs ZIP field was unavailable in these TAD exports. Postal verification remains open. The retired location export and owner ZIP are unsuitable substitutes.

### Jefferson

[JCAD downloads](https://jcad.org/data-download/) supplied December 22 GIS and the July 21 certified roll served July 30. The embedded 8.0.34 layout and 8.0.0.34 header agree on the checked field offsets. Reconciled all 77 advertised totals, including 20 zeros, with 1,244,315 unique property–entity pairs. All 154,028 properties occur in the entity file. 152,687 belong to county 901 and 153,800 to CAD. None of the 228 outside CAD are A1. Of 99,033 improvement rows, 227 have no property parent, including 185 A1. None entered. All 381,605 detail rows link to improvements. A matching layout elsewhere does not resolve the prior Nueces version or orphan issue.

The 122,488 tax polygons have unique global IDs, 19 unusable geometries, 425 repeated property-ID rows, 235 disagreements between property fields, and 1,587 IDs missing from the roll. 33,361 roll rows lack a polygon. Positive evidence requires real property, A1 land and improvements, one positive non-omitted residential improvement, one HOUSE detail with area and value, matching year, geographic ID and situs ZIP, and positive GIS improvement value. 27,573 GIS A1 rows with zero improvement value need investigation. Preserve them as unknowns.

A preliminary 45,806-lot screen contained 31 conflicts with a populated third parcel identifier. Requiring its presence, uniqueness and agreement removed 2,675 lots and 2,664 pairs. All surviving records matched the first run exactly. Reran geography, routing and evaluation on the stricter set. The December parcels may have changed since certification. **Both counties remain private** pending stable-vintage reconciliation, complete source checks and verified terms for intended reuse. Public download availability alone provides no release clearance.

### Grid displacement

Compare occupied 1 km equal-area cells within each overlapping released ZCTA. [Jefferson](jefferson_tx_cells.csv) covers 679 cells but shares only 472 of 598 paired grid cells. Replacement loses 126 (100 inside and 26 outside the county) across 15 areas. Eight areas have fewer distinct cells even with more route pairs. In [Tarrant 76071](dual/tarrant_cells.csv), 116 pairs occupy five cells and share three of 20. All 17 missed cells are outside Tarrant. Preserve all 143 unmatched cells and keep the series separate.

## Withheld routing comparisons

Replayed [391,534 released building-point routes](tarrant_replay.json) across disjoint numeric and alphanumeric lot groups. Status, road gap, destinations, both paired times and distances and extra time matched within original rounding. Controls require a unique interior released point at both precisions, parcel ID, ZCTA, matched residential way and shared positive block. The comparison is modeled sensitivity to moving the origin within the same lot. It cannot establish actual drive times, entrances or occupancy.

Freeze the pass 13 directional ranking before looking at Texas labels. Rank paired centroids even when the control is unreachable. Retain the previous rule's destination and failure locks. Prioritize closer competing projections relative to polygon extent in that direction. Use the prior warning count as the budget. Exclude all tracts represented in the pass 01 residential cache. Errors below are disagreements with the control, counted once if either endpoint differs. Review never substitutes the alternative road.

| [Numeric Tarrant holdout](control_blind.json), 547 reviews | ≥60 s of 165 | Destination of 65 |
| --- | ---: | ---: |
| Largest primary road gap | 5 | 0 |
| Prior margin | 123 | 46 |
| Two-search vote | 130 | 38 |
| Nonincident margin | 134 | 21 |
| Direction | **135** | **49** |

245,009 paired centroids across 373 tracts include three unpaired controls. Direction improves destination recall over voting by 16.92 percentage points (95% paired tract bootstrap +6.78 to +27.27). The advantage over the original margin is smaller and its interval touches zero. The one-minute advantage over voting is uncertain (−2.13 to +8.05 points). Within 50 m, direction caught 119 of 144 large discrepancies and 46 of 62 destination changes. Farther out it caught 16 of 21 and all three changes. The primary assignment is unchanged.

A second hypothesis prioritized additional destination changes within one quarter of directional parcel extent. On [alphanumeric records](alpha_blind.json) outside the initial numeric blocks and old cache tracts, both directional variants caught 58 of 72 large discrepancies and 33 of 46 destination changes at 365 reviews. Voting caught 56 and 27. The extra priority produced no gain. The disjoint subset shares county context. The JSON sections ending in destination use direction for the new rule and original for the frozen one. [Jefferson](jefferson_tx_blind.json) has just three such time events in the tract subset, two caught at five reviews and zero changes to evaluate.

[Jefferson same-lot test](jefferson_tx_withheld.json) used one hash-selected building per block, separate from the centroid and with at least three paired other lots. Across 47 qualifying blocks in 19 tracts, accredited MAE was 24.49 s for Census, 18.36 for geographic, 15.96 for the other-lot medoid and 0.72 for the same lot. This last estimator has privileged location information. Do not transfer its performance to a block default.

## Housing default

[Test counties](core.json) · [Reverse test](reverse.json) · [Released controls](controls.json) · [Missing blocks](misses.json)

Hypothesis from pass 13: keep the Census pair when its gap is ≤50 m and both route distances are inside the corresponding mapped interquartile ranges. Otherwise use the prior joint estimator, selecting an intact route pair that agrees with both Census destinations. Also test centrality alone. Use the unchanged learned comparator fitted on peers 8–9, uncertainty calibration on 10–11 and prior scoring protocol. Require ≥3 mapped points with complete paired support, separate paired control and paired Census. No missing predictions are filled. The score adds mean paired time error and mean paired distance error in meters divided by 15 for evaluation only. Intervals resample tracts 5,000 times.

* Replayed 35,404 paired-block and 9,746 missing-block assessor references in Toombs and Meriwether GA, Monroe and Effingham IL. No discrepancies beyond rounding. Only 36 paired comparison blocks (12 tracts, 469 references) qualified. On these, the new rule retained Census in ten. Accredited MAE was 23.26 s versus Census 25.76, geographic 25.21, medoid 22.71, learned 21.24, prior guard 23.87 and joint 22.60. Joint had 0.66 s lower error (candidate minus joint −0.01 to +1.50). Near-road matching rose from 50% to 86.11%, but time and distance accuracy did not beat joint together. Across 2,993 assessed blocks with fallback, change versus Census was −0.030 s (−0.126 to +0.046). Regional 90% bands covered 94.44% overall and only one of two Meriwether blocks. The missing sample covers 1,192 blocks and 11,289 units. Only three blocks met strict criteria. Leave them missing.
* Tarrant reverse validation used the initial numeric trial only. Exclude cache tracts, training lots and controls within 63 microdegrees of any training location or the baseline point. 15,538 references in 2,866 blocks across 339 tracts qualified. These are separate-lot proxies for evaluating the housing model.

| Tarrant | Eligible MAE s | Accredited MAE s | Eligible MAE mi | Accredited MAE mi | ≤50 m |
| --- | ---: | ---: | ---: | ---: | ---: |
| Census | 13.46 | 13.65 | .1373 | .1338 | 75.30% |
| Geographic | 13.21 | 13.38 | .1401 | .1343 | 98.88% |
| Medoid | 11.86 | 12.06 | .1367 | .1270 | 98.92% |
| Balanced | 11.66 | 11.85 | .1352 | .1252 | 98.85% |
| Prior guard | 11.70 | 11.95 | .1309 | .1255 | 98.01% |
| Prior joint | 11.75 | 11.97 | .1297 | .1192 | 98.88% |
| Proposed rule | 11.89 | 12.10 | .1316 | .1206 | 98.95% |

The new rule improves accredited time versus Census by 1.55 s (95% interval 1.06–2.11), but increases joint loss by 0.317 s-equivalent versus prior joint (+0.006 to +0.630). Accredited signed bias rises from +0.24 to +1.40 s versus joint. Eligible and accredited destination disagreement remain at Census rates of 0.45% and 0.15%. Regional bands cover 99.20% with mean full width 105 s. This contrasts with Meriwether undercoverage. **Reject the centrality rules and retain Census.**

## Next work

1. Resolve the 227 Jefferson orphan improvements, the 27,573 zero-value GIS A1 rows and the 31 identifier conflicts against a common dated roll. Check TAD's malformed full-export record, current situs ZIP source and vintage differences against a new inventory. Keep both quarantined. Prioritize unrepresented Brazoria TX (141,493 housing units) using the [district data page](https://brazoriacad.org/public-gis-and-property-data-downloads/) and its separately hosted certified file. Confirm complete geometry and roll inventories before modeling. Hidalgo TX remains a higher-unit lead with a dynamic portal.
2. Additional destination priority never improved the held-out counts. Investigate misses where two alternate road projections agree on a clinic. Test a third distinct road approach on independent building controls at fixed review cost, preserving all failure and destination locks. Keep Jefferson TX, both Tarrant cohorts and Jefferson KY out of fresh tests.
3. The near-road centrality rule kept biased Census points. Next test whether directional agreement of mapped and Census travel paths improves on the joint estimator without losing destination accuracy. Compare against the fastest prior time estimator and the joint distance score. Reserve Lee GA (477), Christian IL (439), McDuffie GA (422) and Morgan GA (425) subject to support and overlap checks. Predeclare uncertainty targets for thin counties. Do not tune on pass 14.

## Private checkpoint

Restore [pass 13 including its companion](../2026-12-25-pass13/README.md) first. Extract HeartAccess-Coverage-2026.12.25-pass14.zip to p14 after verifying SHA-256 `5df3e26a0c7f4701ca85635a0bb4d7e4e68effeed689bd8d20b55f2cd0edc518`. Run `(cd p14 && sha256sum --quiet -c SHA256SUMS)`. Verified 93 entries, 173 input digests, 156 code digests and 35 aggregate digests. Source URLs, retrieval metadata, lengths and hashes are in manifest.json. Reuse the selected columns and materialized routes. The archive intentionally omits original owner-bearing exports and redundant symlinks. Keep record keys, coordinates, geometries, reference rows, per-record decisions and routes private.

104 tests passed. Recomputed the two housing comparisons and both Tarrant routing rankings from materialized inputs with identical aggregate files. For full replay use a fresh again directory with the inherited pinned inputs and compiled assignment binary. Regenerate in an isolated private workspace. Model evaluation uses Python 3.12 and the versions pinned in the manifest. Optional raw JCAD reprojection uses openpyxl and pdftotext. The TAD and JCAD acquisition scripts accept a local archive directory and an empty output directory.

```bash
set -eu
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
R=research/coverage
L=again
D=$L/results
mkdir -p "$D" "$L/p14/jc"
for n in p1 p5 p6 p7 p9 p10 p11 p13;do ln -s ../$n "$L/$n";done
cp p14/{full,res,parcels}.parquet p14/source.json "$L/p14/"
cp p14/jc/{detail,entity,improvement,parcels,property}.parquet p14/jc/source.json "$L/p14/jc/"
python -m unittest discover -s "$R" -p 'test_*.py'
for k in paired miss;do python "$R/holdout14.py" "$L" w bounds "$D" "$k";done
python "$R/holdout14.py" "$L" w bounds "$D" baseline toombs monroe_il effingham meriwether
python "$R/support14.py" "$L" w "$D" assessor
python "$R/core14.py" "$L" w "$D"
python "$R/lots14.py" "$L/p14" w bounds
python "$R/trial14.py" "$L/p14" w bounds "$D"
python "$R/direction14.py" "$L" w "$D" control
python "$R/transfer14.py" "$L" "$D" control
python "$R/support14.py" "$L" w "$D" reverse
python "$R/core14.py" "$L" w "$D" 18
mkdir -p "$L/p14/dual" "$D/dual"
for k in full.parquet res.parquet parcels.parquet source.json; do ln -s ../"$k" "$L/p14/dual/$k";done
python "$R/lots14.py" "$L/p14/dual" w bounds
python "$R/trial14.py" "$L/p14/dual" w bounds "$D/dual"
python "$R/trial14.py" "$L/p14/dual" w bounds "$D" alpha
python "$R/direction14.py" "$L" w "$D" alpha
python "$R/transfer14.py" "$L" "$D" alpha
python "$R/replay14.py" "$L/p14" "$D"
python "$R/jefferson14.py" "$L/p14/jc" w bounds "$D"
python "$R/corroborate14.py" "$L/p14/jc" w bounds "$D"
python "$R/direction14.py" "$L" w "$D" jefferson_tx
python "$R/transfer14.py" "$L" "$D" jefferson_tx
python "$R/paired14.py" "$L/p14/jc" w "$D"
python "$R/audit14.py" "$L" "$D" w
diff -qr -x README.md "$D" "$R/2026-12-25-pass14"
```

Sources include Tarrant Appraisal District, Jefferson Central Appraisal District, the U.S. Census Bureau, © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) and the pinned study sources.
