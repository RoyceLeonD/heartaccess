# December 26, 2026 · Pass 18

**Research only. No active acquisition.** Preserve all released parcel observations, the complete grid, the Census default and primary road assignments. The best corroborated Brazos subset adds 197 distinct ZCTA × 1 km cells in a supplementation trial. Substitution would lose 64 existing cells. All new records remain quarantined. No count below establishes occupancy, an address, an entrance or an observed drive.

Started at research/coverage 61f04c3d and main 271f3a20. Main still pins 78d0ed2a (2026.12.23), lookup 4ec576e7a1568e79. No competing acquisition found. Verified pass 17 against its ledger and 94 internal checksums. The chain through 17 includes 5,673 entries with the Jefferson KY companion. Verified 214 parent inputs, 201 scripts, 49 aggregates and all 530 normalized parcel shards against the release catalog. Reused Analysis, Expansion, Routes 1–3, Census Housing, six research volumes and 12 boundary files.

## Brazos County, Texas

The release has 4,803 parcel observations in source 787, 4,791 paired. The county has 96,710 Census housing units, 92,512 paired. These denominators stay separate. Every trial pair includes both eligible and accredited clinic IDs, times and distances. Reproduced 454,927 Texas block routes in each run and repeated both incremental cohorts identically.

| Screen | Origins | Pairs | No road within 300 m | No path | Pairs within 50 m | Additional cells | Prior cells lost if substituted |
|---|---:|---:|---:|---:|---:|---:|---:|
| [August value match](brazos.json) | 12,587 | 12,579 | 7 | 1 | 11,824 | 312 | 48 |
| [Nested full value and area agreement](confirm.json) | 5,567 | 5,564 | 2 | 1 | 5,325 | 197 | 64 |
| [April match with August conflict](april_only.json) | 15,695 | 15,689 | 6 | 0 | 14,723 | 393 | 47 |

The middle row is the conservative candidate. Never add it to the first row. The last row is a disjoint sensitivity study only. Median / p95 matched gaps are 28 / 54 m for August and 27 / 56 m for April only. The August screen has 330 paired lots in blocks where Census lacks a paired route. Leave those blocks unchanged.

### Evidence and exclusions

* [Brazos CAD geographic downloads](https://brazoscad.org/tax-information/gis/) and [certified data](https://brazoscad.org/certified-data-downloads/) reviewed December 26. District copyright notice, no explicit redistribution grant established on those pages. Keep source data private. The April 22 and August 11 snapshots bracket the July 30 export. Snapshot dates do not establish record currency. August lacks edit dates for 71,232 rows. All four ZIPs passed length, digest and CRC checks. Reprojecting the three data exports with the supplied layout produced byte-identical private projections.
* DBF, shape index and reader totals agree at 77,433 and 78,017. Each has ten unusable geometries. April / August repeated PID rows 157 / 162, repeated non-null geographic ID rows 65 / 72, PID column conflicts 162 / 73. Of August rows, 796 PID occurrences were absent in April. Conversely 209 earlier rows lacked a later PID. These files do not establish a complete county parcel universe.
* Verified layout 8.0.0.34, 132,377 unique properties, 132,342 G1 county entries and 670,818 unique property × entity entries. All 43 advertised counts match the export and both occurrences in the totals PDF. Checked 96,488 improvements and 298,479 details. Excluded 273 orphan improvements. No orphan details. August has 598 GIS records without a property match and 54,992 roll records without a GIS match. Roll scope includes non-real property. Never interpret these gaps as missing homes.
* Require unique PID and geographic ID in each file, both GIS PID fields equal, identical 16-character geographic ID across all three, county entity, unsupplemented real property, A1 single-family land and improvement codes, one residential improvement and one positive main-area detail, no omitted record, matching construction year, positive stable GIS living area and improvement values above zero. Require stable geometry across both dates, with Hausdorff displacement bounded at 1 mm using a conservative degree conversion and relative symmetric difference at most 0.0001. Check containment at original and rounded precision, full lot county and ZCTA coverage, positive-housing block, exact situs ZIP and block ZCTA agreement. Census ZCTAs approximate postal areas.
* Of 39,204 matches through year and GIS area, 14,764 matched the certified property improvement amount in August. Another 23,676 matched April alone. Within the August incremental screen, only 5,607 also agree on detail area and improvement amount. Requiring the same amount in April leaves 5,567. Preserve that nested shard with all three failures. The separate April-only trial requires both detail checks. Resolve valuation dates, main-area definitions and missing edits before any expansion.
* [Overlap audit](audit.json) excludes published county PID or intersected lot, repeated statewide coordinates, earlier trial coordinates and duplicate keys or locations. Neither arm intersects an earlier published location on the April geometry. All 2,872 mapped building controls reproduce published routes by coordinate with no ZCTA conflict, 39 lack a published parcel ID. These controls are separate from incremental records.

### Grid displacement

The published county points occupy 156 ZCTA × equal-area 1 km cells. The conservative supplement would bring this to 353. It reaches neither grid-only area below. The wider August screen reaches [77859](brazos_cells.csv) with one pair, sharing none of 40 paired grid cells. Two of those cells lie inside the county and 38 outside. The [April-only sensitivity](april_only_cells.csv) also reaches 77866. Even the combined sensitivity misses all 41 grid cells, including the one in 77866. Keep the grid even where trial pair counts meet or exceed grid counts.

### Other acquisition

[Conroe's Montgomery CAD layer](https://maps.cityofconroe.org/cvharcgis/rest/services/ENG/MANAGE_KML_TAX_PARCELS_1051_WGS84/MapServer/0) returned a count and 276,557 distinct object IDs. Two 1,000-row samples and descending edit-date query point to May 5, 2021. Stop at samples. Neither object IDs nor that vintage suffice for a current county join. No route or coverage credit. McLennan and Hidalgo landing pages did not yield verified bulk files. Nueces already has a pass 13 trial.

## Withheld housing estimators

Following pass 17, we tested whether keeping Census reduces error when building points concentrate on one side of a block origin in near-road or thinly represented blocks. For three or more ways, take the length of the mean unit bearing vector from Census, correcting longitude for latitude. Keep Census at length ≥0.8 if the road gap is ≤50 m or twice the way count is below housing units. Otherwise retain the pass 16 paired choice. These are experimental thresholds. No control outcome enters this rule. Never split a route pair or fill an unpaired block.

The model was fixed before scoring the new comparisons. The baseline checks on the reserved counties preceded that scoring. Treat results as exploratory. Reused the frozen learned gate from training groups 8 and 9 and calibration groups 10 and 11. The geographic comparator picks the observed way nearest the coordinate medians. In JSON, prior means pass 16 and rescue means the new rule. Loss averages absolute time error in seconds plus absolute distance error in meters divided by 15 across both destinations, then averages equally across blocks. It is a comparison score, not elapsed time.

| Reference set | Blocks / tracts | Census | Geographic | Learned | Time | Joint | Pass 16 | New |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [Lubbock development](development.json) | 391 / 60 | 39.95 | 45.10 | 39.10 | 43.20 | 42.35 | 42.35 | 39.98 |
| [Four reserved Illinois counties](distribution19.json) | 27 / 9 | 71.85 | 70.47 | 74.99 | 74.61 | 75.11 | 75.11 | 74.57 |
| [Brazos separate lots](brazos/distribution20.json) | 27 / 17 | 50.37 | 54.78 | 48.32 | 53.97 | 55.86 | 51.60 | 51.92 |

* [Illinois replay](controls.json) matched the release on 17,818 assessor records within published rounding. Excluded pass 01 training blocks and ways. Required unique parcel ID and location, matched ZIP and block, and control separation greater than 63 microdegrees in coordinate space from both training ways and Census. Fayette, Ford, Warren and Wayne contribute 15 / 2 / 6 / 4 supported blocks, 322 paired controls and 456 units. Brazos excludes pass 01 tracts and ways, withholds separate lots using the same separation rule and compares 890 paired controls in blocks containing 3,853 units. Parcel locations proxy origins. They do not validate household weights.
* The new veto changes 11 Illinois and 16 Texas blocks. Tract-bootstrap 95% intervals for new minus Census are +2.72 [−2.43, 7.51] and +1.55 [−2.67, 6.10]. Against learned in Texas the score worsens by 3.60 [0.009, 7.87]. This is a small, multiple-comparison sample. Reject promotion. Illinois strict / broader-only losses are 31.22 / 89.74 versus Census 30.82 / 86.21. Texas gives 19.62 / 54.51 versus 43.48 / 50.92 with only two strict blocks.
* Illinois mean eligible / accredited absolute errors rose from 43.57 / 43.67 to 45.50 / 45.54 s and 0.269 / 0.258 to 0.276 / 0.265 mi. Within 50 m increased from 37.0% to 59.3%. Texas errors rose from 18.87 / 22.47 to 20.75 / 24.27 s while distance moved from 0.276 / 0.278 to 0.273 / 0.276 mi. Within 50 m rose from 66.7% to 77.8%. Census and candidate destination error was zero for both endpoints on these blocks. The test offers little evidence on competing clinics.
* Geographic bias remains. The new rule hurts Fayette by 6.15 loss units while improving Wayne by 3.02. It hurts the Texas near-road subset by 5.96 and improves the far subset by 7.27. Keeping Census elsewhere, eligible / accredited MAE over all 2,671 assessed Illinois blocks rises from 22.90 / 22.95 to 22.92 / 22.97 s. On 1,228 Texas blocks the change is 14.05 / 14.00 to 14.10 / 14.04 s.
* [Simultaneous bands](bands.json) covered both times and distances for every reference in all 27 blocks of each set. Mean full widths of 470 s and 17,552 m in Illinois and 379 s and 14,141 m in Texas limit usefulness. [Missing-route audit](misses.json) found 3,664 paired and 72 unpaired assessor controls across the Illinois missing-route sample. Only 18 blocks had strict offers, with 71 paired controls. No imputation.

## Road and location experiment

[Withholding one mapped way per block](brazos_withheld.json) yielded 141 paired references and 138 paired Census origins. On 22 separated, supported blocks, same-lot centroid MAE was 2.82 / 2.77 s, versus 9.77 / 10.14 for Census and 8.68 / 9.86 for geographic. Same-lot information is unavailable on most blocks. [Three competing-edge searches](brazos_review.json) found no minute errors or destination changes on 978 primary controls, including 890 outside earlier tracts and ways. The fixed review budget was zero. This cannot validate a new ranking.

[Interior experiment](interior.json) tests whether shrinking lots by half the inradius reduces centroid shifts from narrow extensions. Compare to both the original centroid and oriented rectangle center. Require unique containment in both vintages and the same block at router precision. All 5,744 alternative points paired identically on rerun. Versus centroid, core loss changed by +0.006 on 978 primary references and −0.058 on 1,894 April-only references. On 112 secondary controls in 31 blocks absent from the primary sample and outside pass 01 tracts, the difference shrank to −0.0024, with unchanged time MAE and no destination errors. Rectangle loss was 0.960, core 0.965 and centroid 0.968. Keep the original match. Mapped building locations share the road data source and are concentrated on already covered lots.

## Next work

1. Prioritize a newer official Montgomery CAD export and countywide McLennan data on the verified Texas graph. Require independent advertised counts, a stable property crosswalk and current situs and residential evidence. Leave the stale Conroe sample closed. Reconcile Brazos August property values with the certified and GIS vintages and review redistribution terms. Use the corroborated shard as the starting point, retain every published point and grid row, and require independent controls beyond existing mapped lots.
2. Drop the unconditional one-sided veto. On development data only, test a learned-gate interaction with road gap and directional concentration. Preserve separate near and far results and simultaneous time/distance bounds. Reserve Iroquois IL (453), White IL (474) and De Witt IL (443) subject to identity, totals and prior-use checks. Do not retune on this pass. Prioritize competitive clinic boundaries for the road test.

## Private replay

Follow the [pass 17 restoration chain](../2026-12-26-pass17/README.md) for the release, router, materialized inputs and verified boundaries. Verify HeartAccess-Coverage-2026.12.26-pass18.zip against SHA256 `d2202887ee4f4edbfeca2d55d044d9c12f1eb397a2050ef5d9d2685403644f51`. Extract to a fresh p18 directory and run `(cd p18 && sha256sum --quiet -c SHA256SUMS)`. Verified 85 entries, 226 inputs, 216 code and 30 aggregate digests. All 126 tests passed. Nine outputs matched byte for byte on repeat scoring, acquisition replay or audit.

Reuse non-owner projections. The private manifest records original URLs and digests. For optional reingestion use brazoscad18.py with the archive directory and a fresh output directory, with pdftotext available. Keep private data outside Git. Use a fresh replay directory.

```bash
set -eu
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
R=research/coverage
L=again18
D=$L/results
mkdir "$L"
mkdir -p "$D" "$L/p18"
for n in p1 p5 p6 p7 p9 p10 p11 p13 p14 p15 p16 p17; do ln -s ../$n "$L/$n"; done
cp p18/{property,entity,detail,improvement,april,august}.parquet p18/source.json "$L/p18/"
python -m unittest discover -s "$R" -p 'test_*.py'
for mode in build score; do python "$R/reserve18.py" "$L" w bounds "$D" "$mode"; done
python "$R/diagnose18.py" "$L" w "$D"
for name in brazos april_only; do
 python "$R/brazos18.py" "$L" w bounds "$D" "$name"
 python "$R/mapped18.py" "$L/p18" w bounds "$D" "$name"
done
python "$R/paired18.py" "$L" w "$D" brazos
python "$R/reverse18.py" "$L" w "$D" brazos
python "$R/approaches18.py" "$L" w "$D" brazos
python "$R/review18.py" "$L" "$D" brazos
python "$R/interior18.py" "$L" w bounds "$D" build
python "$R/bands18.py" "$L" w "$D"
python "$R/confirm18.py" "$L" "$D"
python "$R/audit18.py" "$L" w "$D"
diff -qr -x README.md "$D" "$R/2026-12-26-pass18"
```

Sources include the named districts, U.S. Census Bureau, © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) and the pinned study inputs.
