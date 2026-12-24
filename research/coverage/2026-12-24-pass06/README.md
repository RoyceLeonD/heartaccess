# December 24, 2026 · Pass 06

Research only. No active acquisition. Parent 945bbc67, main 271f3a20, pinned release 2026.12.23 from 78d0ed2a, lookup 4ec576e7a1568e79. All changes are private trial observations or public research methods and aggregates. Preserve the published parcel set, Census estimates, grid and routing defaults.

## Horry County SC

[Lot, roll and address audit](horry.json) · [Key reconciliation](horry_join.json) · [County footprint test](foot.json) · [Independent replay](foot_replay.json) · [Grid comparison](foot_grid.csv)

**59,114 experimental pairs across 16 ZCTAs without published parcel observations.** The release has zero Horry parcels and 203,702 Census housing units, 185,245 paired. The county trial supplies 59,171 distinct lot origins in 4,144 blocks, including 53 with no road in 300 m and four without a path. Median and 95th-percentile matched gaps are 26 and 50 m. No added housing units, grid cells or published drives.

**Vintage hold.** Of 84,576 key and class candidates, 60,050 survived the structural screen. Boundary and ZIP checks excluded another 879. Effective dates are absent for 51,137 retained records. The remaining values span July 1927 through December 17, 2026. The footprint SOURCE field includes 40,034 retained records with values before 2010. Treat this as an age warning. No evidence establishes that all structures still exist.

The county screen yields 38,987 more pairs than the OSM screen. Both screens selected 13,576 of the same lots, three in different blocks and one paired only in OSM. For the 13,575 paired in both, neither destination changed. The 95th-percentile absolute difference was one second and four meters for both drives. No grid exceeds the county trial's paired count. Among 15 ZCTAs with at least 30 observations on both sides, median absolute difference in median accredited time was 0.89 min. In 29526 the county trial was 4.47 min lower. Preserve the grid separately because lot selection and coverage differ.

[Horry County GIS](https://www.horrycountysc.gov/parcelapp/rest/services/HorryCountyGIS/MapServer) supplied 303,004 lots (40), 303,003 parcel records (24), 245,083 address records (42) and 417,124 footprints (27). Matched exact object ID inventories before and after retrieval, every page and all advertised totals. No service revision observed. Matching IDs cannot detect an edit in place. [County terms](https://www.horrycountysc.gov/terms/) did not establish an explicit grant for this reuse. Quarantine pending terms and vintage confirmation.

- Raw (PIN, TMS, parcel type) multisets differ by two lot rows and one roll row in the opposite direction. Only exact matches on both unique keys and type qualify. Reject malformed PINs including fractional values, repeated keys, missing or repeated GlobalIDs, invalid shapes and inconclusive postal matches. Require 11-digit PIN, 10-digit TMS, positive improvement and one unambiguous ZIP across all address rows for that key pair. 114,024 lots pass those initial screens. Object IDs are inventory keys only. Cross-date identity remains unverified.
- County trial requires roll code 101, historically single family per [Lincoln Institute, vol. 2](https://www.lincolninst.edu/app/uploads/legacy-files/pubfiles/deep_dive_on_scs_property_tax_system-volume_2_1.pdf#page=53). Current residential evidence comes from the county footprint domain (1800 and RuleID 5). Reject unknown source years, conflicting principal structures, shared or crossing footprints and centroids outside the footprint at full or routing precision. Require whole lot inside county and ZCTA, unique positive-housing block at the point and agreement with both release ZCTA and source ZIP. ZCTAs are geographic approximations. A building centroid is a modeled access point with no driveway or occupancy assertion.
- [Separate OSM screen](horry_replay.json) used an explicitly residential mapped way point with positive improvement. 20,128 lots gave 20,127 paired drives and one road miss. [Five grids](horry_grid.csv) have 442 accredited routes versus 173 trial pairs. Do not stack those observations with the county trial. The mixed land-use codes in this broader screen motivated independent county evidence.

## Other parcel decisions

**[El Paso TX](ep.json) stays quarantined.** 317,894 Census units including 309,333 paired. [Vendor-hosted dataset](https://www.arcgis.com/home/item.html?id=47bef768aea0456a9a67d449b0a72b97) revised December 24 UTC. Affiliation and reuse unconfirmed. Verified 402,126 rows across 202 pages including both ID ranges. Every row identifies 2027. Rejected 2,318 repeated or bad keys, required numeric/text agreement, 15-character secondary key, improvement, interior residential way and matching situs ZIP. [Diagnostic replay](ep_replay.json) found 2,785 pairs and one road miss, zero eligible for promotion. [Ten grid losses](ep_grid.csv). Genesee MI stopped at metadata due to transfer restrictions. The Hidalgo lead covers Pharr only.

**[Travis](travis.json) and [DeKalb](dk_native.json) replace pass 05 trial subsets.** Exact alternate attribute inventories were unchanged. Require valid matching polygons, a unique interior hit and projected intersection over union of at least 0.999. Travis verified all 389,622 comparison objects, with 14 invalid shapes. [48,523 retained](travis_replay.json) including 48,487 pairs (−125), 28 road misses and eight path failures. Keep [eight denser grids](travis_grid.csv).

[DeKalb's WGS84 exports](dk.json) passed zero of 17,624. An [every-twelfth-page check](offset.json) localized a median 0.812 m offset to the older layer's export. Native-frame median overlap rose from 0.938843 to 0.999988, with 1,457 of 1,484 passing. Retrieved all 246,602 and 245,755 features in the respective native frames, checked both object and parcel IDs and compared in EPSG 2240. No empirical shift applied. 17,248 passed overlap, 17,545 had unambiguous interior matches, and the intersection plus whole-union boundary, block and ZCTA checks [retained 17,138](dk_replay.json) including 17,121 pairs (−484) and 17 path failures. Keep [30039 and 30079](dk_native_grid.csv). The two counties together now have **65,608 trial pairs, down 609**, still 63 previously unrepresented ZCTAs. Apply the [prior terms, vintage and screening limits](../2026-12-24-pass05/README.md). Overlap is a consistency test, with no survey accuracy claim.

## Independent routing checks

**[Replayed 1,346,275 assessor locations](controls.json)**. All matched the release on both destination IDs, statuses and gaps. Time, extra time and paired mileage matched to publication precision (0.00501 minute or mile tolerance). The exact state block replays covered SC 106,455, GA 166,964, TX 454,927, PA 278,324, IL 284,532 and AZ 109,490. No connector added and no missing route filled.

Use class-based assessor sources 58, 129, 8, 125, 39, 808 and 127 respectively in the table below. Restrict to Census-paired blocks and exclude prior pass 01 blocks and ways. Require unique keys and coordinates, unique interior block, consistent ZCTA, separation over 63 microdegrees from every training point and the block's own Census location. Same graph, different locations. These are modeled spatial errors, with possible shared parcel or mapping bias. No validation against observed driving, unpaired housing blocks or occupancy. Failures are counted and excluded from paired losses. Average within blocks, then equally across blocks. Intervals use 5,000 paired tract bootstrap draws and do not adjust for multiple comparisons.

### Point hypothesis

Giving total absolute distance deviation a small weight alongside time could improve route selection versus the previous time medoid with distance as tiebreaker. Minimize 100 times summed absolute deviations in eligible, accredited and extra seconds plus the two summed distance deviations in meters. Choose one training point for both drives. Use fully paired groups with at least three points, half to all of the unit count, unanimous destination pairs and spreads at most five minutes and three miles. Abstain elsewhere and keep Census. Geography selects the mapped point nearest the coordinate median. Central, distance tie and medoid are prior experiments.

| County | Checked / eligible blocks | Census | Geography | Central | Distance tie | Medoid | Joint |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [DuPage IL](dupage.json) | 2,960 / 3,079 | 11.446 | 11.440 | 10.539 | 10.536 | 10.423 | 10.439 |
| [Chester PA](chester.json) | 205 / 213 | 14.387 | 13.385 | 12.229 | 12.265 | 12.306 | 12.298 |
| [Pima AZ](pima.json) | 5,295 / 6,254 | 14.329 | 13.732 | 12.093 | 12.085 | 12.040 | 12.053 |
| [Berks PA](berks.json) | 257 / 280 | 15.602 | 12.951 | 12.493 | 12.474 | 12.489 | 12.475 |
| [Cobb GA](cobb.json) | 1,292 / 1,395 | 17.000 | 15.732 | 13.640 | 13.633 | 13.633 | 13.642 |
| [Bexar TX](bexar.json) | 1,228 / 1,673 | 13.776 | 13.696 | 12.230 | 12.167 | 12.170 | 12.169 |
| [Butler PA](butler.json) | 126 / 133 | 23.790 | 16.955 | 15.047 | 15.160 | 15.161 | 15.202 |

Accredited mean absolute error in seconds. **Reject replacement.** Joint improved over Census and geography but lost to the best prior point method in every county. Against central it gained 0.101 s in DuPage and lost 0.070 s in Chester (95% interval +0.023 to +0.114). In Berks the error fell from 29.73 to 18.42 s for 69 blocks over 50 m from a road, yet across 8,035 blocks including fallback it fell only from 18.28 to 18.18 s. Signed accredited bias in Berks was −2.71 s. In DuPage 64 tracts worsened vs Census and 137 improved. Linked reports give paired time and mileage, signed bias, extra time, threshold flips, both destination mismatches, 50 m matching, gap errors and availability. No expansion of housing coverage.

### Simultaneous time ranges

[Transfer experiment](transfer.json) targets both drives for every paired control within 90% of blocks. Use fully paired training groups of three or more, including destination disagreement. Calibrate the maximum residual beyond observed time ranges in San Bernardino and Alameda separately. Take the larger 90% order statistic (ceil of 0.90 × (n + 1)), rounded outward. The comparator uses a radius around unchanged Census times. Prior is pass 05's under 50, 50–199 and 200+ unit bands. Split each by whether mapped ways reach half of units, reverting to prior below 40 blocks in either calibration county. The one-control sensitivity uses the lowest SHA256 rank per block before filtering failures and recalibrates separately.

| County | Blocks | Census % | Prior % | Split % | Split 50–199 % | One control % | Prior → split width, seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DuPage | 4,870 | 94.83 | 91.68 | 93.39 | 91.57 | 89.98 | 89.06 → 87.65 |
| Chester | 469 | 75.48 | 70.15 | 74.84 | 60.00 | 76.97 | 106.61 → 114.27 |
| Pima | 7,704 | 89.27 | 98.05 | 96.66 | 93.09 | 95.55 | 109.09 → 89.41 |
| Berks | 449 | 78.40 | 77.95 | 77.06 | 59.62 | 78.62 | 91.26 → 91.41 |
| Cobb | 1,931 | 85.29 | 95.44 | 94.92 | 89.04 | 96.48 | 132.33 → 110.56 |
| Bexar | 2,142 | 92.86 | 94.21 | 95.80 | 89.98 | 94.06 | 127.96 → 117.68 |
| Butler | 269 | 64.31 | 77.32 | 75.46 | 55.56 | 84.01 | 118.93 → 117.72 |

1. **Bexar improved by 1.59 points** (95% interval +0.56 to +2.69) and mean width fell 10.28 s (6.22–13.83 narrower). Retrospective rescaling to approximately 90% gives 100.49 → 87.80 s. In Pima that comparison reverses the apparent width gain, 63.91 → 65.72 s. This diagnostic uses test outcomes, so cannot supply predictive margins. Chester also breaks the previously perfect destination-set result. Six discordant blocks have a 3.33% block-averaged reference miss rate vs 29.26% for Census. Keep abstention.
2. After Chester undercoverage, [local scaling](local.json) used disjoint tracts selected by a fixed hash, calibrating a multiplicative correction on roughly half. In Berks, 237 calibration blocks and 212 test blocks across 31 test tracts gave 75.47 → 87.74% (+12.26 points, interval +7.95 to +17.35), width 92.94 → 131.76 s. Only 64% of 25 midsize blocks were covered. The single-reference target reached 90.57% overall but 76% in that band.
3. [Fresh test of land area](area.json) reserved Butler, Cobb and Bexar. Scale prior margins by the fourth root of block land per unit relative to 1,000 m², bounded to 0.5–3, calibrating normalized residuals in California. Butler reached only 79.18% with width 135.48 s. Cobb achieved 95.75% but cost 21.65 s in width over the split. Bexar lost 2.75 points vs split for 1.62 s narrower intervals. Reject this change. Neither single sampling nor area scaling resolves geographic undercoverage.

## Next work

1. Verify the current Horry assessor definitions and dating of lot, footprint, address and improvement layers. Repeat on a separate dated inventory to test PIN and TMS continuity. Keep terms unresolved and all observations private. Obtain a county-confirmed, snapshot-compatible El Paso roll before revisiting it. Check the remaining high-unit counties with pinned roads, including Riverside if both complements become available.
2. Keep the denser grids and all prior holds. Do not combine pass 05 and pass 06 subsets. Preserve the Will and Santa Clara restrictions from [pass 05](../2026-12-24-pass05/README.md). Test boundary persistence for the alternate Travis polygons, extending the whole-union check used in DeKalb.
3. Reserve Williamson TX (source 160) and McHenry IL (61) before inspecting their errors. Compare unit bands and the density split with a margin conditioned on road gap and training spread. Because Pennsylvania remained undercovered, hold out entire counties and also report tract-disjoint local recalibration separately. Retain the one-control sensitivity, destination abstentions and comparisons at matched coverage. Avoid any changes to Census or road access without independent validation.

## Restore and replay privately

HeartAccess-Coverage-2026.12.24-pass06.zip SHA-256
`23b1f9708f520ce64a8349eb9a0cac61302b7f4099d31a0c111a53c172766c1a`.
Verified 1,824 parent entries in passes 01–05 and 1,500 entries in this incremental archive. Restore separate p1 through p6 roots and run sha256sum -c SHA256SUMS inside each. Verify the six ACHA and six HeartAccess-Research volumes using the private manifest and release hashes. Follow [pass 05](../2026-12-24-pass05/README.md) for w, released shards, ZCTA boundaries and assign. Restore all parcel shards and access/parcels for AZ, IL, PA, GA and TX under build/research/2026.12.23. Keep the pinned release files at repository paths. The private manifest records dependency versions and input, code and aggregate hashes.

For a quick model replay use private copies of the seven county JSON, train and controls files and run transfer06, local06, point06 and area06. For full replay use fresh staging paths. All commands below consume the checkpoint offline once boundaries are available. Never refresh an existing checkpoint. The acquisition commands intake06.py NAME ROOT and native06.py p5 ROOT NAME require separate empty staging and live inventories. An inventory change requires a new version.

```sh
set -eu
R=research/coverage
D=build/pass06
mkdir -p "$D" build/bin
mkdir replay06
cp -r p6/{leads,travis,dk,native,ep,horry,roll,zip,foot} replay06/
python3 -m unittest discover -s "$R" -p 'test_*.py'
python3 "$R/boundaries.py" --cache bounds AZ CA GA IL PA SC TX
g++ -std=c++17 -O3 -fopenmp services/routing/assign.cpp -o build/bin/assign
for n in ep horry; do python3 "$R/county06.py" replay06 w bounds "$D" "$n"; done
python3 "$R/audit06.py" replay06 "$D"
python3 "$R/foot06.py" replay06 w bounds "$D"
for n in dk travis; do python3 "$R/persistence06.py" p5 replay06 w "$D" "$n"; done
python3 "$R/offset06.py" p5 replay06 "$D"
python3 "$R/recheck06.py" p5 replay06 w bounds "$D"
for n in ep horry foot travis dk; do python3 "$R/replay06.py" replay06 w "$D" "$D" "$n"; done
for n in dupage chester pima berks cobb bexar butler; do python3 "$R/holdout06.py" replay06 w bounds p1/cache "$n"; done
python3 "$R/controls06.py" replay06 w "$D"
python3 "$R/transfer06.py" p5 replay06 w "$D"
python3 "$R/local06.py" replay06 "$D"
python3 "$R/point06.py" replay06 w "$D"
python3 "$R/area06.py" p5 replay06 w bounds "$D"
for f in "$D"/*; do cmp "$f" "$R/2026-12-24-pass06/$(basename "$f")"; done
```

44 tests passed. Two scoring runs reproduced ten model reports and 27 private result shards byte for byte. Retain non-paired statuses. No direct observations of occupancy, driveways or travel behavior.

Data © OpenStreetMap contributors, U.S. Census Bureau, Horry County GIS, City of Austin, Travis County, Travis Central Appraisal District, DeKalb County GIS and the assessor sources in the study registry.
