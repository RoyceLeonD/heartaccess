# December 25, 2026 · Pass 13

**Experimental only.** No new published parcels, housing units, drives or grid replacements. No active collection. Keep the Census default. Investigate the new routing review rule on independent mapped buildings before considering any change. The strongest result is on address sites in Kentucky, where the two location proxies may share a source.

Parent f3e5e3bf, main 271f3a20, pinned build 78d0ed2a, release 2026.12.23, lookup 4ec576e7a1568e79. Verified the release manifest, assignment code and headers, restored 12 private checkpoints, the six study volumes, Expansion, Analysis, Routes 1–3 and Census Housing. Verified the 4,590 earlier checksum entries and the pass 12 manifest, including code, inputs and aggregates. No competing pass found. The prior archive SHA-256 was b4369ecf58b38a715d82c2c14ed6ddd4f170bd97633fd791c439a2bd79ea6f04.

## Nueces County, Texas

[Full screen](nueces.json) · [Roll and overlap audit](audit.json) · [Grid by ZCTA](nueces_cells.csv)

Nueces had zero release parcels and 151,255 housing units, including 146,623 with paired modeled block routes. The private trial retained 78,299 single-family parcel centroids in 4,053 blocks after screening. **78,187 have modeled routes to both an eligible clinic and an accredited center across 24 previously empty parcel ZCTAs.** Of these, 74,953 are within 50 m of the matched road. Median and 95th percentile gaps are 25 and 45 m. A further 83 lack a road within 300 m and 29 have no path. No imputation. Texas replay covered 454,927 original block locations. No coordinate collisions with earlier Texas trials in the audit.

[NCAD downloads](https://nuecescad.net/downloads-reports/) supplied July 27 and October 6 GIS packages, an October certified public export and layout files. Check lengths, SHA-256, unique ZIP members and CRCs, DBF and shape totals, record sizes, and every advertised taxing entity including zero counts. All 72 totals reconciled, with 23 zeros and 1,538,638 entity rows for 213,286 properties, of which 213,253 belong to the county. The roll has 149,007 improvements and 660,180 details. **Quarantine** until the layout version difference (8.0.33 versus export 8.0.0.34), missing parents and applicable reuse terms are resolved. The 1,031 orphan improvements have 906 keys and include 788 A1 rows. Some have GIS IDs, none entered. No raw owner roll in the checkpoint.

July has 157,104 polygons and October 157,490. October is largely valuation year 2027, used only for stability. There are 81 invalid geometries in each, 76 July-only and 462 October-only GUIDs. Object ID gaps (415,215 and 427,632) are distinct from missing download pages. Require unique concordant property and tax keys, normalized geographic IDs, stable GUID, build year and equal geometry. Require residential A1 in both versions, a positive non-omitted residential improvement and matching main area evidence in the roll. Exclude ambiguous improvements and details. 79,570 matched geometries precede the spatial tests. Projected centroid, strict interior and unique lot at both precisions, county and ZCTA geometry, positive block, published block ZCTA and situs ZIP checks all apply. ZIP codes and Census ZCTAs are different concepts. See [screen13](../screen13.py) for the precise ordering of overlapping exclusions.

**Keep the grid.** With 793 occupied trial cells, only 452 of 566 routed equal-area 1 km grid cells coincide. A wholesale switch loses 114 cells, 79 inside and 35 outside the county. Twenty areas lose at least one cell, including nine where comparing counts alone hides the loss. Keep the grid and actual parcel series separate.

## Jefferson County, Kentucky

[Screen](louisville.json) · [Paired location sensitivity](louisville_pairs.json) · [Grid](louisville_cells.csv)

The county has 356,887 housing units (355,504 with both block routes) and 11,865 released parcels. LOJIC [PVA parcels](https://www.arcgis.com/home/item.html?id=47085b87ac754d60942ea324a3b0f54f), [2013 land use](https://www.arcgis.com/home/item.html?id=3e5bd9a4b6ed42339cd458fddfd7ca50) and [address points](https://www.arcgis.com/home/item.html?id=7a6a07df6c8d4dd4b5e8b5c769157abf) yielded 293,489, 287,934 and 452,054 rows. All 518 pages matched exact ordered inventories and counts before and after. Live services can change attributes without changing IDs. Daily parcel and Tuesday–Saturday address refreshes are not a common dated snapshot. Retain metadata and liability notices privately. No redistribution clearance inferred.

Keep only parcel type zero with unique LRSN, parcel ID and GlobalID. There are 132 repeated LRSN rows, 5,886 repeated parcel-ID rows, 430,073 gaps in parcel object IDs, 28 unusable parcel geometries and 75 unusable land geometries. Use native EPSG:2246 centroids, transform to WGS84, and enforce the same county, ZCTA, block and interior filters. Excluded 11,871 prior key or lot hits. No eligible mapped residential corroboration survived those exclusions.

For a **location sensitivity test only**, require one historical single-family polygon with intersection over union ≥0.995, a single address by both keys inside both polygons, same ZIP and same positive block. Historical use and a site address cannot demonstrate a current home. ACTIVE has only one value. CAD_PRIMARY is recorded diagnostically and implies no occupancy. Of 192,748 sites, 192,705 have both routes at both locations. Six pair only at the centroid and ten only at the address. The eligible destination changes 77 times, accredited zero. Median absolute time difference is zero for each endpoint. The 95th percentiles are 14 and 15 s. Kentucky replay covered 93,089 original blocks. The hypothetical 2,862 pairs in 40242 still miss one of 15 grid cells. **Zero residential coverage credit.** Fields named ways in the Kentucky private directory refer to sites.

## Routing experiment

The primary route is always the original graph result. A diagnostic copy of the pinned router checks every original field, then finds the closest different edge and the closest nonincident alternative. Hypothesis from pass 12's missed destination changes: retain existing destination and failed-alternative warnings, then prioritize lots where a small displacement toward a competing road could matter. Approximate the required displacement along the line between the two fixed projections, relative to parcel extent in that direction. Use the smaller ratio from the two searches when either time differs by at least 60 s, the destination changes or the alternate fails. This approximates point geometry and cannot identify driveways or legal access. It never changes the route.

[Outcome-blind ranking](../blind13.py) first selects from all paired centroids in the screened comparison, including those missing a paired control. Only then score against the mapped building or site. Compare largest primary road gap, the prior 10 m margin rule, pass 12 voting, an independent-search-only margin ranking and the directional ranking. Each gets the prior rule's budget. A hit means at least 60 s difference on either endpoint, not a verified navigation error. The tract subset removes entire tracts represented in the earlier mapped residential cache and reranks. This sensitivity analysis shares records with the block subset.

| Withheld sample | Reviews | Events | Gap | Prior | Vote | Independent | Direction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Jefferson sites, fresh blocks](louisville_blind.json) | 829 | 431 | 39 | 236 | 247 | 251 | **278** |
| Jefferson sites, fresh tracts | 805 | 400 | 29 | 226 | 237 | 242 | **265** |
| [Nueces buildings, fresh blocks](nueces_blind.json) | 4 | 5 | 0 | 3 | 3 | 3 | 3 |
| [Genesee buildings, development check](genesee_blind.json) | 23 | 58 | 2 | 11 | 11 | 12 | 11 |

In the stricter Kentucky subset, 190,567 paired centroids in 210 tracts include three with unpaired sites. Recall rises from 59.25% for voting to 66.25%, a gain of 7.00 percentage points (95% paired tract bootstrap +2.84 to +10.76). Versus the stronger independent ranking the gain is 5.75 points (+2.08 to +9.40). Direction catches 51 of 77 destination disagreements versus 44 for voting and 46 for independent. It improves minute-event counts over voting in 29 tracts and worsens nine. Near roads (≤50 m) it finds 219 of 311 versus 213. Farther out it finds 46 of 89 versus 24 but spends 160 reviews there versus 86. Even with the gain, 135 large differences and 26 destination changes escape detection. No clear transfer to building controls. Retain all original matches. The [common-pair analysis](louisville_extent.json) is secondary.

### One withheld location per block

Select one control by deterministic key hash before observing outcomes. Require separate points (>63 microdegrees in the coordinate plane), both proxy pairs, baseline pair and at least three paired other lots with no failures. Geographic and route medoids use other lots only. The same-lot centroid has privileged spatial information and cannot serve as a general block estimator.

* [Nueces](nueces_withheld.json) has 3,752 [matched building points](nueces_ways.json) across 140 blocks, with zero destination disagreements. Only 14 blocks qualify. Accredited MAE is 24.50 s for Census, 17.07 for geographic, 17.64 for medoid and 1.07 for the same lot. This tiny, clustered sample gives little evidence for generalization.
* [Jefferson](louisville_withheld.json) has 3,557 eligible site comparisons across 210 tracts. Corresponding MAEs are 15.33, 14.81, 12.84 and 4.33 s. Same-lot minus medoid is −8.51 s (95% interval −9.71 to −7.43). Eligible MAE drops from 15.43 to 4.31 s versus Census, distance error from 0.118 to 0.026 miles and destination disagreement from 0.394% to 0.084%. The transferred near/far same-lot uncertainty band covers only 88.05% against 90% nominal. None of the 36 sampled missing baseline blocks is filled. Same-lot and address coordinates may be correlated.

## Housing experiment

[Released controls](controls.json) · [Missing blocks](misses.json) · [Development](choice14.json) · [New counties](choice15.json) · [Reverse check](choice16.json)

Keep the published Census point for every unsupported block. Require paired Census, at least three mapped inputs with all routes paired, and separate assessor controls for scoring. Compare a geographic representative, time medoid, spatially balanced medoid, learned pass 11 selector, pass 12 destination guard and two variants. Hypothesis: requiring only the **selected** pair to match both Census destinations could recover useful locations when other inputs disagree or exceed unit counts. Among matching intact pairs, weight each mapped point by inverse square root of the count in its 100 m cell. Minimize absolute differences from all points in both times plus extra time, or both times plus both distances scaled by 15 m/s for scoring only. Never splice two routes, convert distance to a predicted drive, count locations as units or change the destination. No exact joint match means retaining Census.

Fit the learned comparator on peer sets 8–9. Calibrate on 10–11. Use Genesee as development only. Of 33 previously retained blocks there, 17 exceeded unit count, ten exceeded spread, five were nonunanimous and one differed in destination (reasons may overlap). Selecting 32 of these lowers subgroup accredited MAE from 61.32 to 38.46 s. Test separately on Jackson, Clinton and Woodford IL and Peach GA, then on disjoint Nueces other-lot controls. No test county in fitting or calibration. Mean errors weight blocks equally. Intervals use 5,000 paired tract resamples.

| New county controls, 166 blocks in 26 tracts | Eligible MAE s | Accredited MAE s | Eligible MAE mi | Accredited MAE mi | Within 50 m |
| --- | ---: | ---: | ---: | ---: | ---: |
| Unchanged Census | 19.16 | 19.27 | .2217 | .1999 | 64.46% |
| Pass 12 guard | 18.69 | 18.74 | .2163 | .2022 | 92.17% |
| Time variant | 17.56 | 17.67 | .2309 | .2172 | 95.18% |
| Joint variant | 17.62 | 17.67 | .2111 | .1968 | 94.58% |

On 2,797 references in those blocks, accredited MAE was 18.64 s for geographic, 17.63 for medoid and 18.24 for learned. Joint minus medoid +0.05 s (−0.13 to +0.24), minus guard −1.07 (−4.07 to +0.54), minus Census −1.60 (−5.10 to +2.01). Destination disagreements stayed zero. Accredited signed bias fell from +7.24 to +0.34 s. Joint loses to Census in Jackson (19.24 versus 16.78) and on the far-road subset loses to learned (24.93 versus 24.14). The regional multiplier on half the earlier spatial range covers both times for all controls in 96.99% of blocks at 179 s mean full width, but only five of six in Peach. Across all 4,179 assessed blocks with fallback, the change is just −0.064 s (−0.206 to +0.072).

**Reject both changes as defaults.** Time alone worsens distance. Joint loses on the 56-block Texas reverse test even as near-road matches rise from 80.36% to 100%. Accredited error rises from 18.65 to 19.37 s (+0.71, −1.20 to +3.97) and .1664 to .1956 mi. Geographic scores 20.91 s, medoid 19.91 and learned 18.63. This is a direction-of-effect warning with wide uncertainty. No availability gain claimed. The 44,841 paired-block and 7,199 missing-block assessor checks reproduced original statuses, gaps, destination IDs, paired times and distances and extra time within release rounding. Of 1,068 missing blocks with 9,691 units, only four passed strict screening and one had mixed control availability. Leave all missing.

## Next work

1. Resolve the NCAD export dictionary version and omitted or unmatched parent records against a dated, complete roll. Verify source-specific reuse authority before any promotion. For Jefferson, prioritize a current PVA improvement and residential-use file keyed by both parcel and LRSN. Do not reuse historical labels as housing evidence. Retry Fresno through a current official bulk layer after the stale item failed. St. Charles returned 403 and Rhode Island 503 in this session. Check release overlap and graph compatibility first.
2. Freeze the directional ranking and budget before collecting a new county with independently mapped building points and meaningful destination competition. Test against the nonincident margin, voting and prior warning. Examine the 26 missed Kentucky destination changes privately for cases with no alternate-edge disagreement. A useful next test is reserving some reviews for small margins near competing clinic catchments while keeping failure and destination locks fixed. Track near-road recall separately. Do not optimize further on Kentucky as a fresh test.
3. For housing, test keeping Census when its road gap is small and its pair is already central in both network distance distributions. Freeze thresholds using only earlier training sets. Compare to the prior learned, guard and medoid models with all-block fallback and a per-county uncertainty target. Reserve Toombs GA (13279), Monroe IL (17133), Effingham IL (17049) and Meriwether GA (13199) pending source, overlap and availability checks. Treat all pass 13 evaluation counties as spent.

## Private restore and replay

Restore through [pass 12](../2026-12-25-pass12/README.md) with its pinned release inputs, original assignment binary, w, bounds, research tree and prior p directories. Include the Kentucky block boundaries and road, best, grid and building shards, plus east-south-central grid ZIP totals. Keep the two new private files under src/HeartAccess, validate these archive digests and extract **both into p13** with no overwritten files.

| Private file | SHA-256 |
| --- | --- |
| HeartAccess-Coverage-2026.12.25-pass13.zip | 2599f5a4ffb644c8273a75da2fdd00616528b0d51541df299c7991f2dae1bbe2 |
| HeartAccess-JeffersonKY-2026.12.25-source13.zip | d75ff34e15c00d8c5fc3a03f78b88e49016e7c2e9ab640d709cfbba3d04a77d1 |

The companion includes normalized historical land and all original field-limited service pages. The main checkpoint includes normalized lot and address tables, site and parcel observations, ranking masks, estimator errors, control shards and both source inventories. Check the manifest's input, code and aggregate maps before reuse. The main and companion checksum lists contain 103 and 523 members. The old per-pass restore shortcut that classifies every non-Coverage ZIP as a study volume will misplace this companion. Use explicit paths. For an independent reconstruction, [inventory13](../inventory13.py) reads the cached pages with ID lists. [nueces13](../nueces13.py) checks the four original ZIPs using the names and hashes in source.json. Use separate empty output directories.

98 tests passed. Fresh replay from materialized inputs reproduced 37 aggregate files and derived private outputs byte for byte. Run from the repository root in a private workspace with a fresh again directory.

```bash
(cd p13 && sha256sum --quiet -c SHA256SUMS && sha256sum --quiet -c SHA256SUMS-source13) || exit 1
set -eu
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
R=research/coverage
python3 -m unittest discover -s "$R" -p 'test_*.py'
D=again/results
P=again/p13
mkdir -p "$D" "$P"
for p in p1 p5 p6 p7 p8 p9 p10 p11 p12; do ln -s ../$p again/$p; done
cp p13/{source.json,property.parquet,entity.parquet,detail.parquet,improvement.parquet,gis08.parquet,gis10.parquet} "$P/"
(
for stage in paired miss;do python3 "$R/holdout13.py" again w bounds "$D" "$stage";done
python3 "$R/holdout13.py" again w bounds "$D" baseline jackson clinton woodford peach
python3 "$R/support13.py" again w "$D" assessor
) &
other=$!
python3 "$R/screen13.py" "$P" w bounds "$D"
python3 "$R/corroborate13.py" "$P" w bounds "$D"
python3 "$R/paired13.py" "$P" w "$D"
python3 "$R/support13.py" again w "$D" reverse
wait "$other"
python3 "$R/choice13.py" again w "$D" 14 15 16
python3 "$R/direction13.py" again w "$D" genesee nueces
python3 "$R/extent13.py" again "$D" genesee nueces
python3 "$R/audit13.py" again "$D"
L=again
mkdir -p "$P/ky"
cp p13/ky/{ky,land,addr}.parquet "$P/ky/"
python3 "$R/jefferson13.py" parcels "$P/ky" w bounds
python3 "$R/jefferson13.py" land "$P/ky"
python3 "$R/jefferson13.py" addresses "$P/ky" w bounds "$D"
python3 "$R/paired13.py" "$P/ky" w "$D"
mv "$D/louisville_building_cells.csv" "$D/louisville_address_cells.csv"
python3 "$R/direction13.py" "$L" w "$D" louisville
python3 "$R/extent13.py" "$L" "$D" louisville
python3 "$R/blind13.py" again "$D" louisville nueces genesee
diff -qr -x README.md "$D" "$R/2026-12-25-pass13"
```

Sources include Nueces Central Appraisal District, Jefferson County PVA, LOJIC, the U.S. Census Bureau, © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) and the pinned study sources.
