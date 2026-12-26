# December 25, 2026 · Pass 16

**Research only. No active acquisition.** The two Texas screens produce 71,383 incremental modeled pairs after removing overlap. Preserve the release, including every existing building point and grid cell. No change to housing, production routing or publication status.

Started at 98f48792 on research/coverage and 271f3a20 on main. The main release pin is 78d0ed2a, 2026.12.23, lookup 4ec576e7a1568e79. Matched the release manifest and routing sources with the pin. Restored passes 1–15 and the Jefferson KY companion. Verified 5,429 internal checksums, 12 boundaries and all 191 input, 171 script and 43 aggregate digests from pass 15. These include Analysis, Expansion, Routes 1–3, Census Housing and six private research volumes. No overlapping session found.

## Actual parcel candidates

Texas replays reproduce the published assignments on all 454,927 Census block origins. Each pair covers eligible and accredited destinations, with separate time and distance to each. Identical repeat routes are required on candidate lots. Counts are locations, with no inference about occupancy, entrances or observed drives.

| County and scope | Records | Paired | No road within 300 m | No path | Paired within 50 m | Gap p50 / p95 |
|---|---:|---:|---:|---:|---:|---:|
| [Lubbock additions](lubbock.json) | 71,042 | 71,023 | 9 | 10 | 70,583 | 21 / 28 m |
| [Cameron full recheck](cameron.json) | 30,714 | 30,663 | 39 | 12 | 26,958 | 27 / 77 m |

**Count only 360 Cameron pairs as new.** Of the 30,714 locations, 30,349 share earlier trial IDs and one more overlaps by geometry or position. The [remaining 364](earlier.json) produced 360 pairs. Do not sum the full trials. The [cross-pass audit](audit.json) checked the two incremental sets against each other and prior Texas coordinates. Of the 71,383 pairs, 158 fall in blocks whose Census origin failed the road cutoff. Leave those blocks unchanged.

### Lubbock

The [city GIS parcel service](https://pubgis.ci.lubbock.tx.us/server/rest/services/Egov_CSS_PrettyMap/MapServer/1) describes city limits and monthly appraisal updates. It credits city GIS and Storm Water, Lubbock Central Appraisal District and the county. No express reuse grant verified. This is a city inventory within a sparse county. It does not establish county completeness.

The advertised 108,608, the full ID list, the [release source](https://pubgis.ci.lubbock.tx.us/server/rest/services/InspectorAddress/MapServer/1) ID list and 55 ordered geometry pages agreed. No gaps or repeated object IDs. Checked the first 2,000 records independently without geometry. All 13,385 released feature ID and PIN pairs agree. No countywide identity guarantee from object IDs alone. Read geometry in WGS84 and calculate centroids in EPSG 2276. Reject empty or invalid geometry, missing or repeated PIN, APN, LCADID or GlobalID, absent edit date or dates outside the study window. Observed 34 invalid geometries, 168 missing edits and repeated rows on PIN (2), APN (46) and LCADID (320). Latest edit December 23. Treat edit dates as feature metadata, with assessment vintage unresolved.

Of 84,357 A1 records, 83,949 pass the identifier, date, positive improvement and geometry screen. Require unique centroid containment at original and rounded precision. Exclude released IDs, lots containing published points and shared statewide coordinates. Require full lot coverage by county and ZCTA, a unique positive-housing block and block ZCTA agreement. There is no independent situs ZIP field. **Quarantine all 71,042** pending confirmation of local A1 coding, improvement evidence, independent situs data and source terms. All have R-prefixed LCADIDs. No new published parcel ZCTA.

### Cameron

The [district export page](https://www.cameroncad.org/Pages/Data) provides the July 23 certified roll and November 22 GIS export with November 20 geometry. Verified both content lengths, hashes, member CRCs, dictionary offsets, state code definition and the shape index, DBF and reader counts. The bundled disclaimer describes property information as public domain without warranty and geometry as approximate for informational use. Preserve private files and review reuse separately.

The PDF and entity table agree on all 46 counts totaling 1,359,127 rows. County total 224,136 rows on 221,959 distinct keys. Repeated entity-key rows total 23,236. Two 9,925-byte property rows differ from the 9,924-byte dictionary layout and were excluded. The remaining 224,137 rows contain 3,845 rows with repeated keys. Two entity keys lack a retained property. One orphan improvement among 176,852, no orphan details among 961,790. No duplicate improvement or detail composite keys.

From 187,904 polygons, five invalid, 13,039 repeated property-ID rows, 854 geographic ID disagreements and 128,688 absent situs ZIPs. Counts overlap. Require both GIS ID pairs to agree internally and with unique roll keys. Require A single-family class in both roll fields and GIS, positive improvements, GIS living area, exactly one residential improvement and matching valued main area and build year. Require two identical five-digit situs fields and strict spatial checks. The full retained set carries GIS property year **2027**. The class and year corroboration cannot turn this into a common-vintage snapshot. Hold both this and the earlier 2025 trial.

## Spatial support

* Lubbock has 13 affected ZCTAs and no released grid cells in them. The release has 252 distinct ZCTA and 1 km cell combinations with parcel points. Supplementing them would add 134 for 386 total. Wholesale replacement would drop 35. The release has 42 rows with repeated coordinates but distinct PINs. Keep identity in the comparison.
* [Cameron](cameron_cells.csv) covers only 782 of 1,081 paired grid cells in 17 areas, leaving 229 inside the county and 70 outside unmatched. Ten areas have enough pairs to conceal lower cell density. Preserve all 299 unmatched cells. This compares the full recheck with published grid support, independent of earlier private trial counts.
* Keep Census housing at 127,566 paired of 132,209 units in Lubbock and 150,518 of 154,905 in Cameron.

## Routing validation

The [Lubbock mapped controls](lubbock_ways.json) are 11,923 **previously released** building points. PIN, position, ZIP, road gap, destination and paired metrics reproduce within published rounding. They test the alternative centroid representation, not the unrepresented lots themselves. Two building pairs would lose both routes at the centroid. On the 11,921 common pairs, mean absolute disagreement is 10.87 s and 48.84 m for either endpoint. In [Cameron](cameron_ways.json) 1,154 of 1,156 matched lots paired at both positions. Mean differences were 1.56 s and 10.83 m. Neither cohort had destination differences. All comparisons share the same road graph.

With one building withheld per block and other lots for local estimates, [213 Lubbock blocks](lubbock_withheld.json) had sufficient support and separation. Eligible and accredited MAEs coincided at 31.57 s Census, 31.68 geographic, 22.36 medoid and 16.30 same-lot. Corresponding distances were 0.104, 0.122, 0.112 and 0.042 miles. [35 Cameron blocks](cameron_withheld.json) gave 22.83, 19.03, 17.34 and 2.80 s. Never transfer same-lot performance to unknown homes.

**Review experiment.** Give additional priority only when two nonincident alternative searches agree on a changed destination pair within the lot extent threshold. Retain failure and destination locks, the original review budget and all primary assignments. In [Lubbock tracts](lubbock_consensus.json) outside pass 1, 682 reviews catch 267 of 276 minute discrepancies versus 261 for the old warning and 34 by road gap. This ties passes 13 and 15. Across all Lubbock controls, pass 13 caught 306 of 315 versus 305 for the new ranking. [Cameron](cameron_consensus.json) catches two of two with five reviews in the tract screen. Neither county can validate improved destination recall. In earlier Tarrant development sets the rule lost six and two minute detections versus pass 15, with no additional destination detections ([original](control_consensus.json), [additional](alpha_consensus.json)). Reject the priority change.


## Housing estimates on withheld records

**Hypothesis.** In pass 15, the aligned method sometimes fell back to an isolated Census route in Worth. Test whether using the prior joint estimator for those blocks reduces error. Keep whole modeled pairs with the two Census destinations. Prefer pairs whose accredited minus eligible increments are within 30 seconds and 300 m of the Census increments. If none qualify, use the joint medoid among destination matches. With no destination match, retain Census. Training uses passes 8–9 and calibration 10–11. The loss below averages absolute time error in seconds plus absolute distance error in meters divided by 15 across endpoints, then weights blocks equally. It is a comparison score, not driving time.

[Control replays](controls.json) matched 23,237 records and [missing-block replays](misses.json) matched 5,734 within rounding. Preserve all 1,637 unpaired blocks covering 8,135 units. [Ben Hill](benhill.json) had no usable training origins for the paired evaluation. Leave its 6,524 controls (6,492 paired) out of the model and interval comparison. No imputation.

| Test and reference type | Blocks | Controls | Census | Geographic | Learned | Time | Joint | Aligned | New |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [GA and IL assessor controls](rescue19.json) | 58 | 559 | 39.74 | 35.55 | 36.31 | 34.60 | 34.48 | 34.94 | 34.48 |
| [Lubbock other lots](lubbock/rescue20.json) | 391 | 7,796 | 39.95 | 45.10 | 39.10 | 43.20 | 42.35 | 42.35 | 42.35 |
| [Cameron other lots](cameron/rescue20.json) | 28 | 112 | 36.60 | 33.13 | 35.64 | 35.79 | 36.14 | 36.14 | 36.14 |

Fresh support comprises Cook GA (24 blocks), Hancock IL (30) and Shelby IL (4), spanning 11 tracts and 661 units. The rule changed only two aligned predictions in Cook and tied joint. Its loss difference against Census was −5.26 (95% tract bootstrap −10.36 to −2.38), against geographic −1.07 (−2.03 to +0.67). Equal county loss was 45.56 Census, 36.77 geographic, 37.26 learned and 35.79 joint or new. With unchanged fallback across the 2,469 assessed blocks in those three counties, eligible and accredited time MAEs fell only 0.081 and 0.086 seconds.

On supported blocks, eligible and accredited time MAEs fell from 20.10 and 19.97 s to 16.64 and 16.30 s. Distance MAEs fell from 0.155 and 0.213 miles to 0.142 and 0.194. Signed time biases shifted from −0.39 and +1.44 s to +1.28 and +2.90 s. The fraction within 50 m rose from 29.31% to 91.38%. No wrong destinations for Census or the new rule.

**Exploratory transfer failed.** Hold out distinct lots from the building-based estimates and exclude pass 1 training ways and tracts. In Lubbock across 60 tracts, loss exceeded learned by **3.24** (95% tract bootstrap +0.76 to +5.67). The near-road share rose from 92.58% to 100% against Census, yet time MAE went from 24.07 to 24.59 s and distance MAE from 0.148 to 0.166 miles for either destination. Signed error flipped from +13.90 to −12.76 s. The two endpoints coincide here, so zero destination errors give little evidence for competitive markets. Neither Texas sample changed the aligned decision. Cameron's geographic estimate beat the candidate. Keep the default unchanged.

[Simultaneous intervals](bands.json) must cover time and distance at both endpoints for every paired control in a block. Recalibration on the maximum standardized error gave a widening factor of 1 for the candidate. Pooled coverage was 94.83% at mean full widths of 164 s and 7,247 m, but Shelby reached only 3 of 4 blocks, below the 90% county target. Lubbock reached 92.07% (164 s and 7,225 m) and Cameron 100% (211 s and 9,348 m). The wide intervals and small samples preclude a reliability claim.

## Next work

1. Seek a dated Lubbock appraisal crosswalk and independent situs ZIPs. Verify local class, improvement meaning and reuse. Reconcile the Cameron malformed records and acquire matching GIS and roll years. Preserve existing buildings and grid support. If blocked, check sparse Bell and Galveston against the Texas graph.
2. Test whether disagreement about road approach explains the Lubbock sign reversal. Fix a rule on development data that retains Census when nearby buildings systematically shift both routes in the same direction. Compare against geographic, learned and joint with the same availability and uncertainty gates. For road review, seek tracts with competing destinations before trying a new priority rule.
3. Reserve Screven GA (428, 6,987), Telfair GA (431, 5,424), Douglas IL (444, 6,915) and Edgar IL (445, 6,300) for a fresh test, subject to rechecking inventory and overlap. Do not tune on those counties.

## Private restore and reproducibility

Follow [pass 15](../2026-12-25-pass15/README.md) for the verified archive chain, materialized release, pinned assign binary, work directory and boundaries. Verify HeartAccess-Coverage-2026.12.25-pass16.zip against SHA256 `12243e0c82e0f7fbf44b8ac843ce5fd5341c1bf1139d6dcbef40938240aaa748`. Extract into an empty p16 and run `(cd p16 && sha256sum --quiet -c SHA256SUMS)`. All 150 entries verified, plus 203 input, 185 script and 38 aggregate hashes in the manifest. All 116 tests passed and six scoring outputs matched on rerun.

Reuse the projected tables. Original owner-bearing Cameron archives are excluded. For a source rebuild, verify their sizes and hashes against the private manifest and run ccad16.py with the archive directory and an empty output folder. To reingest city geometry append p16/lub/raw to the lubbock16.py command. Keep all observation files private. Use a new replay directory.

```bash
set -eu
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
R=research/coverage
L=again
D=$L/results
mkdir -p "$D" "$L/p16/lub"
for n in p1 p5 p6 p7 p9 p10 p11 p13 p14 p15; do ln -s ../$n "$L/$n"; done
cp p16/{property,entity,detail,improvement,parcels_public}.parquet p16/source.json "$L/p16/"
cp p16/lub/{city.parquet,source.json} "$L/p16/lub/"
python -m unittest discover -s "$R" -p 'test_*.py'
python "$R/cameron16.py" "$L" w bounds "$D"
python "$R/lubbock16.py" "$L/p16/lub" w bounds "$D"
for mode in build score; do python "$R/reserve16.py" "$L" w bounds "$D" "$mode"; done
for name in cameron lubbock; do
 P="$L/p16"
 if [ "$name" = lubbock ];then P="$L/p16/lub";fi
 python "$R/mapped16.py" "$P" w bounds "$D" "$name"
 python "$R/paired16.py" "$L" w "$D" "$name"
 python "$R/reverse16.py" "$L" w "$D" "$name"
done
python "$R/approaches16.py" "$L" w "$D"
python "$R/consensus16.py" "$L" "$D" cameron lubbock control alpha
python "$R/bands16.py" "$L" w "$D"
python "$R/audit16.py" "$L" w "$D"
diff -qr -x README.md "$D" "$R/2026-12-25-pass16"
```

Sources include the City of Lubbock, Cameron Appraisal District, U.S. Census Bureau, © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) and the pinned study sources.
