"""Generate discovery documents exclusively from validated geographic keys and public feeds."""
import json
import re
from collections import defaultdict
from xml.etree import ElementTree as ET

ORIGIN = "https://heartaccess.org/"
SITEMAP = "http://www.sitemaps.org/schemas/sitemap/0.9"
TOOLS = (
    "search_regions", "get_region_data", "compare_regions", "get_clinics",
    "get_methodology", "get_citation", "get_data_sources", "export_data",
    "navigate_map", "set_map_filters", "get_current_view", "get_coverage",
)


def sitemap(root, name, paths, index=False):
    doc = ET.Element("sitemapindex" if index else "urlset", xmlns=SITEMAP)
    for path in paths:
        row = ET.SubElement(doc, "sitemap" if index else "url")
        ET.SubElement(row, "loc").text = ORIGIN + path
    if not 0 < len(doc) <= 50000:
        raise ValueError(name)
    ET.ElementTree(doc).write(root/name, encoding="utf-8", xml_declaration=True)


def discover(root, meta, locations):
    groups = defaultdict(list)
    for state, code in sorted(locations):
        if not re.fullmatch('[A-Z]{2}', state) or not re.fullmatch('[0-9]{5}', code):
            raise ValueError("Invalid state or ZCTA")
        groups[state].append(f"states/{state}/{code}")
    if set(groups) != set(meta["states_available"]):
        raise ValueError("Sitemap and manifest disagree")
    # Without a root 404 Pages serves the atlas for nonexistent public paths.
    (root/"404.html").write_text("""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>Page not found · HeartAccess</title></head><body><main><h1>Page not found</h1>
<p><a href="/states">Browse states and ZIP areas</a> or <a href="/">open the atlas</a>.</p>
</main></body></html>""")
    # Root-level sitemap files can cover all paths, including sibling directories.
    maps = ["sitemap-pages.xml"]
    sitemap(root, maps[0], ["", "methodology", "states", *("states/"+s for s in groups)])
    for st, paths in groups.items():
        name = f"sitemap-{st}.xml"
        sitemap(root, name, paths)
        maps.append(name)
    sitemap(root, "sitemap.xml", maps, index=True)
    (root/"robots.txt").write_text(
        f"User-agent: *\nDisallow: /admin\nDisallow: /regions/\n\nSitemap: {ORIGIN}sitemap.xml\n")
    resources = {
        "manifest": "data/manifest.json", "methods": "methodology",
        "credits": "data/credits.csv", "coverage": "data/coverage.json",
        "clinics": "data/clinics.json", "roads": "data/road_extracts.csv",
        "housing_sources": "data/housing/sources.csv", "parcel_sources": "data/sources.csv",
        "archive": "HeartAccess-data.zip",
    }
    for layer, prefix in (("housing","data/housing/"), ("parcels","data/")):
        for level in ("national", "states", "zip_areas"):
            resources[layer+"_"+level] = prefix+level+".csv"
    if meta.get("estimates"):
        resources.update(grid="data/estimates/zip_areas.csv", grid_method="data/estimates/method.json")
    for file in resources.values():
        if not (root/(file if file!="methodology" else "methodology.html")).is_file():
            raise ValueError(f"Missing public resource {file}")
    citation = f"DSouza, Royce. HeartAccess. U.S. driving access to adult congenital heart care. Snapshot {meta['snapshot']}, version {meta['version']}."
    limits = ("Modeled uncongested driving times refer to areas, not individual journeys. "
              "Use 2020 Census housing weights for state comparisons. Parcel coverage varies. "
              "Grid estimates use equally weighted cells and must remain separate. "
              "Census ZIP areas approximate postal codes. Missing values are not zero.")
    catalog = {
        "name": "HeartAccess", "snapshot": meta["snapshot"], "version": meta["version"],
        "url": ORIGIN, "citation": citation, "limitations": limits,
        "geography": {"directory": ORIGIN+"states", "state": ORIGIN+"states/{ST}",
                      "zcta": ORIGIN+"states/{ST}/{ZCTA}", "map": ORIGIN+"?basis=housing#{ST}/{ZCTA}",
                      "key": "Uppercase two-letter state and five-digit ZCTA, preserving leading zeros",
                      "state_zip_count": len(locations), "states": {
                          st: {"count":len(paths), "sitemap":ORIGIN+f"sitemap-{st}.xml",
                               "housing": ORIGIN+f"data/housing/zip/{st}.json",
                               "parcels": ORIGIN+f"data/zip/{st}.json"} for st,paths in groups.items()}},
        "resources": {k: ORIGIN+v for k,v in resources.items()},
        "webmcp": {"page": ORIGIN, "tools": TOOLS, "availability": "Requires a supporting browser"},
    }
    (root/"ai-catalog.json").write_text(json.dumps(catalog, indent=2)+"\n")
    (root/"llms.txt").write_text(f"""# HeartAccess

> {citation} {ORIGIN}

{limits} Cite the geographic URL, snapshot, population basis, destination type and measure.

## Research

- [Browse states and ZIP areas]({ORIGIN}states)
- [Machine-readable catalog and export links]({ORIGIN}ai-catalog.json)
- [Methods and assumptions]({ORIGIN}methodology)
- [Source credits]({ORIGIN}data/credits.csv)
- [Housing-weighted state results]({ORIGIN}data/housing/states.csv)
- [Housing-weighted ZIP results]({ORIGIN}data/housing/zip_areas.csv)
- [Sitemap index]({ORIGIN}sitemap.xml)

## Geographic keys

Use the state and the five-digit Census ZIP area together. Keep leading zeros.
For example, [Virginia 22003]({ORIGIN}states/VA/22003) links to its [interactive view]({ORIGIN}?basis=housing#VA/22003).
""")
