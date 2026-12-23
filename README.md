# HeartAccess

[![Verify HeartAccess](https://github.com/RoyceLeonD/heartaccess/actions/workflows/verify.yml/badge.svg)](https://github.com/RoyceLeonD/heartaccess/actions/workflows/verify.yml)

How much longer would the drive to adult congenital heart care be if the destination had to be individually accredited? HeartAccess compares the fastest modeled drive to any eligible site in the Adult Congenital Heart Association directory with the fastest drive to an accredited location.

**December 23, 2026** · [Release manifest](releases/2026.12.23/manifest.json) · [Methods and limitations](METHODOLOGY.md) · [Citation](CITATION.cff)

Across 64,373,071 residential parcel records, 63,118,498 had both routes. The median additional drive was **13.68 minutes** among those pairs. Coverage varies by county. This independent study describes modeled geographic access. It cannot establish how many patients need care or whether a clinic can see them.

## Explore a result

1. Search for **22003** and choose Annandale, Virginia. Select **Extra time** or its information button to see how the 16,530 paired drives yield a median difference of 17.63 minutes.
2. Open **Trace the data** or **How it works**. Follow the selected area from starting points through both drives to coverage and the map. **Data sources** shows the local publisher and selection rule. Switch to methods or export without losing your place.
3. Try **77833** in Brenham, Texas. With **Estimate ZIP gaps** enabled, dots mark the grid estimate. Switch to Census housing units to see the same area weighted by homes. **Guided examples** walks through the comparison.
4. Use **Export** for the selected summary, the filtered table or a full data feed. A blank measure indicates an unavailable estimate. Read ZIP and county codes as text.

## Query the tables

Use the CSV files directly from the repository. Each ZIP directory contains nine Census divisions. Read all nine together or open just one. Use the state and five-character ZIP Code Tabulation Area (ZCTA) together.

| Question | Table | Each observation represents |
| --- | --- | --- |
| How do covered residential parcels compare? | [Parcel summaries](datasets/access/parcels/2026.12.23/) | One qualifying parcel record |
| How does access vary across states on a common basis? | [Housing summaries](datasets/access/housing/2026.12.23/) | One 2020 housing unit, including vacant units |
| Where are there no qualifying parcels? | [ZIP gap estimates](datasets/access/grid/2026.12.23/) | One sampled cell in a state and ZCTA with no parcels |
| Which publisher contributed these records? | [Sources and filters](datasets/parcels/sources/2026.12.23/) | A source identified by source_id |
| How complete is local coverage? | [County coverage](datasets/parcels/coverage/2026.12.23/) | A county or equivalent |

Run this DuckDB query from the repository root.

```sql
SELECT state, zcta, records, accredited_routes AS paired,
       median_clinic_minutes, median_accredited_minutes, median_extra_minutes
FROM read_csv('datasets/access/parcels/2026.12.23/zip/*.csv',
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

## Publish from GitHub Actions

The repository is public for reading. Only **@RoyceLeonD** can update `main` or run these Actions jobs. Owner pushes to `main` run **Verify HeartAccess** automatically. Pull requests do not start verification. Both workflows check the original actor’s account ID, the user starting a rerun, the repository ID and the branch before jobs can run. The publishing jobs repeat these checks before accessing credentials.

A successful run retains the tested atlas ZIP and its checksum in the **heartaccess-static** artifact for 14 days. Publication requires a separate manual run of [Publish HeartAccess](https://github.com/RoyceLeonD/heartaccess/actions/workflows/publish.yml) on main. Select **Run workflow** and choose a destination.

| Destination | Effect after verification |
| --- | --- |
| `check` (default) | Read the Cloudflare Pages project, confirm its production branch and verify the downloaded archive locally on the runner. The live site stays unchanged. |
| `preview` | Upload the tested site to the preview branch of the heartaccess Pages project. |
| `production` | Publish the tested site to the main branch of that project. |
| `github-release` | Create a GitHub release with the static ZIP and SHA-256 file, tagged with the snapshot date and short commit ID. |

Pages uses the repository secrets `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` with Pages Edit permission. The release job uses the built-in GitHub token. The [publication workflow](.github/workflows/publish.yml) keeps the directory of research files outside all web artifacts. See [Cloudflare Direct Upload](https://developers.cloudflare.com/pages/how-to/use-direct-upload-with-continuous-integration/) and [running a workflow manually](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow).

## Repository guide

- [datasets](datasets/) owns the source registers, versioned tables, dataset-specific code and map inputs. [services](services/) contains geography, routing, statistics and validation.
- [site](site/) contains the reader interface and [guide design](site/CINETIC.md). [tests](tests/) exercises the data contracts, map, controls and exports.
- [releases/active](releases/active) selects a snapshot. A presentation change can reuse its data ID. To change data, freeze a new dated set, check the source terms, run the validation suite and update the pointer and citation together. Reverting that change restores the earlier input set.
- [Research catalog](releases/2026.12.23/research.json) records keys, counts and hashes for all 1,213 Parquet files and six separately stored ZIPs. The static build uses aggregate inputs only.

When citing a result, include the [study citation](CITATION.cff), commit or release tag, data date, area, layer, measure and number of successful drives. [Credits and terms](datasets/parcels/sources/2026.12.23/credits.csv) vary by publisher.
