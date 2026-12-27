# Who gets a drive time?

Open [the research brief](HeartAccess-Virginia-Research.pdf) for the brief and linked charts. Open **scenarios.html** locally to change the assumed number of searchers and their relative search rates. The calculator works offline. Its figures are scenarios, not people observed.

## Files

- Running render.py adds to **art/** three graphs and the comparison table, each as a 4× PNG and vector SVG. Use the PDF to follow links. Pair the travel-time graphic with coverage and the search graphic with its hypothetical label.
- **data/census_h2.csv** holds counts from the [2020 Census DHC H2](https://data.census.gov/table/DECENNIALDHC2020.H2?g=860XX00US22201,22314,22650,23220,23510,24236,24263,24348,24465,24484). Every one of these ten deliberately chosen ZIP Code Tabulation Areas has all housing in a single category. ZCTAs approximate postal delivery areas. Census urban/rural designations differ from local land-use zoning.
- **data/areas.csv** links every place to Census H2, its live HeartAccess profile and the missing-route map. **data/groups.csv** pools all blocks within each category. The ten areas contain 1,850 blocks with housing. The Colab verification independently checked 2020 housing counts and urban/rural flags at all 1,850 blocks using [Virginia TIGER/Line](https://www2.census.gov/geo/tiger/TIGER2025/TABBLOCK20/tl_2025_51_tabblock20.zip) and [the field guide, page 130](https://www2.census.gov/geo/pdfs/maps-data/data/tiger/tgrshp2025/TGRSHP2025_TechDoc.pdf#page=130).
- **data/sensitivity.csv** omits each area in turn and then the two rural areas with less than half of housing routed. In omitted-area rows, shares use the original ten-area denominator. **data/scenarios.csv** assumes 1,000 hypothetical rural searchers and varies their per-unit rate ratio from 0 to 3. These are examples, not fitted parameters.
- **data/search_context.csv** contains Virginia and the leading state in a separate U.S. Google Trends snapshot. Its 0–100 interest index compares the share of searches for “cardiologist near me” within each state. The live query rolls forward and is sampled. The query includes general cardiology. It cannot specify the number of distinct people looking for adult congenital heart care. No search activity was attributed to any block or ZIP area.

## Reading the tables

One modeled observation per block receives a weight equal to every housing unit there, occupied or vacant. The Adult Congenital Heart Association directory snapshot supplied 392 eligible sites. The second search covers 62 individually accredited sites. Both modeled one-way times use the fastest eligible path. A listed site can also be accredited. Extra time is the within-block difference before taking a median. The model omits live traffic and parking and allows interstate travel. No searches, trips, appointment openings, or patient outcomes were observed at these addresses.

In this sample every route has either both times or neither. The share missing is missing units divided by all units in that group. Missing blocks and missing units differ in how much weight a large block receives. The paired share is the fraction of housing with both times. The representation ratio compares a group’s share of routed units with its share of all units. It is neither a website usage rate nor a population adjustment.

The two fields ending in over_60 count units strictly above one hour. Fields no_road_300m and no_path count housing units, never block counts. Each bound for an all-unit median places all missing values first or last in the ranking. Unbounded upper medians are written as inf where less than half of units have measured times. A lower bound of zero is a mathematical extreme. Neither endpoint assigns an observed time to an unmatched block. These are identification bounds, not confidence intervals. No inference to Virginia or to all rural communities is supported.

## Rebuild

Use Python 3.11 or newer. Install pandas, numpy, pyarrow, reportlab and PyMuPDF. From this directory run the following command to render the fixed editorial layout from the aggregate tables.

    python render.py

DM Sans, Lora and DM Mono are used where available. Change the font root in render.py for a different operating system. The script falls back to standard PDF fonts. Check line breaks after changing fonts. The text describes this snapshot and should be revised before applying the template to another sample.

For authorized analysts with the [December 23, 2026 research release](https://github.com/RoyceLeonD/heartaccess/blob/271f3a20c808a885da4dad0ae1a7502cbbd7d11e/releases/2026.12.23/research.json), the following command regenerates the tables except for the Census and Trends inputs. The script checks both private input checksums, joins Virginia records one-to-one, and compares ten rows against the [published regional file](https://github.com/RoyceLeonD/heartaccess/blob/271f3a20c808a885da4dad0ae1a7502cbbd7d11e/datasets/access/housing/2026.12.23/zip/south-atlantic.csv).

    python analyze.py housing/state=VA/part-000.parquet access/housing/state=VA/part-000.parquet south-atlantic.csv

The package contains no private block extracts. The plotted data are aggregated. Link targets on the live atlas may change.

## Sources and credits

HeartAccess release 2026.12.23 · [method and source credits](https://github.com/RoyceLeonD/heartaccess/blob/271f3a20c808a885da4dad0ae1a7502cbbd7d11e/METHODOLOGY.md) · [U.S. Census Bureau](https://www.census.gov/programs-surveys/geography/guidance/geo-areas/urban-rural.html) · [Adult Congenital Heart Association](https://www.achaheart.org/your-heart/resources/clinic-directory/) · [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under ODbL via [Geofabrik](https://download.geofabrik.de/north-america/us.html) · [GeoNames](https://www.geonames.org/) CC BY · [Google Trends methodology](https://support.google.com/trends/answer/4365533?hl=en)
