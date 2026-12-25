# December 25, 2026 · Pass 12

**Experimental only.** Parent 6df7c678, main 271f3a20, release 2026.12.23, lookup 4ec576e7a1568e79. Matched the release manifest and assignment source and headers to pinned build 78d0ed2a. Restored all 11 incremental archives, the six study volumes, Expansion, Analysis, Routes 1–3 and Census Housing. All parent archive digests, 4,406 internal entries and pass 11 manifest inputs, scripts and aggregates verified. No overlapping acquisition found. No changes to published coverage, missing routes, grid, Census default or workflows. No active acquisition.

## Parcel candidates

| Area | Released county parcels | Trial origins | Both routes | Paired in previously empty parcel ZCTAs | No indexed road within 300 m | No path |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Genesee County MI](genesee.json) | 0 | 122,008 | 121,280 | 103,403 in 30 | 728 | 0 |
| [Peachtree Corners GA](ga/peachtree.json), part of Gwinnett | 107 countywide | 8,368 | 8,342 | 7,387 in 3 | 22 | 4 |

Both trials remain private and quarantined. The 129,622 pairs are modeled routes from parcel locations to eligible and accredited clinics. Each uses a verified December graph and its original labels and directional constraints. Replayed Michigan's 201,484 and Georgia's 166,964 housing blocks and repeated both parcel assignments exactly. Census housing totals are separate. Genesee has 183,087 units, 164,098 paired. Gwinnett has 330,569 units, 324,810 paired. No mapping from parcel counts to occupants, units, entrances or observed drives.

### Genesee

[Source item](https://www.arcgis.com/home/item.html?id=696272b4cb35434aac565955af30e9e0) · [Layer](https://services2.arcgis.com/PrYwGqAi1wKjoFb1/arcgis/rest/services/Parcels2025County/FeatureServer/0)

The public service credits Genesee County Land Records and GIS. Its name references 2025 and its last layer edit was March 4, 2026 UTC. The publisher's organization metadata was unavailable. The item restricts digital transfer to third parties. Keep records private. Verify authority and assessment vintage against another dated county roll before any consideration of use.

- Matched the entire 189,790 count and sorted ID inventory over 95 native pages. Before and after revision, IDs, total and [improved class 401](https://www.michigan.gov/taxes/iit/tax-guidance/credits-exemptions/hptc/homeowners/property-class-codes) count of 144,594 agreed. Zero internal FID gaps. FID serves only as a page key. Required a 10-digit packed ID, matching hyphen-stripped short ID and the same short ID prefixed by 25- in the full identifier. Flagged 723 identity failures, 711 rows with repeated identifiers and five invalid geometries. Exclusions can overlap.
- Required Lot or Tract, nonexempt, residential and explicit improved classification. Excluded condos and common areas. Of 126,323 eligible unique records, 126,169 passed the interior and overlap tests. Failed full county containment on 29, ZCTA on 1,816, block on 75 and property ZIP agreement on 2,413. Screened origins span 5,676 blocks and 34 ZCTAs. Median and 95th percentile road gap 33 and 131 m. 92,022 pairs within 50 m.

### Peachtree Corners

[City item](https://www.arcgis.com/home/item.html?id=a87aa4d1481246d6a56d7750857e2eef) · [Layer 118](https://services3.arcgis.com/jEYjQXUX2JTVoctH/arcgis/rest/services/PTC_Parcels_2022/FeatureServer/118) · [Census places](https://www2.census.gov/geo/tiger/TIGER2025/PLACE/tl_2025_13_place.zip)

The city credits Gwinnett GIS. The title references 2026, the endpoint name 2022 and the layer edit November 17, 2026 UTC. Reuse terms blank. This is a municipal subset. The remainder of Gwinnett and the tax vintage remain unresolved.

- All 10,752 features on six pages matched the before and after count, IDs and edit stamp. No internal object ID gaps. Required both PINs, both R-prefixed tax keys and positive matching LRSNs. Excluded repeated identifiers across the inventory. 497 repeat rows, 563 identity failures, one invalid polygon. Required Georgia situs, parcel type P, positive dwelling value and matching class and description for single-family residential or townhome.
- Of 8,848 eligible polygons, 8,660 were wholly within the 2025 place boundary and 8,659 passed the point checks. All passed county and block checks. 121 failed ZCTA and 197 property ZIP checks. Kept 7,013 single-family parcels and 1,355 townhomes in 153 blocks and five ZCTAs. Median and 95th percentile road gap 34 and 68 m. 7,354 pairs within 50 m.

Both screens used projected centroids (UTM 17N in Michigan, native EPSG 2240 in Georgia), strict single-lot containment before and after rounding, unique rounded positions, polygon containment in county and ZCTA, one positive-housing county block and matching block ZCTA and situs ZIP. Invalid polygons were excluded from spatial tests. ZCTAs approximate postal geography. No prior county parcel-key or point-in-lot hits or statewide coordinate collisions. [Previous trials](overlap_and_misses.json) in Macomb, Kent, DeKalb and Chatham shared no rounded points or blocks. DeKalb shared one ZCTA. No longitudinal key stability inferred from same-release fields.

**Preserve all grid areas.** Across 30 [Michigan areas](genesee_cells.csv), 1,732 distinct trial cells intersected 918 of 1,314 paired grid cells. Replacement loses 396 cells in 24 areas, 34 inside Genesee and 362 outside. Ten areas have fewer cells and eight of those pass a simple route-count check. In [Georgia](ga/peachtree_cells.csv) all three areas pass the count check but only 37 of 138 grid cells overlap. The loss of 101 includes 100 inside Gwinnett. Mapped building checks remain separate for [Michigan](genesee_building_cells.csv) and [Georgia](ga/peachtree_building_cells.csv).

## Withheld locations

One unique mapped residential way point inside the same valid lot and block gave [23,428 Genesee matches](genesee_ways.json), 23,356 common pairs, 18 centroid-only and 41 way-only. Four eligible destination disagreements, zero accredited. [Peachtree Corners](ga/peachtree_ways.json) had 418 matches, 402 common pairs, no swaps. These are proxy comparisons with shared network errors.

Stable hash sampling before screening selected one reference per block. Required more than 63 microdegrees between reference and centroid, both pairs, a paired Census point and at least three fully paired other lots. Geographic picks the point closest to coordinate medians. The medoid minimizes absolute discrepancies in both times and their difference. Only same-lot knows the target lot.

| Accredited MAE, seconds | Blocks | Census | Geographic | Medoid | Same lot |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Genesee](genesee_withheld.json) | 590 | 25.29 | 19.47 | 17.76 | 2.27 |
| [Peachtree Corners](ga/peachtree_withheld.json) | 8 | 8.00 | 17.13 | 15.88 | 0.13 |

Genesee same-lot reduction versus medoid 15.49 s [12.97, 18.84] over 74 tracts. Eligible MAE 2.33 s. Eligible and accredited distance MAE 0.0106 and 0.0100 mi. Average absolute road-gap error 15.53 m versus Census 45.37 m. The prior ±13 s band covered both times in 97.46%. Near/far splitting lowered this to 94.07%. Neither held sample overlapped pass 01 mapped blocks. The municipal sample is too small to generalize.

## Road-match warning

[Review budgets and intervals](reviews.json) · [Missed events and disjoint check](overlap_and_misses.json)

Hypothesis. The nearest alternate segment may be part of the same junction. A second search excluding every edge sharing either endpoint with the primary could improve the previous warning. Both diagnostics preserve the 300 m limit. Compare every primary field to the frozen results. A warning requires a paired primary, a competitor within 10 m of its gap and a pairing failure, destination change or at least 60 s time difference on either route. Rank by number of warnings, then smallest warning margin and stable key. Match the previous number of reviews among common pairs. No route is reassigned.

| Location reference | Reviews | Minute events | Found by gap | Pass 11 | Two searches |
| --- | ---: | ---: | ---: | ---: | ---: |
| Erie buildings | 44 | 25 | 4 | 18 | 19 |
| Fort Bend buildings | 110 | 31 | 2 | 22 | 23 |
| Kent buildings | 91 | 37 | 4 | 16 | 18 |
| Kent addresses | 317 | 383 | 16 | 78 | 79 |
| Allegheny buildings | 1,102 | 720 | 58 | 356 | 368 |
| Genesee buildings | 39 | 80 | 2 | 21 | 20 |

Allegheny, previously used for proxy comparisons but new to this diagnostic, gained 1.67 recall points [0.75, 2.77] while destination mismatches found fell from 166 to 163 of 226. Genesee lost one event. Removing 2,337 Genesee references with a way or block in the initial pass left 21,069 common pairs. At 23 reviews both warnings found 11 of 58 events versus three by gap. **Keep the previous rule for comparison.** Of 364 previous misses in Allegheny, 275 had a conflicting independent alternative beyond the 10 m margin. In Genesee this applied to 26 of 59. Simply looking past junctions did not resolve the main error.

## Housing estimates

[Assessor replay](controls.json) · [Missing blocks](misses.json) · [Genesee reverse comparison](genesee_other.json)

Baldwin, Ware, Coffee and Arenac contributed 46,576 controls in paired Census blocks and 12,148 in missing blocks. Replayed statuses, gaps, clinic IDs, times, distances and extra time within release precision. Only three of 998 missing blocks (13,361 units overall) met strict support. Among 485 Genesee blocks with screened parcels and no indexed road at the Census point, 189 had mixed parcel availability. No inferred pairs.

Hypothesis. Apply the previous simple agreement rule to an inverse-square-root cell-weighted time medoid to reduce clustering bias while preserving destinations. Use one intact pair. Require at least three mapped points with all paired, no more points than housing units, unanimous destinations agreeing with Census, each time spread ≤300 s including extra time, and each distance spread ≤3 mi. Otherwise retain Census. Refit the prior learned rule on passes 08–09. No test county used in fitting or calibration. The Genesee reverse check uses mapped points to estimate routes to other parcels, with separate lot keys and controls more than 63 microdegrees from training and baseline positions.

| Accredited MAE, seconds | Blocks | Census | Geographic | Medoid | Balanced | Worst discrepancy | Simple | Learned | Guarded balanced |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Four counties](guard13.json) | 52 | 27.73 | 27.11 | 25.64 | 25.81 | 25.62 | 26.12 | 27.53 | 26.31 |
| [Genesee other lots](guard14.json) | 476 | 28.16 | 24.23 | 22.58 | 21.95 | 22.89 | 24.19 | 23.56 | 23.59 |

- Four counties, 14 tracts, 44 switches. Eligible MAE 27.95 → 26.19 s, eligible and accredited distance errors 0.204 / 0.194 → 0.190 / 0.180 mi. Accredited bias +7.21 → −1.75 s. Within 50 m rose from 40.38% to 82.69%. No destination errors on support. Accredited error worsened by 1.31 s near roads and improved by 3.25 s farther away. Baldwin contributed 39 blocks. With Census fallback over all 3,261 assessed blocks, the change was −0.023 s [−0.072, +0.021].
- Genesee, 66 tracts, 443 switches. Eligible MAE 28.34 → 23.88 s, distance errors 0.230 / 0.216 → 0.210 / 0.213 mi. Accredited bias +14.52 → +1.08 s. Road-gap MAE 41.59 → 24.86 m. Accredited change versus Census −4.57 s [−7.80, −1.74], versus unguarded balancing +1.64 s [+0.06, +4.06]. Guarding retained Census eligible destination error of 0.111% versus 0.321% unguarded. No accredited errors. Across 4,662 assessed blocks, gain versus Census 0.467 s [0.160, 0.843]. Both fallback distance intervals include zero.
- **Uncertainty tradeoff.** Require both times for every paired control in a block to fall inside the band. A uniform 220 s full width calibrated on pass 10 achieved 82.69% and 90.34%. Scaling by half the earlier spatial range width achieved 84.62% and 96.64%. The largest county-specific calibration multiplier from passes 10 and 11 achieved 98.08% and 99.16%, with minimum regional coverage 97.44%. Mean full widths rose from 193 to 294 s and 158 to 241 s. Small regional samples and excessive width preclude adoption. [Prior ranges](range_baldwin.json) and [Genesee ranges](range_genesee_other.json) use a separate protocol.

Equal weight per assessed block. Intervals use 5,000 paired tract resamples conditional on fitted methods or fixed reviews, without multiple-test correction. Estimates from one or very few tracts are descriptive. No default change.

## Next work

1. Obtain a second county-certified Genesee vintage with improvement evidence and check persistent identifiers, georeferencing and terms. Keep the city extract separate until a complete Gwinnett inventory reconciles it. A St. Charles MO county service catalog request returned a challenge page. Look for a county bulk roll with use and improvements for its 161,144 units. Retain [earlier holds](../2026-12-25-pass11/README.md).
2. For routing, test whether a parcel's extent toward a competing segment predicts the missed conflicts beyond 10 m. Preserve existing destination warnings as a constraint. Compare at fixed budgets on new lots. Never substitute a secondary route.
3. For housing, isolate why the 33 Genesee blocks retaining Census lose time accuracy. Test the best balanced point subject to matching both Census destinations, with fallback where no matching point exists. Evaluate joint distance and time loss plus interval width at 90% minimum regional coverage. Reserve Jackson IL 17077 (454), Clinton IL 17027 (441), Woodford IL 17203 (475) and Peach GA 13225 (426) after overlap checks. Report empty support.

## Restore and replay

Private **HeartAccess-Coverage-2026.12.25-pass12.zip** · 161,937,829 bytes · SHA-256 `b4369ecf58b38a715d82c2c14ed6ddd4f170bd97633fd791c439a2bd79ea6f04` · 184 verified entries. Follow the [previous restore](../2026-12-25-pass11/README.md) through p11. Extract this archive in p12. Check the outer digest, run `sha256sum -c SHA256SUMS` in each private directory and verify the pass 12 manifest hashes from the project root. Use the recorded packages, study volumes, boundaries and compiled pinned assign binary. The materialized results and restricted pages are both included. No live refresh required. For a new inventory use genesee12.py or peachtree12.py in separate staging and review any changes to the pinned revision and counts.

92 tests passed. A separate staging run reproduced all 33 aggregate files and 67 derived private files byte for byte. Start with a fresh again directory.

```bash
set -eu
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
R=research/coverage
python3 -m unittest discover -s "$R" -p 'test_*.py'
D=again/results
P=again/p12
mkdir -p "$D" "$P"
for p in p1 p3 p5 p6 p7 p8 p9 p10 p11; do ln -s ../$p again/$p; done
cp -r p12/{leads,genesee} "$P/"
(
for stage in paired miss; do python3 "$R/holdout12.py" again w bounds "$D" "$stage"; done
python3 "$R/holdout12.py" again w bounds "$D" baseline baldwin ware coffee arenac
python3 "$R/support12.py" again w
) &
controls=$!
python3 "$R/lots12.py" "$P" w bounds "$D"
python3 "$R/corroborate12.py" "$P" w bounds "$D"
python3 "$R/paired12.py" "$P" w "$D"
wait "$controls"
python3 "$R/support12.py" again w "$D"
python3 "$R/guard12.py" again "$D" 13 14
python3 "$R/junction12.py" again w "$D" erie fortbend kent addresses allegheny genesee
python3 "$R/reviews12.py" again "$D" erie fortbend kent addresses allegheny genesee
for f in "$D"/*; do cmp "$f" "$R/2026-12-25-pass12/${f##*/}"; done
mkdir -p "$P/ga" "$D/ga"
cp -r p12/ga/{place.zip,pages} "$P/ga/"
python3 "$R/city12.py" "$P/ga" w bounds "$D/ga"
python3 "$R/corroborate12.py" "$P/ga" w bounds "$D/ga"
python3 "$R/paired12.py" "$P/ga" w "$D/ga"
for f in "$D"/ga/*; do cmp "$f" "$R/2026-12-25-pass12/ga/${f##*/}"; done
python3 "$R/audit12.py" again "$D"
diff -qr -x README.md "$D" "$R/2026-12-25-pass12"
```

Sources include Genesee County Land Records and GIS, the City of Peachtree Corners and Gwinnett County GIS, the U.S. Census Bureau, © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) and the pinned study sources.
