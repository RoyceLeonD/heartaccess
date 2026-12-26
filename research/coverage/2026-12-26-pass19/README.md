# December 26, 2026 · Pass 19

**Research only. No active acquisition.** Retain the published Census default, primary road assignments, parcel points and complete grid. No new home or trip inferred. All Gregg observations are quarantined. The new destination rule improved on the learned comparator in two fresh counties, but trailed a simple geographic rule there and did not consistently improve on the first two counties.

Started at research/coverage 73c0e269 and main 271f3a20, which pins 78d0ed2a (2026.12.23), lookup 4ec576e7a1568e79. No concurrent acquisition found. Verified pass 18 against its ledger and all 85 internal hashes. The chain through 18, including the Jefferson KY companion, covers 5,758 internal entries. Matched all 226 parent inputs, 216 code files, 30 aggregates and 530 normalized parcel shards. Restored the private Analysis, Expansion, Census Housing, Routes 1–3 and six Research volumes. Matched the 12 boundary digests. Used the unchanged pinned router for all primary routes.

## Destination errors near competing clinics

**Hypothesis.** When several observed building points in a block strongly agree on a different destination pair from Census, selecting one complete alternative route pair should reduce destination error. The candidate starts with the pass 11 learned decision. Switch to the time medoid only when four or more paired ways are present, at least 80% agree on both its IDs and the geographic selection agrees with it. The geographic selection is the actual way closest to the coordinate medians. Neither method combines destinations, times or distances from different origins.

We deliberately selected difficult geography using only baseline routes. In the statewide set of paired block origins, require a different eligible or accredited destination among the ten nearest points including self, within approximately 1.6 km. The fixed conversion uses 0.085 and 0.111 m per longitude and latitude microdegree. Exclude all pass 01 tracts and previously used way IDs. Withhold assessor locations with unique IDs and coordinates, land-use evidence, block and ZCTA agreement and separation greater than 63 microdegrees in coordinate space from both Census and mapped ways. Require three or more ways and all paired for block comparisons. Compare routes to withheld parcel locations on the same graph. These are proxy discrepancies, not observations of actual travel. Blocks have equal weight, with controls averaged inside each. Results are conditional on competition and support.

[Cook IL and Harris TX](contest/controls.json) replayed 174,406 assessor records, including 198 unpaired. [Lake IL and Ingham MI](fresh/controls.json) replayed 16,960, including 35 unpaired. Status, primary road gap, both destination IDs, times and distances agree with the release within published precision. The second pair of counties was reserved for transfer after the first experiment. Neither pair overlaps the estimator training or original calibration counties.

| Held-out comparison | Blocks / tracts | Paired controls | Census | Geographic | Learned | Medoid | Vote |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Cook + Harris, either destination wrong](contest/exact.json) | 1,698 / 280 | 31,619 | 13.88% | 15.45% | 13.88% | 15.30% | 13.86% |
| [Lake + Ingham, either destination wrong](fresh/exact.json) | 272 / 43 | 5,796 | 13.14% | 10.03% | 13.14% | 10.89% | 11.26% |
| Cook + Harris, paired loss | 1,698 / 280 | 31,619 | 28.53 | 30.30 | 28.42 | 29.15 | 28.22 |
| Lake + Ingham, paired loss | 272 / 43 | 5,796 | 38.82 | 32.36 | 36.91 | 30.61 | 34.36 |

Loss averages absolute time error in seconds plus absolute distance error in meters divided by 15 over both endpoints. It is a score. The table uses the exact router results. The standard [first](contest/gate21.json) and [transfer](fresh/gate22.json) reports use release rounding and include all previous comparators, per-county results, strict and broader support, road-gap strata and Census fallback. Intervals below use 5,000 paired tract bootstrap draws.

* Cook + Harris had 72 switches. Either-destination error changed by −0.02 percentage points against learned (95% interval −0.71 to +0.61). It improved in Harris and worsened in Cook. The candidate beat geographic by 1.59 points here. In the near-road stratum it worsened against learned by 0.35 points. In the far stratum it improved by 1.84 points. Restricting switches to the far stratum as a follow-up gives −0.31 points overall here but only three switches on transfer, with the transfer interval touching zero.
* Lake + Ingham had seven switches. Against learned, either-destination error fell 1.89 points (−3.64 to −0.62) and paired loss fell 2.55 (−5.70 to −0.38). Against geographic, the vote had 1.23 points more destination error (+0.09 to +2.61). The medoid also beat the vote on paired loss. The small switch count and regional reversal rule out promotion.
* In the transfer comparison, eligible / accredited destination errors were 8.48 / 4.67% for Census, 6.95 / 4.30% for the vote and 6.24 / 3.78% for geographic. Eligible / accredited MAE changed from 18.55 / 18.90 s and 0.169 / 0.206 mi for Census to 16.15 / 16.24 s and 0.153 / 0.186 mi for the vote. Matches within 50 m rose from 69.49% to 76.84%, versus 97.06% for geographic. Holding Census elsewhere across all 773 assessed transfer blocks, time MAE moved from 17.61 / 17.50 to 16.76 / 16.56 s. Availability stayed fixed.
* [Joint uncertainty](bands.json) requires both times and distances to cover every paired control in each block. Original calibration groups 10 and 11 covered only 86.22% of Cook + Harris for Census and learned, and 86.81% for the vote. For the transfer test, keep the original marginal scales and widen the joint multiplier to at least each first-stage county's finite-sample 90% quantile of the maximum scaled residual. Vote coverage increased from 89.71% to 93.38% (90.00–96.45%). Mean full widths increased from 179 to 225 s and 5,979 to 7,550 m. Lake reached 90.14% and Ingham 94.53%. This is a width tradeoff. No general coverage guarantee.

## Housing model

The pass 18 follow-up tests an interaction between directional concentration and road gap. With prior support and same-destination constraints, require predicted benefit above 5 for concentrated ways (mean unit bearing length ≥0.8) within 50 m of a road, above 0 for dispersed ways (≤0.5) farther away, and above 1 otherwise. Trained only on groups 8 and 9. In the gate files, rescue is this interaction, directional is pass 18, prior is pass 16, and vote is the separate destination experiment.

| Geography | Supported blocks | Census | Geographic | Learned | Joint | Pass 18 | Interaction |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Lubbock development](development.json) | 391 | 39.95 | 45.10 | 39.10 | 42.35 | 39.98 | 38.82 |
| [Reserved Illinois](gate19.json) | 23 | 53.38 | 47.37 | 52.02 | 53.60 | 52.40 | 51.76 |
| [Gregg separate lots](gregg/gate20.json) | 132 | 35.70 | 40.50 | 34.96 | 35.70 | 32.44 | 35.63 |
| Cook + Harris | 1,698 | 28.54 | 30.31 | 28.43 | 28.73 | 28.30 | 28.37 |
| Lake + Ingham | 272 | 38.81 | 32.36 | 36.90 | 32.88 | 35.33 | 36.84 |

Reject the interaction. It worsened Gregg by 0.67 against learned (+0.06 to +1.70) on five changed decisions and barely moved either competition cohort. Gregg excludes old tracts and overlapping lots, with 367 separate controls. Iroquois, White and De Witt yielded 4, 15 and 4 supported blocks respectively with 359 paired controls. [Illinois replay](controls.json) checked 17,795 assessor records. [Unpaired Census screening](misses.json) found 3,268 paired and 43 unpaired control locations in the separate missing-route sample. Do not transfer a successful drive to any missing block.

## Official parcel work

The [Texas statewide program](https://geographic.texas.gov/stratmap/land-parcels.html) catalogs 254 county resources in each of the 2025 and 2026 collections, both marked CC0. For Montgomery, McLennan and Hidalgo, all six listed ZIP requests returned HTTP 403 on December 26. The current mapping service rejected count, ID and sample queries as unsupported. Saved catalog metadata and lengths privately. Neither the catalog nor the old Conroe sample establishes usable coverage. The priority includes Hidalgo with 294,902 housing units and no released parcel observations and Montgomery with 238,489 units and only 52 observations.

### Gregg County, TX

Zero released parcel records. Census has 49,239 paired housing units of 53,212. [Gregg CAD downloads](https://gcad.org/downloads/) describe approximate boundaries for informational use. Copyright notice present. No explicit redistribution grant established. All five original resources passed byte count and digest checks. Checked ZIP integrity, DBF and SHX counts, reader counts, roll widths, CAMA sheet dimensions and printed county totals. Private projections omit owner and address data except situs ZIP.

* The 2025 ownership polygons contain 77,840 rows. September 8, 2026 GIS contains 76,340. Each has 67 invalid or missing shapes. Repeated property ID rows number 31,651 and 29,811. Text versus numeric ID conflicts number 713 and 972. No usable situs ZIP on 1,461 and 1,613. The 2025 CAMA table has 63,067 rows, 1,428 repeating a PID.
* The 2026 real export has 63,870 property rows and 252,777 area rows, no orphan area records and 221 repeated PID rows. The August 5 printed county total of 130,149 covers a broader inventory. More importantly, the A1 category lists 32,712 against 32,914 A1 rows and 32,882 distinct A1 PIDs in the real export. **The 170-ID difference remains unresolved.** GIS has 1,018 rows without a roll key and the roll has 6,333 without a GIS key.
* Require unique and matching property identifiers and roll strap, GGG, identical geographic ID, exact A1 single-family use, one residential main area, positive improvement and area evidence, matching heated and main area, prior living area and situs ZIP, and a plausible prior construction year. Require stable footprints across vintages, unique interior containment before and after coordinate rounding, full county and ZCTA coverage, positive-housing block and matched block ZCTA. ZCTAs approximate postal areas.
* [Current value](gregg.json) matched only 111 of 18,866 through stable area. After geometry and boundary checks, 103 of 103 paired, 89 within 50 m. [Prior value](vintage.json) isolates 7,270 other locations where both maps agree with 2025 CAMA on value and ZIP but conflict with 2026 valuation. Of these, 7,258 paired, seven had no road within 300 m and five no path. 6,756 pairs were within 50 m. Median / p95 gaps were 31 / 77.6 m and 30 / 60 m respectively. Repeated all routes identically and replayed 454,927 Texas block routes. No coverage credit for either cohort.
* [Cross-pass and grid audit](audit.json) checks statewide released locations, earlier private trials and disjoint keys and coordinates. For displacement only, their [union](union_cells.csv) has 6,291 pairs in seven grid ZCTAs yet overlaps only 220 of 510 paired cells. Replacement would lose 290 cells, 66 inside Gregg and 224 outside. Six areas have at least as many pairs as grid points but fewer occupied cells. Keep the grid.
* [Independent location comparison](gregg_ways.json) matched 5,320 mapped ways in the same lots and blocks. There were 5,318 common pairs, one centroid-only success, no destination swaps. [Withholding one way per block](gregg_withheld.json) produced 247 separated, supported comparisons. Same-lot time MAE was 0.77 s for both endpoints versus 13.00 / 13.04 s for Census. The same-lot result needs information unavailable in uncovered regions. [Alternative road searches](gregg_review.json) caught five of six minute-scale discrepancies at ten reviews using the previous warnings, versus zero with gap alone. Reordering did not improve on the previous approach. Keep the primary match.

## Next work

1. Keep Gregg quarantined. Reconcile the A1 reporting unit, repeated ownership polygons, tax dates and permission for reuse. Prefer a current district export for Montgomery, McLennan or Hidalgo. Recheck official availability before retrying statewide downloads. If blocked, pair the Smith CAD real roll with county GIS.
2. Reserve Collin TX (150), Ottawa MI (85) and Kalamazoo MI (81), subject to inventory and prior-use checks. Stress test the simpler medoid and geographic selection against the learned gate and vote. Include ordinary blocks as a separate sample. Study destination disagreement by road gap and spatial coverage, especially Cook's near-road failures. Do not fit thresholds on the transfer results. Keep full uncertainty widths and look for narrower calibrated bounds.

## Private replay

Follow [pass 18 restoration](../2026-12-26-pass18/README.md). Verify HeartAccess-Coverage-2026.12.26-pass19.zip against SHA256 `a676ffb3be70b4436c27b3851b7b6277d4df54a5ca630085e498742ded3c9bdb`. Extract to a fresh p19 and run `(cd p19 && sha256sum --quiet -c SHA256SUMS)`. Verified 109 entries, 242 inputs, 232 code and 41 aggregate hashes. All 131 tests passed. Six aggregate files matched byte-for-byte on repeat audit and scoring.

Restore all prior shards referenced by audit19 and the pass 16 Lubbock transfer. Check both parcel and access shards for IL sources 57, 60, 443, 453, 474, TX 203 and MI 80 against research.json. Use the non-owner projections below. For optional reingestion, gcad19.py accepts the original download folder and a fresh projection directory. cama19.py takes the 2025 XLSX path and that directory. Original URLs and hashes are in the private manifest. Keep all observations outside Git.

```bash
set -eu
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
R=research/coverage
L=again19
D=$L/results
mkdir "$L"
mkdir -p "$D" "$L/p19"
for n in p1 p5 p6 p7 p9 p10 p11 p13 p14 p15 p16 p17 p18; do ln -s ../$n "$L/$n"; done
cp p19/{current,earlier,nal,bldsar,cama}.parquet p19/source.json "$L/p19/"
python -m unittest discover -s "$R" -p 'test_*.py'
for mode in build score; do python "$R/reserve19.py" "$L" w bounds "$D" "$mode"; done
python "$R/diagnose19.py" "$L" w "$D"
for name in gregg vintage; do python "$R/gregg19.py" "$L" w bounds "$D" "$name"; done
python "$R/audit19.py" "$L" w "$D"
python "$R/mapped19.py" "$L/p19" w bounds "$D" gregg
for part in paired reverse approaches; do python "$R/${part}19.py" "$L" w "$D" gregg; done
python "$R/review19.py" "$L" "$D" gregg
for region in contest fresh; do
 names="cook_il harris"
 if [ "$region" = fresh ]; then names="lake_il ingham"; fi
 for stage in $names replay baseline score; do
  python "$R/contest19.py" "$L" w bounds "$D" "$stage" "$region"
 done
 python "$R/check19.py" "$L" w "$D" "$region"
done
python "$R/bands19.py" "$L" w "$D"
diff -qr -x README.md "$D" "$R/2026-12-26-pass19"
```

Sources include the named districts, Texas Geographic Information Office, U.S. Census Bureau, © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) and the pinned study inputs.
