# December 26, 2026 · Pass 20

**Research only. No active acquisition.** Keep Census housing routes, the primary road match, existing parcel data and the full grid unchanged. Smith County is quarantined. A new uncertainty calculation improved coverage on withheld routes at equal interval widths. A change to point estimates would need more evidence across regions.

Started on research/coverage 3858adcd and main 271f3a20, release 78d0ed2a (2026.12.23), lookup 4ec576e7a1568e79. No concurrent acquisition found. Matched pass 19 against its ledger, all 109 internal entries, 242 inputs, 232 code and 41 aggregate hashes. Checked 5,758 earlier entries including the Jefferson companion. Restored Analysis, Expansion, Census Housing, Routes 1–3 and six research volumes. Verified all 530 normalized parcel shards, the access shards used here, and 12 boundary digests. The pinned assignment binary was rebuilt from unchanged sources.

## Main finding · uncertainty near competing clinics

**Hypothesis.** A symmetric interval wastes width on the side away from a plausible alternative clinic. Keep the point estimate intact. For each endpoint separately, find other destinations among the ten closest paired Census origins including the block itself, within about 1.6 km using the prior fixed geographic scaling. Extend the low or high end to include those modeled times and distances, with the original uncertainty margin on each side. Do not use another origin as the reported drive. Compare with the same widths recentered on the original estimate, the original symmetric bands, and a uniform 26% expansion motivated by pass 19.

The first warning came from Collin, where the time medoid's nominal 90% bands covered only 72.73% of 99 competing blocks, or 78.79% after widening. We then tested the directional extension on separate Dallas and Denton blocks. The equal-width check was a follow-up on the same test records. Widths are averaged across endpoints and blocks. A hit requires all withheld controls in that block inside all four intervals, covering both time and distance to both clinic types. This measures agreement with modeled proxy routes. It does not establish coverage of observed trips or simultaneous coverage of clinic IDs.

[Exact validation](envelope.json) and [width sensitivity](sensitivity.json) on 1,115 blocks, 126 tracts and 14,502 paired withheld controls

| Time medoid bands | Full width, seconds | Full width, meters | Joint coverage |
|---|---:|---:|---:|
| Original | 99.11 | 4,500 | 82.15% |
| Uniform expansion | 124.73 | 5,670 | 85.29% |
| Centered at matching widths | 117.05 | 6,021 | 90.67% |
| Toward nearby alternatives | 117.05 | 6,021 | **97.22%** |

* Net 73 additional covered blocks at identical widths, 74 gained and one lost. Difference +6.55 percentage points, 95% paired tract bootstrap interval +4.47 to +8.82. Dallas rose from 90.71% to 97.25% and Denton from 90.48% to 97.02%. Against uniform expansion, time width fell 7.67 s while distance width grew 351 m.
* Around **unchanged Census predictions**, coverage increased from 90.31% to 97.67% at matched widths of 152.43 s and 5,885 m (+7.35 points, +5.08 to +9.74). Corresponding gains were +6.37 points for geographic selection, +7.26 for the previous learned rule and +6.64 for the joint selector.
* Retrospective checks on pass 19 competition cohorts gave smaller medoid gains against the equal-width control. Cook and Harris +2.06 points (+1.28 to +2.94), Lake and Ingham +1.47 (−0.75 to +5.15). These are reused records. Collin is development geography. Distance widths remain large and the transfer result exceeds the target. There is no distribution-free claim for new geography.
* Calibrate time and distance maxima using the existing spatial scale from passes 10–11, the largest county 90th order-statistic factor for each and a joint factor for the larger standardized residual. Calibration uses release precision. The envelope evaluation uses exact router units. All reported contrasts resample tracts 5,000 times with equal block weights and control averages within blocks. They are exploratory and unadjusted for multiple comparisons.

## Housing point estimates and routing

**Hypothesis.** When the Census road gap exceeds 50 m and at least four mapped ways are present, allow the time medoid when it and the geographic selection agree on both destinations. Else keep the learned choice. This is `remote` in the reports. Each choice uses one entire routed pair. The geographic choice uses the observed way closest to the coordinate medians. The time medoid minimizes total time disagreement with distance as a tiebreaker. The previous joint choice minimizes spatially weighted time and distance disagreement subject to preserving Census destinations. The prior variant also considers directional alignment. The learned model remains trained only on passes 08–09.

[All supported blocks](transfer.json) and [separate competing geography](envelope.json). Loss averages absolute time error in seconds plus absolute distance error in meters divided by 15 over both endpoints. It is a score. Wrong means either clinic ID disagrees.

| Selector | Collin, Ottawa, Kalamazoo loss | Wrong | Dallas, Denton competition loss | Wrong |
|---|---:|---:|---:|---:|
| Census | 29.14 | 0.28% | 37.82 | 13.92% |
| Geographic | 28.44 | 0.28% | 35.86 | 13.11% |
| Learned | 27.36 | 0.28% | 37.21 | 13.92% |
| Prior aligned fallback | 25.85 | 0.28% | 34.82 | 13.92% |
| Joint | **25.50** | 0.28% | 35.06 | 13.92% |
| Pass 19 vote | 27.33 | 0.27% | 35.04 | 12.96% |
| Remote | 27.11 | 0.27% | 35.42 | 13.16% |
| Time medoid | 26.06 | 0.24% | **33.39** | 12.56% |

* The first cohort has 5,679 supported blocks, 267 tracts, 72,698 paired controls and 260,745 Census housing units. Of these blocks, 5,580 are ordinary. Only Collin contributes to the 99 competing cases. Joint improved on learned by 1.86 loss units (1.45 to 2.27) and beat medoid by 0.56 (0.33 to 0.80). Joint eligible / accredited MAE was 12.75 / 12.69 s and 192 / 191 m versus Census 14.97 / 15.03 s and 213 / 212 m. Signed time bias fell from +5.89 / +5.99 s to +0.32 / +0.28 s. Matches within 50 m rose from 83.54% to 97.62%. This describes the selected origin's proximity, not a verified entrance.
* Reject remote. Its 606 switches improved loss by only 0.25 against learned, trailed joint and worsened Ottawa from 30.20 to 30.73. On ordinary blocks joint scored 25.07 against medoid 25.69. Joint also won in both road-gap strata. The cell-share split in the report uses unique 100 m cells divided by ways, with values below half called concentrated.
* On the competition transfer, medoid improved on learned by 3.81 (1.73 to 6.10) and geographic by 2.47 (1.56 to 3.60). Its advantage over joint was inconclusive (difference −1.67, −3.78 to +0.20). Dallas improved from 36.38 learned to 31.53 medoid, while Denton worsened from 41.89 to 43.91. Denton's prior selector scored 39.49. Against Census, medoid reduced eligible / accredited MAE from 13.70 / 13.58 to 10.96 / 11.39 s and 530 / 196 to 479 / 187 m. Within 50 m rose from 81.61% to 97.58%. Eligible destination error fell from 13.79% to 12.40% but accredited error rose from 0.13% to 0.16%. Keep both outcomes visible.
* No missing route was filled. With Census retained outside support, joint reduced MAE from 16.04 / 16.08 to 14.84 / 14.82 s across 10,563 assessed first-cohort blocks. Transfer medoid reduced it from 13.95 / 13.89 to 11.78 / 12.15 s across 1,401. See [first](contest/gate21.json) and [transfer](edges/gate21.json) fallback, support, bias and full comparator results at release precision.

Excluded pass 01 tracts and previously used ways. Required paired baseline, at least three in-block mapped origins with complete pairs, unique control IDs and locations, valid unique containment, block ZCTA agreement and separation above 63 microdegrees from training locations and Census. The first sample uses assessor use evidence from TX 150 and MI 85 and 81. The second uses the separate housing-coded parcel interior points from TX 151 and 152 and excludes nearest-county assignments. These sources have different evidence and point construction. Denton's release metadata reports a 2027 roll year. Treat comparisons across cohorts cautiously. [First replay](contest/controls.json) covered 201,343 records including 496 unpaired, [second replay](edges/controls.json) 20,934 including 26 unpaired. All statuses, road gaps, ID pairs and rounded times and distances agreed. See [inventory](audit.json).

## Smith County, Texas · zero published parcel observations

The [Hidalgo](https://www.hidalgoad.org/data-downloads) and [Montgomery](https://mcad-tx.org/open-records-downloads/) landing pages returned portal shells. The previous statewide file failures remain unresolved. Followed the alternative county in the queue with compatible Texas roads. No new evidence changing Gregg's quarantine.

* [Smith CAD](https://smithcad.org/downloads.html) published August 4 certified exports. Both real-property CSVs matched byte for byte in the real-only and all-property archives. Verified lengths, hashes, ZIP integrity and every row width. Counted 144,373 main and 161,997 exemption records. No independently advertised roll count located. Selected only unique matching PIN, geographic and GIS identifiers, A00 RESIDENCE, positive building value and heated area, total area at least heated area and year built 1700–2025. 64,618 passed. Exemption data did not determine residence.
* [County parcels](https://www.arcgis.com/home/item.html?id=d33583a205e741af90120a25809034a8) and [improvement points](https://www.arcgis.com/home/item.html?id=28d64de494264193ae4ac54eebd2e3a4) were retrieved December 26. Verified all 142,400 polygons and 17,391 points across 90 pages against ordered ID inventories, identical before and after counts and unchanged edit stamps per layer. The county describes approximate boundaries with no defined use limitations on parcels. No clear combined redistribution grant was found. The certified exports and GIS are different vintages. Object IDs are snapshot checks only.
* [Screen](smith.json) found six invalid or missing polygon geometries, 23,201 rows with nonunique GIS PIN, 122 with repeated roll PIN, 85 roll geographic ID conflicts, 17,974 roll records with no GIS polygon PIN and 2,979 polygon records missing roll PIN. Excluded ambiguous and linked improvement interests. Required unique polygon containment before and after rounding, full county and ZCTA coverage, GIS postal code agreement and positive-housing block with matching ZCTA. ZCTAs approximate ZIPs. No duplicate released Texas locations or prior trial coordinates found in the checks.
* Of 57,838 experimental lots across 3,676 blocks, 57,500 routed to both clinic types in two identical runs. 274 missed the 300 m road limit and 64 lacked a path. 48,964 pairs were within 50 m. [Date sensitivity](audit.json) found 51,240 missing parcel change dates and 570 GIS updates on or after export day. Requiring both dates strictly before export leaves only 6,111 pairs. **Keep all quarantined** pending stable cross-vintage matching, date reconciliation, total confirmation and terms review.
* Housing stays at 85,475 paired of 97,539 units. The 5,051 paired parcel origins in 388 blocks without a paired Census route never substitute for those missing assignments.
* [Grid displacement](smith_cells.csv) across 20 grid ZCTAs would remove 517 of 1,330 paired cells, 125 inside Smith and 392 outside. Even three areas with enough parcel observations have fewer cells. Supplementation could add 885 occupied cells to the union for 2,215, without crediting additional housing or replacing any grid result.
* [Same-lot comparison](smith_ways.json) found 5,149 common pairs among 5,266 mapped ways, five centroid-only and six way-only successes, zero destination changes. [One withheld way per block](smith_withheld.json) produced 147 separated comparisons. Same-lot MAE was 1.25 / 1.33 s against 29.18 / 29.23 s Census. That advantage requires the lot. [Separate lots](smith/gate20.json) gave 96 blocks and 1,470 controls, medoid loss 32.15 versus joint 33.01 and learned 34.22. [Road review](smith_review.json) found all three minute-scale discrepancies with 26 reviews using the earlier ranking versus none with gap alone. The newer ordering changed no decisions. Keep primary matches.

## Next work

1. Reserve Fulton GA (46) and Kane IL (59) subject to prior-use, evidence and competition checks. Test the unchanged Census and joint selectors with narrower asymmetric bands. Fit any shortening on earlier regions only. Score equal-width controls, simultaneous coverage and separate endpoint tails, including intervals for ordinary blocks. Check whether destination-specific disjoint intervals save width. Do not tune on Dallas or Denton.
2. Keep Smith private. Seek a second GIS vintage and a published real-roll control total. Resolve parent/child and missing-date semantics before expanding A00. Prioritize the official monthly Hidalgo export (294,902 housing units) or Montgomery and McLennan bulk files when accessible. Preserve all grid cells and keep proxy drives separate.

## Private replay

Follow [pass 19 restoration](../2026-12-26-pass19/README.md), including audit19 dependencies and pinned assign binary. Verify HeartAccess-Coverage-2026.12.26-pass20.zip SHA256 `e8f4767ce92b7a2ad608d7a4348802da8a5770dc3dec97fca2ab84f6fe4bac2f`. Extract to a fresh p20 and run `(cd p20 && sha256sum --quiet -c SHA256SUMS)`. Verified 173 entries, 254 inputs, 246 code and 31 aggregate hashes. Match both parcel and access shards for TX 150–152 and MI 81,85 against research.json. Reuse the verified GIS captures and roll projection. Optional fetch20 takes a fresh directory and layer 0 or 1. smith20 ingest expects smith.zip and all.zip from the private manifest. Never commit raw pages or observations. 136 tests passed. Audit, comparison, envelope and sensitivity aggregates repeated byte for byte.

```bash
set -eu
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
R=research/coverage
L=again20
D=$L/results
mkdir "$L"
mkdir "$D" "$L/p20"
for n in 1 5 6 7 9 10 11 13 14 15 16 17 18 19; do ln -s ../p$n "$L/p$n"; done
cp -r p20/{Parcels,Tax_Parcels_Improvements,roll.parquet,exemption_count.json} "$L/p20/"
python -m unittest discover -s "$R" -p 'test_*.py'
python "$R/smith20.py" "$L/p20" w bounds "$D"
python "$R/mapped20.py" "$L/p20" w bounds "$D" smith
for s in paired approaches reverse; do python "$R/${s}20.py" "$L" w "$D" smith; done
python "$R/review20.py" "$L" "$D" smith
for s in ottawa kalamazoo collin replay baseline score exact; do
  python "$R/transfer20.py" "$L" w bounds "$D" "$s"
done
for s in dallas denton replay baseline score; do
  python "$R/edges20.py" "$L" w bounds "$D" "$s"
done
for s in compare envelope sensitivity audit; do python "$R/${s}20.py" "$L" w "$D"; done
diff -qr -x README.md "$D" "$R/2026-12-26-pass20"
```

Sources include Smith CAD, Smith County GIS partners, the U.S. Census Bureau, © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) and the pinned study inputs.
