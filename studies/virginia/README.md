# Virginia | Travel time to adult congenital heart care

[Read the article](https://heartaccess.org/blog/virginia-heart-care) · [Markdown](https://heartaccess.org/blog/virginia-heart-care/article.md) · [Study ZIP](https://heartaccess.org/blog/virginia-heart-care/study.zip) · [Research brief](HeartAccess-Virginia-Research.pdf) · [Next reporting pass](EDITORIAL.md)

This is the December 27, 2026 edition. The ten-area study uses the [December 23 atlas](https://github.com/RoyceLeonD/heartaccess/tree/271f3a20c808a885da4dad0ae1a7502cbbd7d11e/releases/2026.12.23) and a December 19 clinic directory. Atlas links open the latest edition. Updating the map does not change the tables here.

## Start here

- Open **HeartAccess-Virginia-Rural-Urban-Travel-Times.html** in a browser for the approved offline article, including four interactive figures and CSV downloads. The web edition adds direct chart files, a sensitivity control, citations and downloads.
- [Urban and rural notebook](HeartAccess-Virginia-Urban-Rural.ipynb) · [Run in Colab](https://colab.research.google.com/github/RoyceLeonD/heartaccess/blob/main/studies/virginia/HeartAccess-Virginia-Urban-Rural.ipynb). Check denominators, compare travel times, inspect the range under missing data and follow links to Census tables and maps.
- [Reporting notebook](HeartAccess-Virginia-Reporting.ipynb) · [Run in Colab](https://colab.research.google.com/github/RoyceLeonD/heartaccess/blob/main/studies/virginia/HeartAccess-Virginia-Reporting.ipynb). Check population coverage and the Google Maps audit and reproduce the four figures.
- [Analysis and source guide](RESEARCH.md) and [search scenarios](scenarios.html). Download the HTML to vary assumptions offline. It estimates how many hypothetical searchers might live in blocks without route estimates. It cannot measure search activity.
- [Methods audit](reporting/audit.md), [local accounts](reporting/local-reporting.md), [clinical literature](reporting/clinical-reporting.md) and [future fieldwork](reporting/fieldwork.md) are reporting material in this repository. Follow the cited sources for the original accounts.

The public notebooks include only aggregate inputs and public listing observations. Run all cells with Jupyter, pandas, NumPy and matplotlib. The notebooks preserve the published block-weighted results. Recovering those medians from ZIP medians alone is impossible. The original input checks and calculations are in [analyze.py](analyze.py) for authorized analysts. Neither the site nor this archive distributes the block extracts.

## Build

From the repository root, run `make build` to generate the site or `python3 -m studies.virginia.build > /tmp/virginia.html` to reproduce just the standalone file. The archive in this directory is checked against that output. The static generator reads only the fixed study files. Run `python3 studies/virginia/render_figures.py` with pandas, NumPy and matplotlib to redraw the article graphics. The separate research brief has its own optional [renderer](render.py).

The download includes the article, public notebooks, aggregate tables, chart files, research brief and scenarios. The source code, reporting notes, planning template and editorial backlog are available in GitHub. Third-party material retains its original terms. Cite HeartAccess, the date, geography, weighting and destination alongside any figure.
