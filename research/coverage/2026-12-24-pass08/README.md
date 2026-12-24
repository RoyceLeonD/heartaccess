# December 24, 2026 · Pass 08

**Research only. Keep the published grid, Census defaults and road model unchanged.** Parent 01bf42ab, main 271f3a20, build 78d0ed2a, release 2026.12.23, lookup 4ec576e7a1568e79. No active acquisition. All new observations and intermediate joins are private.

## Where parcel substitution would lose coverage

[State results](cells.json) · [State and ZCTA audit](cells.csv) · [Method](../grid08.py)

Reconstructed all 264,098 released cells across seven states, checked every selected block and cell key, then checked sample and paired counts against the ZIP display tables. Another 48 display rows had zero samples. Compared only areas with paired grid estimates. A cell is a 1 km EPSG 6933 square within a state and ZCTA. Count each once regardless of lots. Use one trial per county, including the stricter Will, DeKalb, Travis and Orleans cohorts. Exclude alternative cohorts on the same lots.

| Trials | Areas | Fewer pairs | Fewer distinct paired cells | Loss hidden by counts | Missing grid cells inside / outside trial counties |
| --- | ---: | ---: | ---: | ---: | ---: |
| San Francisco and Santa Clara | 79 | 3 | 51 | 48 | 416 / 0 |
| Will | 19 | 3 | 19 | 16 | 313 / 25 |
| Macomb | 35 | 7 | 29 | 22 | 550 / 0 |
| Chatham and DeKalb | 32 | 2 | 26 | 24 | 508 / 119 |
| Travis | 44 | 8 | 44 | 36 | 897 / 308 |
| Horry | 16 | 0 | 3 | 3 | 205 / 54 |
| Orleans | 8 | 8 | 8 | 0 | 121 / 0 |
| Total | 233 | 31 | 180 | 149 | 3,010 / 506 |

**86 additional areas** across California, Illinois and Michigan beyond [pass 07](../2026-12-24-pass07/README.md). Broader audit scope explains the change from 63 to 149. Of 8,025 paired grid cells, 4,509 have a trial pair. Trials occupy 1,118 other cells. In 209 areas at least one grid cell would disappear. Of the 2,287 unmatched cells in the 149 hidden losses, 2,144 have a released representative block in a trial county. Shared ZIP boundaries explain only part of the gap. Use the selected block's county, without claiming that the entire square lies in it. These are replacement scenarios. No estimate was displaced.

## Orleans Parish, Louisiana

[Three-layer audit](orleans.json) · [Strict comparison](orleans_strict.csv) · [Sensitivity](orleans_wide.csv)

The release has zero local parcels, 193,840 Census units and 193,203 paired units. No housing gain claimed. Acquired only required municipal fields, excluding owner and mailing data. Checked every page, unique object IDs, advertised totals and inventories before and after. The two ArcGIS layers lack a reliable edit stamp. Stable inventories do not rule out edits in place.

| Municipal source | Rows / pages | Distinct parcel keys | Rows with repeated parcel keys | Invalid geometry |
| --- | ---: | ---: | ---: | ---: |
| [Assessor landbase](https://maps.nola.gov/server/rest/services/Assessor/Landbase_Layers/MapServer/0) | 151,247 / 76 | 151,246 | 2 | 2 |
| [Property viewer](https://gis.nola.gov/arcgis/rest/services/apps/property3/MapServer/15) | 161,891 / 162 | 150,590 | 13,079 | 0 |
| [Monthly join](https://data.nola.gov/d/pzqp-4ri7) | 163,625 / 41 | 150,583 | 16,015 | 1 |

- Monthly timestamp 2026-12-24 11:28:59 UTC. Its exposed schema contains PARID and GEOPIN, without a separate tax bill column despite the description. Property and monthly layers lack matches for 657 and 677 assessor rows. Exclude every repeated key. Require eight-digit GEOPIN matching PARCELID, exact unique nonblank PARID between the latter two and a unique nine-character alphanumeric TAXBILLID on property. A numeric-only trial wrongly excluded letter-bearing IDs. 146,137 rows survive key and geometry checks. Longitudinal stability remains unverified.
- Minimum pairwise intersection over union in EPSG 26915 reached 0.999 for four lots and 0.99 for 303. Zero and two respectively survived the wider location screen. Assessor and monthly geometry nearly coincide. The property layer is offset by median +0.557 m east and −0.587 m north relative to assessor. No manual shift. Further thresholds are exploratory. Require minimum 0.90 and maximum discrete Hausdorff distance 1.5 m, then test minimum 0.95 and at least 2 m clearance from every outline. Neither threshold establishes ground truth.
- All USECD values were null. Require a separately mapped residential OSM way point excluding dormitories, one per parcel by way ID, unique and strictly interior at original and routing precision in all three layers. One additional ambiguous hit removed. Require the union inside the parish and one 2020 ZCTA, and the routed point in a unique positive-housing block with consistent release ZCTA. Five ZIP boundary failures and four zero-housing blocks. ZCTAs are geographic proxies. No reliable situs ZIP. No published Louisiana coordinate collisions.
- Replayed the 92,971 statewide baseline blocks and both destinations twice. The wider trial had 1,943 pairs and one road miss over 14 previously unrepresented parcel ZCTAs. The strict subset had **42 pairs and one miss** in eight of those areas. 41 pairs within 50 m. The 42 pairs occupied only 18 of 139 paired grid cells. Never combine the two trials. Hold both for source dates, terms, postal validation, positional differences and independent residential evidence. A way point does not establish an entrance, dwelling count or occupancy.

## Withheld routing and housing tests

[Control checks](controls.json) · [Initial four counties](point_hall.json) · [Reserved three](point_tazewell.json) · [Missing-block experiment](misses.json)

Used the unchanged release road graph, labels, clinics and block results. Verified checksums and compared full state baselines on each replay. In previously paired blocks screened 465,218 class-based assessor rows, excluded repeated parcel IDs and locations, required strict block and ZIP agreement and separation greater than 63 microdegrees from training and Census points. 365,392 controls remained. Another 15,922 came from genuinely missing blocks. **All 381,314** matched release statuses, road gaps, both destination IDs and paired times, distances and incremental minutes within published rounding. This checks graph reproducibility and origin sensitivity. It cannot measure real-world trips.

Tested whether reducing the influence of clustered mapped points improves the time medoid. Each training way gets weight one over the square root of its block's count in its 100 m equal-area cell. Minimize weighted absolute differences in both times and the extra time, breaking ties by unweighted distance loss then way ID. Keep one observed pair. Preserve the prior complete-routing, size, spread and unanimous-destination gates. Of 23,074 paired blocks, 1,200 eligible, 1,091 with paired references covering 23,762 Census units. 13,241 paired controls and four road misses on support. Equal-weight blocks after averaging within block. Intervals use 5,000 paired tract resamples conditional on the tested geography. County files include near/far strata, signed biases, time, miles, destination and hour-crossing errors, and unchanged Census fallback elsewhere.

| Independent area | Checked blocks | Census | Geographic median point | Time medoid | Cell-weighted |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Hall GA](hall.json) | 24 | 29.73 | 25.79 | 26.68 | 26.60 |
| [Rock Island IL](rock.json) | 15 | 8.87 | 10.81 | 10.84 | 10.41 |
| [Macon IL](macon.json) | 80 | 14.60 | 11.60 | 10.74 | 10.68 |
| [Lafayette LA](lafayette.json) | 36 | 16.80 | 16.20 | 15.60 | 16.02 |
| [Tazewell IL](tazewell.json) | 495 | 11.79 | 10.49 | 9.76 | 9.77 |
| [St. Louis city MO](stlouis.json) | 439 | 11.05 | 12.39 | 12.24 | 12.07 |
| [Bibb GA](bibb.json) | 2 | 11.85 | 35.25 | 18.75 | 18.75 |

Accredited mean absolute error in seconds. Bibb retained only 5,724 unique keys and locations from 58,900 class records. Two tested blocks cannot support a county conclusion. On the last three areas, 936 blocks and 88 tracts, the weighted rule beat geographic selection by 0.563 s (95% interval 0.306 to 0.817 s). Its change versus medoid was −0.070 s (−0.188 to +0.025), versus Census −0.572 s (−1.374 to +0.212). Signed accredited bias shifted from +1.45 to −3.44 s. Eligible / accredited distance MAE 0.088 / 0.088 miles, versus 0.090 / 0.090 for Census. Within 50 m rose from 81.73% to 97.54%, while eligible destination error went from 0.234% to 0.128% and accredited stayed zero. St. Louis worsened. Retain the defaults.

**Availability failed the strict test.** In 1,582 missing blocks with 21,358 units, reusing pass 01 building routes would offer a result in 151 blocks under an any-success rule. Only 140 had separated controls and 16 had mixed success. Requiring at least three points and complete routes left 59 blocks with six mixed. The full strict gate left 29 blocks with 310 units, including one Lafayette block where three of nine controls had no road. Do not convert the other six successes into a block-wide drive. No availability changes.

## Uncertainty regression

[Development check](range_hall.json) · [Fresh confirmation](range_tazewell.json) · [Tract split](local.json)

Hypothesis: mapped spatial coverage, proximity to roads, route spread and tract support can narrow simultaneous 90% time intervals without sacrificing coverage. Fit fixed 90th quantile trees on the seven pass 06 counties (17,834 blocks) and calibrate a pooled margin multiplier on the five pass 07 counties (3,993). Compare against counts alone, the original California margins, density strata, the gap and spread rule, and a range about Census. All-reference success requires both times for every paired control inside the block envelopes. Also select one reference by stable hash before inspecting status. Reference scarcity only enters diagnostics. Matched coverage widths use evaluation labels retrospectively and cannot be deployed.

- First four areas, 363 blocks. Spatial coverage 84.02% versus 79.34% density. At matched coverage mean width was 155.8 versus 186.8 s. Even the improved rate missed 90%. Hall reached only 72.12%. Tracts below half a paired reference per unit on assessed support had 90.32% coverage versus 82.72% elsewhere. Reference scarcity alone did not explain the failures.
- Reserved areas, 1,749 blocks. **84.62% versus 90.68% density, −6.06 percentage points (95% interval −7.98 to −4.28)**. Width fell from 86.68 to 65.17 s. At matched coverage the original unit bands were narrower than spatial, 77.19 versus 79.44 s. St. Louis reached only 79.52% while Tazewell reached 92.76%. With one reference per block spatial still lost 2.17 points versus density.
- Following initial undercoverage, tested local recalibration on a fixed disjoint tract split with at least 40 blocks and five tracts per side. Bibb abstained. On the same 657 held-out blocks across 46 tracts, spatial rose from 83.71% to 89.50% (+5.78 points, interval +2.61 to +10.10), at a width cost from 67.00 to 79.90 s. St. Louis remained at 86.92%. Local unit bands achieved 89.04% at 70.86 s. Single-reference spatial hit 90.26%. No general advantage established.

## Next work

1. Keep the [earlier holds](../2026-12-24-pass07/README.md). Test separate grid and parcel displays with a shared-cell audit. Require no displacement of paired grid support. Prioritize Travis and the California trials. For Orleans seek dated assessor land use and situs data and determine the documented datum transformations before changing any threshold.
2. [San Diego](https://geo.sandag.org/portal/home/item.html?id=032a5dcf654c4ccbb18711ad8a0ee754) has 1,228,505 Census units and 85,435 released building-based records from source 807, 85,433 distinct parcel IDs. [Layer metadata](https://geo.sandag.org/server/rest/services/Hosted/Parcels/FeatureServer/0) dated December 1 includes APN, parcelid, use, improvements, living area, units and situs ZIP. Stacked condo, mobile and possessory interests require explicit overlap handling. Metadata only. Review the attached use, indemnity and scale terms before acquisition. [Riverside](https://www.arcgis.com/home/item.html?id=778c8b6ffa4f41fba2e714a132aa3751) has 848,549 units and one record. County assessor layer and count queries returned 403. Avoid the prior partial western layer.
3. [Hidalgo TX](https://geographic.texas.gov/stratmap/land-parcels) has 294,902 units. Both 2025 and 2026 county archive links returned 403 despite public catalog entries. Seek a verified county appraisal district bulk roll. [Kent MI](https://gis.kentcountymi.gov/public/publicviewerjs/) still lacks a verified full export here. [Washtenaw lead](https://www.arcgis.com/home/item.html?id=ffea76dce16e4615b264db01ed3288ec) advertised only 11,569 features without countywide confirmation. No credit.
4. Reserve Jefferson MO (29099, source 90), Marquette MI (26103, 481) and Eaton MI (26045, 515) after confirming no prior control overlap. Test a predeclared minimum unit-band margin in poorly mapped tracts and a separate guard against systematic underestimation in urban areas. Retain one-reference, whole-block and local tract tests. Compare with the unchanged time medoid and unit bands. Investigate the Lafayette mixed block using road-component evidence. Do not relax reachability.

## Private restore and replay

HeartAccess-Coverage-2026.12.24-pass08.zip SHA-256
`d70d7f150cae13465d25dca79b43d7245348add570d7fea573dca3217de79dc4`.

Verified all 3,601 entries in passes 01–07 and all 370 here. Restore separately to p1 through p8. Run sha256sum -c SHA256SUMS within each and verify manifest input and code hashes. Follow [pass 07 setup](../2026-12-24-pass07/README.md) with all six verified research volumes and ACHA Expansion, Analysis, Census Housing and Routes 1–3. Restore all parcels, all access/grid and access/parcels for IL, GA, MO and LA under build/research/2026.12.23. Use pinned bounds including zcta.zip, compiled assign and the private manifest environment including scikit-learn 1.8.0. These commands assume fresh staging. Live queries belong in a separate version using intake08.py NAME ROOT for assess and prop and monthly08.py ROOT for monthly. Never resume across changed source revisions.

```bash
set -eu
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
R=research/coverage
D=repeat/out
mkdir -p "$D"
mkdir repeat/p8
for p in p1 p2 p3 p4 p5 p6 p7; do ln -s ../$p repeat/$p; done
cp -r p8/{assess,prop,monthly} repeat/p8/
python3 -m unittest discover -s "$R" -p 'test_*.py'
python3 "$R/boundaries.py" --cache bounds GA IL LA MO MI TX CA SC AZ PA
python3 "$R/orleans08.py" repeat/p8 w bounds "$D"
python3 "$R/holdout08.py" repeat/p8 w bounds p1/cache "$D"
python3 "$R/grid08.py" repeat w "$D"
python3 "$R/misses08.py" repeat/p8 w bounds p1/cache "$D"
for names in "hall rock macon lafayette" "tazewell stlouis bibb"; do
  python3 "$R/model08.py" repeat/p8 w "$D" $names
  python3 "$R/range08.py" repeat w "$D" $names
done
python3 "$R/recalibrate08.py" repeat/p8 "$D" tazewell stlouis bibb
for f in "$D"/*; do cmp "$f" "$R/2026-12-24-pass08/$(basename "$f")"; done
```

62 tests passed. Independent fresh staging reproduced all 19 aggregate files and 64 private outputs byte for byte. Sources include © OpenStreetMap contributors, U.S. Census Bureau, City of New Orleans, and the cited assessor and release sources.
