# December 26, 2026 · Pass 22

**Research only. No active acquisition.** Retain the published parcel data, Census routes, road matches and entire grid. Hidalgo County has 26,543 new experimental pairs in two quarantined subsets. A road disagreement check located 15 of 21 large proxy discrepancies at the same review budget that found none by road gap. The sparse housing rule did not reliably beat the prior joint selector.

Started on research/coverage 9848eaa7 and main 271f3a20. Release 78d0ed2a, snapshot 2026.12.23, lookup 4ec576e7a1568e79. No overlapping work found. Verified pass 21 against its recorded archive digest, 580 internal entries, 276 inputs, 260 code and 41 aggregate hashes. Checked 6,040 earlier entries including the Jefferson companion. Restored the saved Analysis, Expansion, Census Housing, Routes 1–3 and six research volumes. Matched 530 normalized parcel shards, relevant route shards and 12 boundary digests. Rebuilt the pinned assignment binary.

## Hidalgo County, Texas

The release has zero county parcel observations. The separate housing baseline has 294,902 units, 285,801 with paired routes. [Hidalgo CAD](https://www.hidalgoad.org/data-downloads) and [McLennan CAD](https://mclennancad.org/) returned application shells to this downloader. Used regional and city GIS sources for a limited Hidalgo test on the existing Texas graph.

**Source audit.** Captured December 26. All seven service counts matched unique inventory IDs before and after collection. Verified the ordered IDs on 273 pages, their hashes, layer metadata and geometry. No owner, street address or deed fields requested. Full advertised layers do not establish complete county coverage. The item license fields were empty or absent. Establish reuse terms and reconcile the roll and effective dates before any promotion.

- [RGV 9-1-1 regional basemap, Hidalgo layer 7](https://gis.rgv911.org/server/rest/services/RGV911_Basemap_MIL1/MapServer/7) returned 338,151 polygons including 98 missing or invalid shapes. PROP_ID and F_PROP_ID agreed, but repeated property and geographic keys affected 3,327 and 4,973 rows respectively, including empty keys. All edit and creation stamps were November 25, 2026 UTC. These look like a bulk refresh. The ArcGIS item dates to 2023. All 338,151 state class fields were empty. **Never select on regional build year alone.**
- [Edinburg HCAD](https://www.arcgis.com/home/item.html?id=d4cd6a54370743e6b1e4b1dab0fb7f80) layer 260804 supplied 61,036 features (31 invalid) and [City Engineering address points](https://www.arcgis.com/home/item.html?id=3011557d6b2c495491031821c6c4ab84) supplied 59,964 (one invalid). There were 65 municipal rows without a regional property ID match. Required class A1, type R, positive improvement area and value, build year 1700–2022, unique positive integer property ID and distinct 20-character geographic ID. Both IDs, year and footprint had to agree with the regional layer. The footprint tolerance was approximately 1 mm with a 0.01% relative area guard. Of 31,699 eligible rows, 30,957 passed the cross-source checks.
- Required a single active residential address with matching unique PID and distinct rounded location, exclusive to the same lot in both layers before and after rounding. The postal code had to agree with the parcel ZCTA and block ZCTA. 25,117 passed the address geometry tests. Excluded 61 postal mismatches and 28 zero-housing block cases, which overlap. Never used mailing ZIP. A ZCTA remains a Census approximation.
- Palmview supplied [2023](https://www.arcgis.com/home/item.html?id=ae3c7b1e33024f73bd362aa0ed8444cd), [2024](https://www.arcgis.com/home/item.html?id=86c7b29159194638b8e9f6627c0fed01), [January 2025](https://www.arcgis.com/home/item.html?id=2fa4aa05a839439eaa44629ec20714b3) and [October 2026](https://www.arcgis.com/home/item.html?id=dca66b1189884fa68f90603d10245cdd) items with 5,837, 5,818, 5,736 and 5,804 records. Labels describe the item or layer, not certified roll dates. Required A1 and R, stable IDs, same build year, unchanged positive improvement area and consistent geometry across all four and the regional footprint. 1,520 survived. Eight failed ZCTA containment. **Palmview lacks independent postal confirmation** and stays separate.
- In both subsets required a unique interior centroid, whole regional polygon contained in county and ZCTA, consistent positive-housing block, and no duplicates against released coordinates. Checked cross-subset identifiers and locations, plus earlier Texas trial locations. See [selection code](../hidalgo22.py), [Edinburg](coe.json), [Palmview](palm.json) and [cross-check](audit.json).

| Experimental parcel observations | Screened | Both clinics | Within 50 m and paired | New ZCTAs | Paired grid cells lost on replacement |
|---|---:|---:|---:|---:|---:|
| Edinburg service area | 25,056 | 25,031 | 22,467 | 7 | 226 |
| Palmview service area | 1,512 | 1,512 | 1,376 | 2 | 165 |
| Combined audit only | 26,568 | 26,543 | 23,843 | 9 | 391 |

Two exact route runs per subset agreed, including checks against 454,927 Texas baseline rows. The 25 failures had no road within 300 m. Of the paired observations, 689 were in 44 blocks without a published Census pair. They confer no additional housing routes. [Cell replay](union_cells.csv) found 355 occupied parcel cells, 263 shared with 654 paired grid cells. The union has 746 cells. All nine areas would lose support under wholesale replacement, including four with plenty of pairs but fewer cells. In 78538, none of the 49 grid cells overlap the three trial cells.

## Road matching

**Hypothesis.** Disagreement with an alternative nearby road predicts large origin sensitivity better than a large primary road gap. Use this only to select reviews. The reference is a second point within the lot on the same graph. It cannot establish actual driveway access.

[Edinburg postal replay](postal.json) retained 25,041 same-block points. Both positions yielded 25,016 pairs with no availability switches. [Mapped buildings](coe_ways.json) gave 717 common pairs in 45 blocks with no destination changes. The one-per-block postal comparison left just two well-separated fresh cases. [Palmview](palm_ways.json) had zero qualifying building controls. Neither supports a change to the chosen origin.

For a separate [held-out review test](review.json), excluded the building comparison blocks and pass 01 sample tracts. Required centroid-to-postal separation above 63 microdegrees in coordinate space. Replayed 8,949 rows in 879 blocks and 31 tracts. Ten remained unavailable. For each centroid with a pair, flag an alternative edge within 10 m of the primary gap if it loses a route, disagrees on a destination or changes either time by at least a minute. The alternative excludes shared endpoints. All primary outputs matched exactly.

Among 8,939 common pairs there were 21 discrepancies of at least a minute and no destination swaps. **29 reviews flagged 15 events, versus zero for the 29 largest road gaps**. The paired tract bootstrap difference was +1.68 events per 1,000 screened rows (95% +0.38 to +3.66). Six events went unflagged. The postal points also participated in the parcel screen, so the test concerns sensitivity within selected lots only. Never substitute an alternative road to raise availability. The smaller [building probe](probe_independent.json) flagged three, including its sole large discrepancy.

## Housing model and uncertainty

**Frozen test.** Below one mapped residential way per two Census units, use the earlier learned decision to keep Census or take the time medoid. Else use the joint time and distance selector. Both retain Census destinations and select an existing paired route. Compare with unchanged Census, the observed point closest to coordinate medians, the learned gate, time medoid, joint and the previous aligned selector with joint fallback. The six new counties exclude older sample tracts and building IDs. The test uses paired Census blocks, distinct assessor keys and rounded locations, reported evidence, county and block/ZCTA agreement, and more than 63 microdegrees of separation from training points and the Census point. At least three mapped ways with all paired and paired assessor controls are required for comparison.

Replayed all 750,332 controls against the pinned graph. Status, gap, both destination IDs and rounded time and distance all agreed with release values. 749,789 paired, 434 lacked a nearby road and 109 lacked a path. Results measure agreement across proxy locations on the same road network. They cannot establish real driving times or justify filling gaps.

[Combined report](summary.json) covers 104,204 paired controls in 4,658 supported blocks and 429 tracts. Loss is mean absolute time in seconds plus mean absolute distance in meters divided by 15, averaged over endpoints and controls within each equally weighted block. Intervals are from 5,000 paired tract bootstrap draws. Exploratory differences are unadjusted for multiple tests.

| Withheld county | Blocks | Census | Geographic | Joint | Sparse rule | Simultaneous coverage of sparse rule |
|---|---:|---:|---:|---:|---:|---:|
| [Montgomery PA](first/test.json) | 1,553 | 32.29 | 30.33 | 27.85 | 28.17 | 93.95% |
| [Lancaster PA](first/test.json) | 479 | 32.65 | 31.05 | 29.50 | 29.19 | 94.36% |
| [Kenton KY](second/test.json) | 972 | 30.14 | 28.14 | 26.01 | 26.25 | 90.43% |
| [Contra Costa CA](second/test.json) | 649 | 35.72 | 37.03 | 34.71 | 33.00 | 96.76% |
| [Northampton PA](reserve/test.json) | 418 | 25.88 | 27.50 | 25.52 | 25.26 | 84.69% |
| [York PA](reserve/test.json) | 587 | 32.21 | 30.94 | 30.33 | 30.27 | 92.67% |
| All | 4,658 | 31.77 | 30.70 | 28.70 | 28.55 | 92.66% |

- The rule improved loss by 3.22 versus Census (95% 2.44–4.08) and 2.16 versus geographic (1.58–2.75). Versus joint the difference was −0.15 (−0.57 to +0.26), versus aligned −0.32 (−0.78 to +0.14). Learned alone scored 29.68, time medoid 29.11 and aligned 28.87. Keeping Census off support narrowed the change to 30.56 → 30.14 across 36,021 assessed blocks. No housing availability gain.
- Eligible / accredited absolute errors fell from 16.27 / 16.32 s and 239 / 225 m to 14.29 / 14.14 s and 221 / 209 m. Signed time bias moved from +5.53 / +5.82 s to +0.90 / +0.97 s. The share within 50 m rose from 72.33% to 91.65% but joint reached 97.64%. With Census gaps over 50 m, joint still beat the rule 40.18 to 40.34. Either-destination errors stayed at 0.43% overall and 14.37% near competition. Retaining the published IDs prevents correcting destination mistakes.
- **No reliable gain over previous selectors.** The direction reversed across counties. An [adaptive follow-up](reserve/alternative.json) trained a shallow boosted model on 11,951 blocks in nine earlier counties including the first four here. Used equal county weight, clipped differences and only mapped count, units, ratio, gap, strict eligibility and nearby competition. Northampton and York were held out. It chose learned on 117 of 1,005 blocks. Loss 28.17 versus 28.19 for the fixed rule (−0.02, 95% −0.83 to +0.63), 28.33 joint and 28.13 aligned. Reject added complexity.

**Separate intervals.** Repeat the pass 21 split with unshortened pass 20 margins. Preserve the point estimate. Use the closest ten paired Census points including self within about 1.6 km by the previous fixed scaling. For each endpoint separately, include alternative destinations and leave gaps between disjoint intervals. Width means union length averaged over endpoints and blocks. A hit requires all controls inside all four marginal sets. This says nothing about destination correctness or the feasibility of a particular trip.

On 136 competition blocks in 33 tracts, unchanged Census distance width fell from 9,608 to 8,374 m (−1,234 m, 95% −2,360 to −295) with 94.85% simultaneous coverage under both definitions. No additional misses were observed. Across all 4,658 blocks savings averaged only 36 m. Keep split under study. The sparse rule dropped simultaneous coverage from Census 94.83% to 92.66%. Northampton is the clearest failure, 93.30% to 84.69%. Both time upper tails missed in 6.46% of blocks each versus 0.24% eligible and 0.96% accredited for Census. Do not promote.

## Next work

1. Seek the certified Hidalgo roll and reconcile the regional refresh, local vintages, missing classes, key changes and usage terms. Look for dated municipal assessor extracts outside these two areas and independent Palmview postal evidence. Check McLennan again. Keep all grid observations.
2. Replicate the 10 m alternative-road warning with a fixed review budget on a different county with independent same-lot locations. Preserve failures. Examine missed cases and shared source errors before considering any route correction.
3. Reserve Bullitt KY (479) and Solano CA (517), subject to checking source evidence, road compatibility and prior use. Test shifting only time bands toward the upper tail at equal total width, using development geography to freeze the shift. Compare both tails, simultaneous hits and control-count strata. Keep the unshifted split, envelope, Census and joint comparisons. Treat every county here as used.

## Private replay

Follow [pass 21 restoration](../2026-12-26-pass21/README.md), including all earlier Texas trial files referenced by audit22. Match normalized parcel and access shards for PA 132, 133, 134, 136, KY 70 and CA 12 against research.json. Restore the pinned assignment binary and Texas, Pennsylvania, California and Kentucky inputs. Check HeartAccess-Coverage-2026.12.26-pass22.zip SHA256 `917a1c4df92475b824a6ad2880225e4699af206137fa3806863e5fe0e2fbfbc6`. Extract into fresh p22 and check all 372 entries. The manifest covers 290 inputs, 273 code and 34 aggregate digests. Reuse materialized observations. No raw pages or observations belong in Git.

150 tests passed. All three frozen score files, the adaptive comparison and pooled report repeated byte for byte. For full replay in a disposable directory use the verified captures. Optional acquisition via valley22.py takes a fresh private folder and one or more source names. Stop on any version or count mismatch.

```bash
set -eu
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
(cd p22 && sha256sum --quiet -c SHA256SUMS)
R="$PWD/research/coverage"
python -m unittest discover -s "$R" -p 'test_*.py'
mkdir again22
cd again22
mkdir p22 results
for n in 1 5 6 7 9 10 11 13 14 15 16 17 18 19 20 21; do ln -s ../p$n p$n; done
ln -s ../w w
ln -s ../bounds bounds
for n in regional edinburg palm23 palm24 palm25 palm26 postal; do
  ln -s "../../p22/$n" p22/$n
  python "$R/project22.py" p22 "$n"
done
for n in coe palm; do
  for s in screen route; do python "$R/hidalgo22.py" p22 w bounds results "$n" "$s"; done
  python "$R/mapped22.py" p22/$n w bounds results "$n"
done
python "$R/postal22.py" p22/coe w bounds results
python "$R/audit22.py" . w results
python "$R/approaches22.py" . w results hidalgo
python "$R/risk22.py" p22 w results
for k in first second reserve; do
  case "$k" in
    first) names="mont_pa lancaster" ;;
    second) names="kenton contra_costa" ;;
    reserve) names="northampton york" ;;
  esac
  for s in $names replay baseline; do python "$R/holdout22.py" . w bounds results "$s" "$k"; done
  python "$R/switch22.py" w results "$k"
done
python "$R/adaptive22.py" results
python "$R/summary22.py" p22 results
diff -qr -x README.md results "$R/2026-12-26-pass22"
```

Sources include RGV 9-1-1, the cities of Edinburg and Palmview, Hidalgo CAD, the U.S. Census Bureau, © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) and the pinned study inputs.
