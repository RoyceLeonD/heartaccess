# HeartAccess

[![Verify HeartAccess](https://github.com/RoyceLeonD/heartaccess/actions/workflows/verify.yml/badge.svg)](https://github.com/RoyceLeonD/heartaccess/actions/workflows/verify.yml)

How much longer would the drive to adult congenital heart care be if the destination had to be individually accredited? HeartAccess compares the fastest modeled drive to any eligible site in the Adult Congenital Heart Association directory with the fastest drive to an accredited location.

[Open HeartAccess](https://heartaccess.org/) · **December 26, 2026** · [Release manifest](releases/2026.12.26/manifest.json) · [Methods and limitations](METHODOLOGY.md) · [Citation](CITATION.cff)

The default Census housing layer represents 140,498,736 housing units. Both drives were available for 127,823,395 of them, with a median additional drive of **12.63 minutes**. The separate residential parcel layer has 63,246,855 pairs among 64,501,483 covered records and a median additional drive of 13.63 minutes. Coverage varies by county. This independent study describes geographic access. It cannot establish how many patients need care or whether a clinic can see them.

## Virginia study

[Research blog](https://heartaccess.org/blog) · [Rural and urban travel times](https://heartaccess.org/blog/virginia-heart-care) · [Download the study](https://heartaccess.org/blog/virginia-heart-care/study.zip) · [Notebooks, tables and source code](studies/virginia/) · [Editorial notes](studies/virginia/EDITORIAL.md)

The December 27 article uses the December 23 atlas snapshot. The site build packages a fixed study edition alongside the current atlas. Visit the [privacy policy](https://heartaccess.org/privacy) for details on location searches.

## Explore a result

1. Open [Annandale, Virginia 22003](https://heartaccess.org/?basis=housing&metric=extra#VA/22003). Choose **Trace the data** to see how 19,769 paired housing units yield a median difference of 17.85 minutes. The separate [parcel result](https://heartaccess.org/?basis=parcels&metric=extra#VA/22003) uses 16,530 paired drives and reports 17.63 minutes.
2. Open **How Tos**. The **Guide** walks through both drives, Census weighting and a ZIP area with a gap in parcel coverage. The [Methodology](https://heartaccess.org/methodology) explains collection, checks, road assignment, travel time and statistics. Use **Sources for this view** to inspect local evidence.
3. Choose **Cite** for the study citation or the exact view. Copy the reference or link, or download BibTeX or RIS. Page links record the geography, layer, destination, measure and gap setting. They omit search terms and precise coordinates.
4. Open **Exports** for the selected area, filtered rows, regional feeds or the [public data ZIP](https://heartaccess.org/HeartAccess-data.zip). Use the included guide and checksums. A blank measurement indicates an unavailable estimate. Read ZIP and county codes as text.

## Query the tables

Use the CSV files directly from the repository. Each ZIP directory contains nine Census divisions. Read all nine together or open just one. Use the state and five-character ZIP Code Tabulation Area (ZCTA) together.

| Question | Table | Each observation represents |
| --- | --- | --- |
| How do covered residential parcels compare? | [Parcel summaries](datasets/access/parcels/2026.12.26/) | One qualifying parcel record |
| How does access vary across states on a common basis? | [Housing summaries](datasets/access/housing/2026.12.26/) | One 2020 housing unit, including vacant units |
| Where are grid samples available? | [ZIP gap estimates](datasets/access/grid/2026.12.26/) | One sampled cell from an original gap, retained as parcel coverage expands |
| Which publisher contributed these records? | [Sources and filters](datasets/parcels/sources/2026.12.26/) | A source identified by source_id |
| How complete is local coverage? | [County coverage](datasets/parcels/coverage/2026.12.26/) | A county or equivalent |

Run this DuckDB query from the repository root.

```sql
SELECT state, zcta, records, accredited_routes AS paired,
       median_clinic_minutes, median_accredited_minutes, median_extra_minutes
FROM read_csv('datasets/access/parcels/2026.12.26/zip/*.csv',
              types = {'zcta': 'VARCHAR'})
WHERE state = 'VA' AND zcta = '22003';
```

The row contains 16,538 records, 16,530 pairs and medians of 6.60, 24.06 and 17.63 minutes. [See the paired calculation](METHODOLOGY.md#how-to-read-the-difference) before comparing the columns.

## Build the atlas

The public build needs Python 3.11 or later and the checked-in summaries and boundaries. It works offline. Run from the repository root.

```sh
python3 -m datasets.lookups.build
python3 -m http.server 8000 --bind 127.0.0.1 --directory build/site
```

Open [the local atlas](http://127.0.0.1:8000/) or go straight to [Annandale](http://127.0.0.1:8000/#VA/22003). To inspect the [December 20 baseline](releases/2026.12.20/manifest.json), add `--version 2026.12.20` to the build command. Run the default build again before packaging.

For developer checks, use Node 24, GNU Make and a C++17 compiler with OpenMP. The [verification workflow](.github/workflows/verify.yml) includes the exact Playwright browser setup. The separate [research instructions](METHODOLOGY.md#reconstruct-the-research-tables) cover Parquet and the routing model.

```sh
make verify routing build
python3 scripts/package.py
(cd build/release && sha256sum --check SHA256SUMS)
```

## Verify and publish from GitHub Actions

Open a same-repository pull request to `main` as **@RoyceLeonD**. [Verify HeartAccess](.github/workflows/verify.yml) tests the proposed merge on open, update, reopen and ready for review. It checks both parents and rejects stale heads and bases. The owner and repository checks also apply to reruns. Candidate runs use read-only permissions, never use deployment credentials and do not upload a release artifact.

Before merging, confirm the successful **verify** job for the current PR head and base, including both Playwright steps and the final freshness check. If `main` advances, update the branch and retest. A skipped job does not count. The desktop and mobile tests run against the extracted, checksummed ZIP. The retained-grid test always exercises a simulated overlap. It also checks every real overlap profile and opens a sampled overlap on both screen sizes when present. Look for `PASS retained grid real` in the logs on a release with sampled overlaps.

For a local browser run after packaging, use the Playwright setup in the workflow, then run

```sh
HEARTACCESS_TEST_SITE=build/site bash scripts/browser-tests.sh smoke atlas research-browser retained-grid
```

After merging, the owner push builds and verifies the exact `main` commit. Its **heartaccess-static** artifact contains the atlas ZIP and SHA-256 file for 14 days. For automated promotion, the release process pins the successful main push's `commit`, `run_id` and archive `sha256` in a separate `.github/heartaccess-release.json` PR. An owner merge of that pin triggers [Publish HeartAccess](.github/workflows/publish.yml) for Pages and GitHub Releases. A normal merge does not deploy.

For a manual run on `main`, select **Run workflow** and choose a destination.

| Destination | Effect after verification |
| --- | --- |
| `check` (default) | Read the Cloudflare Pages project, confirm its production branch and verify the downloaded archive locally on the runner. The live site stays unchanged. |
| `preview` | Upload the tested site to the preview branch of the heartaccess Pages project. |
| `production` | Publish the tested site to the main branch of that project. |
| `github-release` | Create a GitHub release with the static ZIP and SHA-256 file, tagged with the snapshot date and short commit ID. |
| `full-release` | Publish the same verified archive to Pages and GitHub Releases. |

Pages uses the repository secrets `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` with Pages Edit permission. The release job uses the built-in GitHub token. The [publication workflow](.github/workflows/publish.yml) keeps the directory of research files outside all web artifacts. See [Cloudflare Direct Upload](https://developers.cloudflare.com/pages/how-to/use-direct-upload-with-continuous-integration/) and [running a workflow manually](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow).

## Notify search engines after publishing

[Research RSS](https://heartaccess.org/blog/feed.xml) · [Sitemap index](https://heartaccess.org/sitemap.xml) · [Discovery catalog](https://heartaccess.org/ai-catalog.json)

For IndexNow, list only new or changed canonical pages in [the submission file](.github/indexnow-urls.txt) after deployment. Review with `python3 scripts/indexnow.py`. An owner push to main that changes that file triggers the read-only [submission workflow](.github/workflows/indexnow.yml). It verifies the live ownership proof and canonical URLs before notifying IndexNow. An ordinary site release does not resubmit the list. The workflow can also be run manually. A successful response acknowledges receipt. Search engines decide when and whether to index each URL.

## Repository guide

- [datasets](datasets/) owns the source registers, versioned tables, dataset-specific code and map inputs. [services](services/) contains geography, routing, statistics and validation.
- [site](site/) contains the reader interface and [guide design](site/CINETIC.md). [tests](tests/) exercises the data contracts, map, controls and exports.
- [releases/active](releases/active) selects a snapshot. A presentation change can reuse its data ID. To change data, freeze a new dated set, check the source terms, run the validation suite and update the pointer and citation together. Reverting that change restores the earlier input set.
- [Research catalog](releases/2026.12.26/research.json) records keys, counts and hashes for all 1,215 Parquet files in six private baseline archives and one private San Francisco update. The static build uses aggregate inputs only.

When citing a result, include the [study citation](CITATION.cff), commit or release tag, data date, area, layer, measure and number of successful drives. [Credits and terms](datasets/parcels/sources/2026.12.26/credits.csv) vary by publisher.
