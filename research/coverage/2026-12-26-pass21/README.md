# December 26, 2026 · Pass 21

**Research only. No active acquisition.** Keep published Census housing, parcel routes, primary road matches and all grid cells unchanged. Montgomery County remains quarantined. The new interval test found a modest way to shorten distance ranges near competing destinations. A more aggressive reduction lost coverage. The previous joint route selector transferred well to Fulton and Kane, but did not consistently beat earlier candidates.

Started from research/coverage c84c0a49 and main 271f3a20. The release pin is 78d0ed2a, snapshot 2026.12.23, lookup 4ec576e7a1568e79. No overlapping acquisition found. Verified 173 pass 20 entries, 254 inputs, 246 code and 31 result digests, plus 5,867 earlier entries including the Jefferson companion. Restored Analysis, Expansion, Routes 1–3, Census Housing and six research volumes. Checked all 530 normalized parcel shards, the corresponding access shards used here and 12 boundary digests.

## Montgomery County, Texas · parcel observations

The release contains just 52 local parcel records. The **separate** housing baseline has 238,489 units, of which 221,523 have both modeled routes. The [Hidalgo download page](https://www.hidalgoad.org/data-downloads) still returned an application shell here. Montgomery offered a compatible Texas graph and two full GIS snapshots.

- City of Houston, Montgomery County Appraisal District [current](https://geohwp.houstontx.gov/arcgis/rest/services/03_BaseData_External/Parcels_Current/FeatureServer/3) and [historic](https://geohwp.houstontx.gov/arcgis/rest/services/03_BaseData_External/Parcels_Historic/FeatureServer/38) polygons. Counts, ordered inventories and page contents reconciled for 329,989 and 322,899 features across 165 and 162 pages. Rechecked inventories and metadata after capture. Requested no owner fields. OBJECTID checks paging only. Repeated PARCEL_ID affected 1,122 current and 9,260 historic rows. Current-only and historic-only row counts by ID were 12,123 and 701. Invalid or absent geometry excluded 66 and 54.
- Both descriptions give March 27, 2025. Current TAX_YEAR is 2026 on 329,043 rows and missing on 946 (−1 in [the audit](mont.json)). All historic records say 2024. The layer credits MCAD and no explicit reuse grant was established. Completeness against the GIS service leaves the assessor roll, effective date and reuse unresolved.
- A [July 2023 H-GAC / TNRIS mirror](https://www.arcgis.com/home/item.html?id=50470bd911ca4f90ad218e0606629146) provided a supplemental postal check. Verified all 282,669 point IDs and 142 pages, pre/post edit metadata and digests. Its accuracy, completeness and currency are unassured. No street or owner attributes requested. Excluded the restricted [MCECD](https://www.arcgis.com/home/item.html?id=cf0e391af4fb490ba99bb75dde1a92db) and [MCAD](https://www.arcgis.com/home/item.html?id=44060ff2f5d94a2381f4c8f52ded3c34) views after metadata review.
- Required a unique positive integer ID, A1 in both tax years, unchanged positive improvement area and same build year in 1700–2022. Of 184,362 eligible in both, 182,479 agreed on attributes and 181,663 passed the footprint checks (approximate 1 mm Hausdorff limit and symmetric difference at most 0.01% of area). A single interior address point with distinct rounded coordinates, correct FIPS, source, acquisition month and ZIP pattern had to be exclusive to the same lot across vintages. 164,408 passed. Checked centroid exclusivity, whole current polygon in county and ZCTA, a unique positive-housing block, agreement of postal code with both ZCTAs, and conflicts with release keys, occupied lots and coordinates. Excluded 33 otherwise qualifying release conflicts. No exact coordinate duplicates against the earlier Texas trials checked in [audit21](../audit21.py). ZCTAs approximate postal areas. An address alone never qualified a parcel.

**Routing.** Two identical runs per candidate, replaying 454,927 Texas baseline rows. Of 161,920 centroids in 4,770 blocks and 27 ZCTAs, 158,918 reached both eligible and accredited clinics, 2,772 lacked a road within 300 m and 230 lacked a path. 134,281 pairs had a road gap at most 50 m. The median and 95th percentile were 29 and 91 m. Among the pairs, 9,156 are in 189 blocks where the published Census origin lacks both-route support. This cannot establish a drive for any housing unit.

**Grid displacement.** In the 23 newly represented grid ZCTAs, 141,008 pairs occupy 1,956 cells. Only 1,205 of 1,671 paired grid cells overlap. Replacing the grid loses 466 cells (107 inside and 359 outside the county), with some loss in 22 areas. In 77327, two candidates would displace coverage of 196 of 198 cells. Keep every grid cell and track the 751 parcel-only cells separately. The geometric union is 2,422 cells, never a household count. See [per-area comparisons](mont_cells.csv) and [independent replay](audit.json).

**Origin checks.** [Mapped buildings](mont_ways.json) gave 9,707 same-lot, same-block comparisons, 9,646 common pairs, five centroid-only and one building-only. One eligible destination differed and no accredited destination differed. The [independent road probe](probe_independent.json) flagged 59 and caught 13 of 18 large time discrepancies. Retain as a review signal only. Alternative approaches share the road graph. The [postal experiment](postal.json) paired 158,797 of 161,765 same-block points. Relative to centroids, 103 gained both routes and 74 lost them. With one preselected building per block, separated locations and earlier sample tracts excluded, 77 common blocks in 40 tracts remained. Postal placement raised near-road matches from 81.82% to 85.71% but changed combined loss by +0.49 (95% interval −1.00 to +2.54) and did not fix destination error. Reject substitution. Keep [building-only displacement](mont_building_cells.csv), [withheld building](mont_withheld.json) and [different-lot controls](mont/mont_other.json) separate from the parcel totals.

## Housing and route models · held-out assessment

**Hypothesis.** A wide range spanning two plausible destinations wastes width between them. Keep the original predictions and calibrated margins, but measure the union of intervals around the chosen point and different-destination neighbors. A stronger variant also limits distance margins relative to time. Evaluate these separately from choosing the origin.

**Protocol.** Withheld counties, removed pass 01 sample tracts and building IDs, and required non-nearest county assignment, correct evidence, distinct IDs and coordinates, unambiguous block interior, matching ZCTA and separation greater than 63 microdegrees from the Census origin and mapped training points. The separation is in coordinate space. All controls are assessor proxies routed on the pinned graph, with shared network errors and no observed travel times. Replayed 666,083 controls with zero status, road gap, eligible or accredited ID discrepancies and no time or distance outside release rounding. 665,172 paired, 421 had no road in range and 490 had no path. These cohorts start with paired Census blocks, so they cannot validate filling any missing housing route.

The broader model comparison uses at least three mapped residential ways with every way paired and paired controls. Strict subsets additionally apply the earlier size, spread and unanimity checks. Compare with the unchanged Census pair, the mapped origin nearest the coordinate medians, the learned decision to use a time medoid, the medoid alone, the previous aligned selector with joint fallback, and the joint selector. Joint minimizes paired absolute time and distance error among observed routes matching both Census destinations, downweighting dense 100 m cells. Keep Census if none match. No synthetic drive. Loss averages the two endpoint absolute errors in seconds plus meters divided by 15, then averages controls within blocks and weights blocks equally. Intervals for differences use 5,000 paired tract bootstrap draws. These intervals describe sampled geography and do not adjust for multiple experiments.

| Withheld geography | Blocks / tracts | Paired controls on support | Census | Geographic | Learned | Time medoid | Previous aligned | Joint |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [Fulton GA and Kane IL](fresh/scores.json) | 7,320 / 357 | 157,148 | 29.88 | 27.47 | 28.60 | 25.06 | 24.97 | 24.62 |
| [Maricopa AZ and Philadelphia PA, competing](competing/scores.json) | 893 / 140 | 10,036 | 32.04 | 32.27 | 31.46 | 31.26 | 30.75 | 30.44 |
| [Orange CA, competing](orange/scores.json) | 85 / 26 | 2,193 | 39.03 | 46.99 | 39.36 | 42.80 | 37.91 | 39.26 |
| [Clayton and Forsyth GA, Bucks PA](reserve/anchor.json) | 907 / 143 | 41,397 | 41.10 | 43.03 | 39.51 | 41.02 | 40.73 | 40.59 |

- Fulton and Kane joint loss changed by −5.25 versus Census (95% −6.21 to −4.50), −2.84 versus geographic and −0.35 versus aligned (−1.12 to +0.08). Eligible and accredited absolute errors fell from 14.75 / 14.80 s and 211 / 242 m to 12.03 / 12.02 s and 179 / 199 m. Signed time bias changed from +4.31 / +4.42 s to −0.54 / −0.61 s. Near-road share rose from 58.80% to 93.37%. Gains persisted for Census road gaps above 50 m (33.82 to 26.72 loss) and at or below 50 m (27.11 to 23.15).
- Joint preserves destination errors by design. The share with either destination wrong averaged 0.057% in Fulton/Kane, 13.78% in Maricopa/Philadelphia (eligible only), and 10.42% in Orange (5.49% eligible, 4.94% accredited). Orange’s eligible and accredited distance errors worsened from 289 / 346 to 319 / 363 m despite better times. In Philadelphia, aligned beat joint 29.66 to 30.35. In Maricopa, joint won 30.45 to 30.91. Do not extrapolate the pooled advantage.
- [Holding Census outside support](audit.json) reduced the Fulton/Kane improvement to 3.26 across 11,789 assessed blocks. Maricopa/Philadelphia improved by 0.64 across 2,255, Orange worsened by 0.02 across 1,176 and the reserve improved by 0.05 across 9,631. These are assessed blocks only. Failures remain unavailable.

### Uncertainty tradeoff

Use pass 20 scale and calibration, then [fit](fit.json) the 90% order statistic of the largest standardized miss per block on earlier Cook, Harris, Ingham and Lake geography. Use the largest county factor capped at one. This barely shortens Census (0.984) and leaves joint at one (Lake would require 1.033). Do not rely on uniform shortening. No Dallas, Denton or test outcomes used for fitting.

For each endpoint, use alternative destinations among the nearest ten paired Census points including self within approximately 1.6 km by the previous fixed scaling. The pass 20 envelope spans intervening gaps. Split omits the gaps. The exploratory cap additionally limits distance radius to 25 times the scaled time radius before rounding in meters. This is a width heuristic. Each block counts as covered only if **all** paired controls fall inside all four marginal sets. This does not certify a destination, a feasible trip, or a joint probability distribution. Width is union length averaged over endpoints and blocks.

| Joint selector | Envelope / split / capped distance width, m | Envelope / split / capped coverage | Same-width centered coverage |
|---|---:|---:|---:|
| Fulton and Kane | 4,562 / 4,562 / 2,572 | 95.44 / 95.44 / 92.23% | 92.17% |
| Maricopa and Philadelphia | 5,649 / 5,444 / 3,298 | 98.43 / 98.43 / 96.53% | 88.13% |
| Orange | 8,375 / 8,336 / 5,035 | 98.82 / 98.82 / 94.12% | 88.24% |

**Keep split as a candidate.** It saved 205 m on competing Maricopa/Philadelphia blocks with no observed loss. With unchanged Census predictions, the same test saved 203 m and retained 98.66%. The larger cap cut joint distance width by 41.6% there, winning 8.40 percentage points against same-width centered bands (95% +5.93 to +10.84) but losing 1.90 points against the envelope (−2.90 to −1.00). In Fulton/Kane the cap lost 3.21 points (−3.77 to −2.66). Only 35 blocks in six tracts there had competing destinations and coverage was just 85.71% even before capping. Orange capped coverage had a wide 84.38–100% interval. Reject a universal cap. The scores files include separate time, distance and endpoint misses.

**Sparse reserve.** A second hypothesis was that fewer than one way per two units should favor routes closer to Census. Add a quarter of total way weight to the Census discrepancy in the joint objective, retaining exact paired candidates. On 380 sparse blocks (31,670 controls) this reduced joint loss from 60.75 to 59.55 (−1.20, 95% −1.86 to −0.58), but lost to Census at 57.07 and the learned gate at 55.78 (+3.77, +0.49 to +7.08). Forsyth alone worsened from 78.62 Census to 93.09. Reject the adjustment.

## Next work

1. Keep Montgomery private. Seek MCAD roll control totals, authoritative effective dates, A1 semantics, parcel split/merge history, a current postal cross-check and explicit terms for reuse. Resume Hidalgo (294,902 housing units) or McLennan with official dated bulk files. Never replace the grid on a whole-ZCTA switch.
2. Reserve Montgomery **PA** (42091, source 133) and Lancaster PA (42071, source 132) subject to evidence and prior-use checks. Inventory suggests 244 and 221 potential competition blocks before requiring mapped ways or controls. Test a frozen rule using the learned decision for sparse blocks and joint elsewhere. Compare to both components, aligned, medoid, geographic and unchanged Census, including fallback. Repeat split without the cap and check lower-tail coverage by endpoint, county and road gap. Do not tune on this pass, Dallas or Denton.
3. Retain a separate missing-route study. Require independently verified road access on both sides of any proposed match. Prioritize the 189 discordant blocks for manual source validation before attempting a housing change.

## Private replay

Follow [pass 20 restoration](../2026-12-26-pass20/README.md) including earlier dependencies, checked boundaries, normalized shards and rebuilt assignment binary. Add both parcel and access shards for GA 38/45/46, IL 59, PA 126/135, AZ 6 and CA 322 against research.json. Restore California road and best labels from Routes 3 and buildings from Expansion. Verify HeartAccess-Coverage-2026.12.26-pass21.zip SHA256 `33ceac90f05dc05ce740f192e7568900c9da38318837d501319a4f07551725a5`. Extract into a fresh p21. Check all 580 entries. The manifest records 276 inputs, 260 code and 41 aggregate hashes. No observations belong in Git.

142 tests passed. Repeated Montgomery screening and routing, model development, all three interval tests, the sparse reserve and final audit matched byte for byte on their aggregate outputs. To resume without reacquiring anything, verify the archive, manifest and hashes and read the materialized files. For a full regeneration use an isolated working directory, with the saved p21 kept read-only. Optional captures use houston21.py with a fresh private directory, and address21.py with that directory and index 0. Do not mix source versions.

```bash
set -eu
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
(cd p21 && sha256sum --quiet -c SHA256SUMS)
R="$PWD/research/coverage"
python -m unittest discover -s "$R" -p 'test_*.py'
mkdir again21
cd again21
mkdir p21 results
for n in 1 5 6 7 9 10 11 13 14 15 16 17 18 19 20; do ln -s ../p$n p$n; done
ln -s ../w w
ln -s ../bounds bounds
for k in 2026 Montgomery_County_Address_Points 2024; do
  ln -s "../../p21/$k" "p21/$k"
  python "$R/mont21.py" p21 w bounds results "$k"
done
for s in screen route; do python "$R/mont21.py" p21 w bounds results "$s"; done
python "$R/mapped21.py" p21 w bounds results mont
python "$R/postal21.py" p21 w bounds results
for s in paired approaches; do python "$R/${s}21.py" . w results mont; done
python "$R/review21.py" . results mont
python "$R/reverse21.py" . w results mont
for s in fulton kane replay baseline score; do python "$R/holdout21.py" . w bounds results "$s"; done
for s in phila maricopa replay baseline; do python "$R/holdout21.py" . w bounds results "$s" competing; done
for s in orange replay baseline; do python "$R/holdout21.py" . w bounds results "$s" orange; done
for s in fit competing fresh orange; do python "$R/bands21.py" w results "$s"; done
for s in clayton forsyth bucks replay baseline; do python "$R/holdout21.py" . w bounds results "$s" reserve; done
python "$R/anchor21.py" w results
python "$R/audit21.py" . w results
diff -qr -x README.md results "$R/2026-12-26-pass21"
```

Sources include MCAD via the City of Houston, H-GAC via the TNRIS mirror, the U.S. Census Bureau, © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) and the pinned study inputs.
