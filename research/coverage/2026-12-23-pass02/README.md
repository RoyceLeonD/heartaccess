# December 23, 2026 · Pass 02

Research only. No active acquisition. Main 271f3a20, release 2026.12.23, lookup 4ec576e7a1568e79. Parent 90d9b42a. No production or workflow changes. All increments below are relative to the release and exclude pass 01 Texas.

## San Francisco County, 06075

**128,412 candidate parcel points, 128,357 pairs, 55 no path, 25 new parcel ZCTAs, one new county.** Count a horizontal map lot once. Do not interpret a mapped lot as an occupied home or a unit count. The published Census model remains at 404,934 paired of 406,628 housing units here. The 18 no-path blocks and two unmatched blocks remain unresolved.

- [SF Planning land use](https://data.sf.gov/d/c5ge-t6pj) as of Dec 9, 2026, CC0, 154,742 features. [Assessor roll](https://data.sf.gov/d/wv5m-vpq2) closed year 2025, rows updated June 26, 2026, PDDL, 211,547 rows. Compared ordered pages against independent full ID projections, counts, uniqueness and revision checks. Portal ordering differs from byte sort. Use mapblklot as the join key, preserve dated planning and annual roll IDs. Neither ID guarantees permanence through lot changes. The sources share historical inputs.
- Reject grouped or analytical geography, malformed keys, non-dwellings, nonpositive residential counts and missing roll matches. Require single or multi-family use, positive roll units and area, and construction in 1800–2025. Validate supplied centroid at routing precision within a valid positive-area polygon and county. Check coordinate collisions against the batch and published California. [Exclusions](sf.json)
- Replayed 377,384 released California blocks exactly on the Dec 18–19 OSM graph, including gap, status, both sites, seconds and meters. Tested eligibility, accreditation, speed and endpoint separation. Of 130,173 inclusive points, 130,116 paired, 57 lacked paths. Every point lay strictly inside a unique 2020 ZCTA and block. The [second screen](boundary.json) held out 1,761 including one block county disagreement, five zero-housing blocks, 75 polygons extending outside the county and 1,710 outside their assigned ZCTA. Reasons overlap. Boundary mismatches can reflect vintage or precision. Never impute the excluded points.
- [Grid audit](sf_grid.csv) compares inclusive and strict columns separately. All 25 strict areas already have paired 1 km grid results. **94129 would drop from 8 paired cells to 1 paired lot**. 94158, 94111 and 94105 have 4, 12 and 22 strict pairs. Suppress parcel medians below five pairs. For 23 reportable areas the median absolute difference from the grid was 0.19 minutes, maximum 0.79. None had 30 paired grid cells. Keep both layers separate and preserve the grid. No substitution decision follows from these unequal samples.

## Does favoring a nearby road improve both drives?

The fixed challenger adds one point per five meters of road gap to the pass 01 sum of absolute deviations in seconds. This ranking never changes drive time or mixes origins. All proxy methods use identical pass 01 eligibility gates, including unanimity of training destinations. Geographic selects the observation nearest median coordinates. Central selects the pass 01 pair. The first-ID control uses way ID or map lot. No parameters fit on San Francisco.

| Mean absolute accredited error, seconds | Census | First | Geographic | Central | Gap penalty |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Existing assessor comparison](assessor.json) | unavailable | 47.09 | 38.31 | 35.90 | 36.17 |
| [New San Francisco holdout](fresh.json) | 7.63 | 9.87 | 8.00 | 6.86 | 6.85 |

These are disagreements with other modeled origins on the same graph. They do not validate actual trips. Equal block weight. Signed bias is prediction minus reference. JSON includes both drives in seconds and miles, extra seconds, separate destination errors, road gaps, hour flips, tail errors and paired 95% intervals from 5,000 cluster draws.

- **Existing controls.** Original Census points failed the road cutoff. Of 25,724 independent assessor records in 873 blocks, 1,326 lacked a road match. The 24,398 pairs cover 870 blocks. Reproduced both prior block error series. Central beat geographic by 2.40 s (1.87–2.94, 132 counties), although accredited bias was −1.63 vs −0.26 s. [State results](assessor_regions.csv) favor central in Kentucky and Pennsylvania on these controls. Missouri still favors geographic with only three blocks. Of 144 previously worse blocks against first ID, one was a floating-point tie. At 1e-7 s tolerance, 564 improved, 143 worsened and 163 tied. [Strata](strata.csv) show little benefit over geography at ≤30 s spread. Density uses total block area.
- **Fresh county.** Hash map lot with the pass 01 split before screening, hold one out in each of 4,117 blocks with four or more strict points. Of 4,490 blocks with points, 2,201 passed. All 2,201 targets and Census predictions paired. No exact target/Census coordinate overlaps. Central reduced accredited MAE vs Census by 0.77 s (0.48–1.08 across 127 tracts), and unrestricted MAE from 7.67 to 6.68 s. [Tracts](sf_regions.csv) improved in 88 and worsened in 39 for accredited time. No site or hour errors here. [Including boundary holds with a positive SF block](inclusive_sensitivity.json) gave a similar 0.75 s difference. This is a dense, selected, parcel-based trial and cannot establish rural fallback accuracy.
- **Reject the gap penalty.** It cut mean road gap from 57.1 to 42.2 m on assessor controls but increased accredited MAE by 0.26 s (−0.06 to +0.61), raised hour flips from 0.634% to 0.683%, and added 1.56 s in the >100 m band. In SF its change was −0.01 s (−0.063 to +0.041), with slightly higher mileage errors. No reliable gain. Retain central as an experimental comparator only.

## Next work

1. [Macomb County portal](https://macomb-county-open-data-portal-mcmap.hub.arcgis.com/) and [layer 10](https://services6.arcgis.com/K0qS4r8AEJxrE8em/arcgis/rest/services/Macomb_County_Parcel_Data/FeatureServer/10), Nov 28, 2026. Matched 333,069 unique object IDs to count. TAX_TYPE B 268,728 and C 64,341 do not establish dwellings. Terms blank on item e073e8402b3544628d684719c5cd79d1. Older item 820567903b58487fa6af92f5e0bfe60c returned invalid URL. Quarantine. Confirm county provenance, reuse and use-code crosswalk or independent structures before paging TAX_ID, GlobalID and geometry. Recheck version and keys. No owner fields. Otherwise take El Paso, then Hidalgo from the [queue](../2026-12-23/next_counties.csv).
2. Keep the four thin SF areas including 94129 under review alongside pass 01 Texas. Alternate Caldwell item 89158abe719b4f90897eebcd6cafde68 returned subscription unavailable. Find a current CAD roll. Preserve Lincoln Parish and Lassen holds.
3. Reserve an untouched county before scoring. Test restricting central to blocks with >30 s training spread and compare with Census and geographic elsewhere. Report availability, signed bias, tails, destination errors and both route lengths. Do not reuse SF to tune and claim new confirmation.

## Resume

Private incremental HeartAccess-Coverage-2026.12.23-pass02.zip SHA256
`106077f99142e34dd0d4420a0b016958332f4340bf2f0b070a864ac55cff43e4`.
Verify both pass archives separately with `sha256sum -c SHA256SUMS` inside each extracted root. See private manifest for upstream hashes, URLs and fields. Reuse strict.parquet and flags.parquet. sf.parquet is diagnostic and uses status-coded binary sentinels. Only strict.parquet nulls failed routes. Restore the private study per [pass 01](../README.md), including all six verified research volumes. Use fresh scratch paths, never overwrite the checkpoints.

```sh
set -eu
R=research/coverage
D=build/pass02
mkdir -p "$D" replay/assessor
cp -r pass02/sf pass02/roll replay/
cp pass02/assessor/*.parquet replay/assessor/
python3 -m unittest discover -s "$R" -p 'test_*.py'
make routing
python3 "$R/boundaries.py" --cache bounds CA
python3 "$R/sf02.py" replay w bounds "$D"
python3 "$R/boundary02.py" replay w bounds "$D"
python3 "$R/model02.py" p1/cache replay w "$D"
for f in "$D"/*; do cmp "$f" "$R/2026-12-23-pass02/$(basename "$f")"; done
```

Here w is the restored study, p1 the unpacked first pass. To rebuild controls instead of copying them, restore all 18 verified boundary ZIPs and run `references02.py p1/cache bounds replay/assessor STATE` once per pass 01 state. Fourteen tests passed. Fresh rerun reproduced all ten aggregate files and the three SF Parquet files byte for byte.
