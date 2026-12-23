# December 23, 2026 · Pass 03

Research only. No active acquisition. Baseline main 271f3a20, release 2026.12.23, lookup 4ec576e7a1568e79. Parent f069ab84. Compare each cohort separately with the release. Do not add these observations to published housing units or grid cells.

## Macomb County, Michigan

**93,387 candidate lots, 93,382 paired routes, one previously empty county and 35 new parcel ZCTAs.** The published Census model remains at 363,901 paired of 369,404 units. No replacement authorized.

- [County GIS](https://www.macombgov.org/departments/planning-and-economic-development/mapping-and-data-services) links to the open data portal. Public [parcel service](https://www.arcgis.com/home/item.html?id=e073e8402b3544628d684719c5cd79d1) belongs to the Macomb County organization K0qS4r8AEJxrE8em, category Open Data / Tax Parcels. Item terms blank. Hold for reuse review. No owner fields requested. The service revision is Nov 28, 2026. All 333,069 IDs matched across 167 pages, with identical before and after count, ID set and revision. GlobalIDs unique. Use tax ID plus county and retain GlobalID to recheck across refreshes. Cross-vintage stability remains unproven. [Counts and exclusions](macomb.json)
- Drop three invalid shapes, malformed and repeated keys, ambiguous building hits and coordinate collisions. Require an explicitly residential OSM building way point in just one valid parcel, inside at both original and routing precision. Exclude dormitories. Choose lowest eligible way ID per lot. The tax type alone provides no dwelling evidence. This sample heavily favors mapped houses. No occupancy or household count inferred.
- Check whole-lot county and ZCTA containment, unique point membership in a valid positive-housing Census block in Macomb, released block ZCTA agreement and published coordinate collisions. The unchanged graph reproduced all 201,484 Michigan baseline rows, including status, destinations, gap, time and distance. Validate both searches, accreditation, speed, endpoint separation and the 300 m limit. One origin outside the road limit and four without paths retained as failures.
- [Grid comparison](grid.csv) covers 38 ZCTAs, 35 with grid fallback. Seven would replace **290 paired cells with 79 paired lots**. In 48096 the change is 44 to one, and in 48062 it is 45 to three. Keep the grid visible. Suppress parcel medians under five. In the 14 with at least 30 pairs on each side, median absolute accredited difference was 0.96 minutes, maximum 2.88. Counts and weighting differ.

## Housing origin experiments

The reference is another modeled origin on the same graph. No observed trip times are available. The primary outcome is block-weighted mean absolute accredited error in seconds. Uncertainty uses 5,000 paired tract bootstrap draws. Reports include both destinations, time and distance errors, signed bias, extra time, road gaps, 60-minute crossings, upper tails and selection counts. The interval measures sampling variation within selected geography only.

| Test | Paired blocks | Census | Nearest coordinate median | Pass 01 central | Challenger |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Macomb withheld way](model.json) | 2,384 | 11.160 | 10.929 | 9.365 | 9.930 with Census below threshold |
| [Oakland separate assessor locations](oakland.json) | 5,364 | 11.419 | 10.946 | 9.958 | 9.940 with distance tie-break |

**Reject the 30-second switch.** In Macomb, removed all 15 previously studied blocks. Withheld one hashed way per 3,844 blocks before screening. Of 2,385 eligible groups, one Census origin had no path. No imputation. On common support central lowered accredited error by 1.795 seconds (95% interval 1.418–2.191). It improved [130 of 180 tracts](macomb_regions.csv) and worsened 42. Choosing central only when the training range exceeded 30 seconds raised error by 0.565 seconds vs always central (0.383–0.757). Geographic fallback raised it by 0.516 (0.404–0.627). Even the low-spread group favored central. Check for shared map-source bias.

**Distance tie-break is promising for mileage only.** Oakland used 206,834 residential ways from previously paired Census blocks. No missing-road blocks from pass 01. Against source 84, excluded all 53,397 records at repeated coordinates. Required a unique interior block match, matching ZCTA and separation over 63 microdegrees from the nearest training point and own Census origin. Distinct locations can represent the same structure. Among 5,679 eligible groups, 5,364 had controls with 66,810 pairs and 11 failures. Central lowered error vs Census by 1.461 seconds (1.250–1.705), improving [211 of 251 tracts](oakland_regions.csv) and worsening 39. Resolve ties on the central time score by minimum sum of deviations from the two median distances, then by way ID. This changed 1,171 choices. Accredited distance MAE fell 0.0030 mi (0.0019–0.0043) and eligible distance MAE fell 0.0022 mi (0.0011–0.0033). Both time intervals include zero. Median-based choices always keep one observed route pair. Zero destination disagreements here provide limited evidence near catchment boundaries because training groups must agree on both sites.

## Sparse counties and quarantined Allegheny trial

[Sparse queue](sparse.csv) ranks 215 already represented counties with fewer than 50 parcel records per 1,000 Census units and some paired housing in the 18 road states. This is a sampling priority, not a coverage fraction. The top four have just 1, 11, 125 and 48 released rows respectively. Their contributing source IDs 21, 11, 127 and 160 are concentrated across county lines in San Bernardino, Alameda, Butler and Williamson. Investigate boundary spillover before crediting county-wide coverage.

**Allegheny, PA remains quarantined.** [Assessment catalog](https://data.wprdc.org/dataset/property-assessments) CC0. The bulk download matched advertised size but its SHA-256 differed from the catalog hash. Discarded without use. A first API client also failed because it sent an ArcGIS-only parameter. The corrected CKAN projection retrieved 584,996 advertised rows in 59 pages in increasing internal ID order with stable resource revision, 584,996 unique PARIDs and no blanks. Internal row IDs are sparse, not parcel identifiers. No owner columns requested from the API. Retained only a house-number presence indicator.

[December boundaries](https://data.wprdc.org/dataset/allegheny-county-parcel-boundaries1) contained 587,066 shapes, matching the catalog CSV API count but differing from 577,204 in the embedded XML. License unspecified, informational use disclaimer and access note. PASDA layer 25 reported service not started. GDAL warned about winding and complex polygons. Exclude 63 invalid geometries plus malformed and repeated PINs. Count reasons overlap. Require residential classification, single through three-family or rowhouse use, positive house number and living area, build year 1800 through 2026. Of 407,110 qualifying roll records, 47 did not match a valid keyed shape. Require a unique interior projected centroid at routing precision and the Macomb geographic checks. No published point or within-county ID collisions detected. The release has 125 Allegheny records whose source concentrates in Butler. A differently located duplicate with a different key remains possible.

[Diagnostic only](allegheny.json) — 401,232 points, 401,167 paired, 54 beyond cutoff, 11 no path. Replayed all 278,324 Pennsylvania blocks exactly. No change to coverage. Of 99 potential new [grid areas](pa_grid.csv), none would lose paired count but 15123, 15222 and 15321 have below 30 pairs. No modeling on these observations this pass.

## Next work

1. Reconcile the Allegheny source discrepancy with a second December boundary export and a full independent PIN/GlobalID inventory. Review the catalog hash algorithm, nonconsecutive API IDs, unmatched keys, complex geometries, cross-border duplicates and terms. Keep the PA trial separate. Do not promote either state's results.
2. Try [Santa Clara County](https://data.santaclaracounty.gov/) or a direct [Riverside assessor download](https://www.rivcoacr.org/bulk-data-sales). Riverside's open layer 40 returned HTTP 403 for metadata, count and ID list. The El Paso open government page and city services returned challenge or non-JSON responses. Hidalgo's landing page returned an app shell. Caldwell's other layer d931237041d6487690e4816680b98619 has Prop_ID but no use or structures. Keep prior Texas, SF, Lassen and Lincoln Parish holds.
3. Reserve an unseen county with more destination changes. Replicate the distance tie-break against both primary comparators with destination mismatches, distance on both routes and signed bias as guardrails. Quantify failed eligibility near clinic boundaries separately. Preserve all seven Macomb grid areas.

## Private replay

HeartAccess-Coverage-2026.12.23-pass03.zip SHA-256
`3d90323a046bcc0e05315d58da454b1c3468aa45a9c75d5d61d97745003cc294`.
Incremental. Verify SHA256SUMS inside each of the three unpacked passes. Pass 03 manifest lists input and code digests. Reuse the raw and projected caches, never reacquire into an existing checkpoint. With the release dependencies plus SciPy, restore w and the six research volumes per [pass 01](../README.md). p1 and p3 below are separate private roots. Use new empty output directories.

```sh
set -eu
R=research/coverage
D=build/pass03
mkdir -p "$D" replay03 bounds
cp -r p3/raw p3/allegheny p3/leads replay03/
cp w/nat/raw/tl_2025_us_zcta520.zip bounds/zcta.zip
make routing
python3 -m unittest discover -s "$R" -p 'test_*.py'
python3 "$R/boundaries.py" --cache bounds MI PA
python3 "$R/sparse03.py" w "$D"
python3 "$R/macomb03.py" replay03 w bounds "$D"
python3 "$R/model03.py" replay03 w p1/cache "$D"
python3 "$R/oakland03.py" replay03 w bounds p1/cache "$D"
python3 "$R/allegheny03.py" replay03 w bounds "$D"
for f in "$D"/*; do cmp "$f" "$R/2026-12-23-pass03/$(basename "$f")"; done
```

Nineteen synthetic tests passed. Fresh Michigan replay reproduced all seven aggregate files including the sparse queue and all five private Parquet outputs byte for byte. PA used the archived API projection and one full spatial and routing pass. Separate acquisition scripts macomb_intake.py and allegheny_api.py take an empty destination directory. Data © OpenStreetMap contributors, U.S. Census Bureau, Macomb County and Allegheny County via WPRDC.
