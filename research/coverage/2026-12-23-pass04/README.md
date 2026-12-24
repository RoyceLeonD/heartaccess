# December 23, 2026 · Pass 04

Research only. Acquisition finished. Parent d47acaea, main 271f3a20, release 2026.12.23, lookup 4ec576e7a1568e79. The published atlas, housing estimator, road graph and grid are unchanged. Compare each trial separately against the release. A new ZCTA means zero published parcel records nationwide for that Census area. A ZCTA approximates a ZIP and says nothing about delivery addresses.

## Coverage

| County | Released parcels | Census units with both routes / total | Trial lots | Both routes | Beyond 300 m | No path | Trial ZCTAs / new |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Santa Clara, CA](scc.json) | 11 | 679,692 / 688,035 | 106,224 | 104,950 | 1,216 | 58 | 59 / 54 |
| [Will, IL](will.json), quarantined | 0 | 245,455 / 250,678 | 72,040 | 71,813 | 149 | 78 | 39 / 19 |

The observations represent parcel polygons containing mapped residential building points. They favor mapped single-family housing. No occupancy, number of homes or individual trip is inferred. Require a qualifying OpenStreetMap way other than a dormitory, unique intersection at routing precision, strict containment at both precisions and a valid positive-area polygon. Choose the lowest eligible way ID per parcel. Reject repeated keys, ambiguous hits, coordinate collisions and published coordinate overlaps in the state. No Santa Clara match on county parcel ID or published point in the lot. These checks cannot exclude every shifted or re-keyed duplicate.

Require whole-lot containment in the county and a single ZCTA, plus a unique point inside a positive-housing Census block in the county with the released ZCTA. Exclusion counts overlap. Original assign reproduced **377,384 California and 284,532 Illinois** Census rows including failures, destinations, gaps, times and distances. The same pinned graphs routed both clinic sets. Median / p95 matched road gaps were 24 / 37 m and 26 / 36 m respectively.

### Santa Clara

The [county public layer](https://www.arcgis.com/home/item.html?id=beb8b2e587d1450792e66cf07d831616) describes weekly updates, references April 2026 in its layer text and reports a Dec 18 revision. Its terms specify no use constraints and informational use without warranty. Only object ID, APN, dashed APN, year built and geometry were requested.

An unrestricted ID query silently stopped at 400,000. Two ID ranges recovered **505,060** distinct IDs. Verified identical revision, counts and sorted IDs before and after 253 complete pages. Excluded 58 invalid geometries, 8,427 invalid or absent APNs and 30,256 missing or implausible building years. Valid eight-digit nonzero APNs agreed with dashed forms. No duplicated non-null APN. Use county plus APN and retain the revision. Longitudinal stability is untested.

**Keep the [grid](grid.csv) available in all 54 new areas.** They have 104,838 paired trial lots. In 94305 and 95046 replacing the grid would reduce 11 and 31 paired cells to 10 and 17 paired lots. 95113 has only nine pairs. Among nine areas with at least 30 pairs on each side the median absolute difference between accredited medians was 1.12 minutes, maximum 3.27. Distinct sampling and weighting prevent interpreting this as accuracy. Parcel medians suppressed below five.

[Road audit](gaps.json) independently scanned the pinned segment shapes. All 1,050 sampled successful matches reproduced the rounded gap. No failed point had an indexed segment within 300 m. For 528 of 1,216 missed parcels and 56 of 282 missed block points a nearby segment existed outside the index. The graph excludes small components under 200 nodes. The 282 blocks represent 6,842 housing units. ZCTAs 95138 and 95135 account for 1,055 parcel misses. Gap histogram edges in meters are 0, 300, 400, 600, 1,000 and 2,000 with a final overflow bin. A 2,000.01 sentinel means no match within the search radius. No path or road access inferred.

### Will County

Contains information licensed under the Open Geo-Spatial Data License – Will County. [County GIS](https://willcounty.gov/County-Offices/Administration/GIS-Division/Data/Vector) · [Download including license](https://webapp.willcountyillinois.com/WebsiteDataStore/WillCounty_Tax_Map_Parcels_LY.zip) · [Older service](https://gis.willcountyillinois.com/hosting/rest/services/Hosted/Map/FeatureServer/5). Attribution required. Personal information excluded. Retain just PIN, GlobalID, subtype and geometry from the November archive.

The November 20 file passed CRC, DBF, shape-index and decoded count checks. All 284,164 GlobalIDs unique, 12 repeated PIN rows excluded, 30 bad geometries. Restrict to subtype zero with independent building evidence. The February 5 named layer, edited in October, independently returned 282,294 IDs and rows across 142 pages, rechecked before and after. It is a different vintage. The archive has no independent same-date advertised count.

**Do not join by GlobalID.** [Cross-vintage audit](will_keys.json) found zero shared GlobalIDs. Of 281,882 shared PINs, 281,810 were unique in both with the same subtype. This confirms repeat PIN and subtype for 72,034 trial lots, 71,807 paired. Exclude six unmatched pairs and quarantine the rest until geometry and vintage checks. [Full diagnostic](will_grid.csv) and [repeat PIN subset](will_repeat_grid.csv) both show losses in 60407, 60408 and 60484. Preserve 47 paired grid cells against 24 paired lots.

### Allegheny County, PA

[Audit](pa_audit.json) of [assessments](https://data.wprdc.org/dataset/property-assessments) and [boundaries](https://data.wprdc.org/dataset/allegheny-county-parcel-boundaries1) corroborated the prior trial. Every one of 584,996 roll keys and all five normalized screening fields agreed between API and bulk. The December GeoJSON and shapefile share all 587,066 GlobalIDs. Eight PIN formatting differences disappeared after normalization. All valid geometries agreed at 0.00001 survey foot tolerance in EPSG 2272. All 20 geometry differences were among the 63 invalid in either source. All 401,232 prior trial keys passed both comparisons. None of the 125 published points intersected a trial lot or lay within 25 m of a trial origin. Keep quarantined pending the catalog hash mismatch, embedded count of 577,204, unresolved joins and terms. No new PA routes counted.

## Los Angeles County holdout

**Hypothesis** — breaking equal time scores by paired distance should reduce mileage error without increasing destination errors or materially changing time. The separate boundary experiment asks whether 90% agreement on the joint destination can safely replace unanimity. No tuning on Los Angeles. Exclude pass 01 records. Reserve a new county for the next test.

[Results and uncertainty](la.json) compare unchanged Census, nearest building to the geographic coordinate median, the previous central time rule and its distance tie-break. All alternatives retain both routes from a single point. Of 71,484 baseline paired blocks, 67,527 contained training points and 17,075 met strict eligibility. Require all training routes paired, at least three ways, count between half and all housing units, ranges at most 300 seconds and three miles, and unanimous destinations. No availability gain claimed.

Independent source 14 assessor class records provide modeled references on the same graph. From 2,174,046 records exclude duplicate keys or locations, require unique interior block and ZCTA agreement and separation over 63 microdegrees from training points and own Census origin. Nearby points can still represent the same property. Keep failures in denominators. These are proxy errors, with no observed trip or occupancy labels. Average within blocks then equally across blocks. Intervals use 5,000 paired tract bootstrap draws, conditional on selected geography.

| Strict common support | Eligible MAE s / mi | Accredited MAE s / mi | Signed accredited bias s | Within 50 m | Wrong eligible / accredited % |
| --- | ---: | ---: | ---: | ---: | ---: |
| Census | 11.009 / .0961 | 11.048 / .0997 | +3.395 | 85.79% | .0291 / .0183 |
| Geographic | 10.427 / .0919 | 10.473 / .0948 | +3.124 | 95.22% | .0084 / .0093 |
| Central | 9.126 / .0910 | 9.189 / .0938 | +.020 | 97.24% | .0084 / .0093 |
| Distance tie | 9.126 / .0879 | 9.190 / .0905 | +.053 | 97.23% | .0084 / .0093 |

- 14,468 blocks with 141,303 paired controls and 98 failed controls in the selected cohort. Accredited MAE fell by 1.858 s vs Census (95% interval 1.726–1.998) and 1.283 s vs geographic (1.202–1.368). Across 2,030 tracts, 1,582 improved and 409 worsened vs Census. [Tract means](tracts.csv) omit groups under five blocks.
- The tie-break changed 4,972 choices vs central. Eligible and accredited mileage MAEs fell by .00316 and .00329 miles respectively. The accredited improvement interval was .00248–.00409 miles. **No time advantage** at +.0011 s (−.0095 to +.0114). Destination errors were unchanged. Mean road-gap error rose from 9.17 to 9.39 m. Keep central for time and the tie-break as a mileage experiment.
- [Including abstentions](fallback.json), leave Census unchanged elsewhere. Among all 580,962 controls, 577,862 paired, 2,385 beyond cutoff and 715 without path. On 59,008 testable blocks, accredited MAE was 11.522 s Census, 11.381 geographic, 11.067 central and 11.067 distance tie. The tie-break gained only .455 s vs Census (.420–.493). It selected just 275 of 2,241 blocks with at least 200 units. Their remaining bias was +6.05 s. Hour crossings disagreed slightly more often overall (.0812% to .0817%).
- **Reject the 90% relaxation.** Of 245 discordant blocks covering 19,236 units, 33 qualify and only 30 have paired references. On 629 controls the joint vote lowered accredited MAE to 12.86 s from 20.84 Census and 14.17 geographic. It still missed 11.37% of eligible destinations and 3.55% of accredited destinations, equaling geographic. Central abstains on these blocks. Preserve unanimity.

## Next work

1. Compare Will's older geometries by unique PIN and subtype in a common CRS. Measure lot splits, shifts and point containment before any consolidation. Recheck the Santa Clara APNs on a separate revision. Inspect component connectivity and access restrictions around 95138 and 95135 before any snap changes. Preserve all five denser grids.
2. Prioritize Riverside or Travis from the [sparse queue](../2026-12-23-pass03/sparse.csv). The Texas state catalog lists 254 parcel resources, but the attempted bulk download returned 403. Seek direct appraisal district extracts. Horry's parcel layer alone lacked dwelling evidence. Continue earlier quarantines.
3. Reserve a fresh county with independent assessor points, many large blocks and multiple clinic destinations. Test reporting the range of paired times and alternative destinations in discordant blocks while retaining Census as the point estimate. Check interval coverage and width by tract and unit band. Keep central and geographic comparators. Do not optimize on Los Angeles.

## Private replay

HeartAccess-Coverage-2026.12.23-pass04.zip SHA-256
`2edbadba0122f57b265c59c59495f44b7be57253594efcc8d191f4df20b6a400`.
Incremental. Verified 577 entries from passes 01–03 and 424 entries in pass 04. Check each SHA256SUMS in its own unpacked root and the manifest input digests. Restore the six ACHA archives to w and all six research volumes per [pass 01](../README.md), including parcel shards nationwide and CA access shards. Use SciPy and the release dependencies. Restore the 2025 [ZCTA file](https://www2.census.gov/geo/tiger/TIGER2025/ZCTA520/tl_2025_us_zcta520.zip) to bounds/zcta.zip. The scripts verify it. Use new empty output directories.

```sh
set -eu
R=research/coverage
D=build/pass04
mkdir -p "$D" replay04 build/bin
cp -r p4/sc p4/will_keys p4/will_source.parquet replay04/
g++ -std=c++17 -O3 -fopenmp services/routing/assign.cpp -o build/bin/assign
g++ -O3 -std=c++17 -Iservices/routing "$R/road_gap04.cpp" -o build/bin/road_gap04
python3 -m unittest discover -s "$R" -p 'test_*.py'
python3 "$R/boundaries.py" --cache bounds CA IL
python3 "$R/scc04.py" replay04 w bounds "$D"
python3 "$R/road_gap04.py" replay04 w "$D"
python3 "$R/will04.py" replay04 w bounds "$D"
python3 "$R/will_keys04.py" replay04 "$D"
python3 "$R/la04.py" replay04 w bounds p1/cache
python3 "$R/destination04.py" replay04 w "$D"
python3 "$R/fallback04.py" replay04 w "$D"
for f in "$D"/*; do cmp "$f" "$R/2026-12-23-pass04/$(basename "$f")"; done
```

26 tests passed. CA and IL replays reproduced ten aggregate files and eleven private Parquet outputs byte for byte. PA was separately checked twice. The private manifest lists PA bulk URLs, digests and projected checks. For a full PA recheck with those exact exports run `python3 research/coverage/pa_audit04.py p3 roll.csv pa.geojson replay04 build/pass04`. Never retain the full owner roll in the archive. For fresh acquisition only, scc_intake04.py takes an empty directory. Will processing takes the optional ZIP as its last argument and will_keys04.py accepts a final acquire argument. Never refresh in place.

Data © OpenStreetMap contributors, U.S. Census Bureau, Santa Clara County, Will County and Allegheny County via WPRDC.
