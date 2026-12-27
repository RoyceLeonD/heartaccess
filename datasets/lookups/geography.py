"""Pre-render public profiles from the same checked aggregates used by the atlas.

State pages are static. A Pages route selects ZIP HTML from a slice containing
at most 100 documents, keeping the deployment well below the asset count cap.
"""
from collections import defaultdict
from html import escape
from itertools import groupby
import json
import re

ORIGIN = 'https://heartaccess.org'
STUDY = 'HeartAccess: U.S. driving access to adult congenital heart care'

CSS = """
*{box-sizing:border-box}
body{margin:0;background:#f3f7f8;color:#173747;font:1rem/1.55 system-ui,sans-serif}
main,nav{max-width:64rem;margin:auto;padding:1.2rem}
nav,.row{display:flex;align-items:center;justify-content:space-between;gap:.8rem;flex-wrap:wrap}
header{background:white;border-bottom:1px solid #d6e3e7}
a{color:#00665f;text-underline-offset:.2em}
a:focus-visible{outline:3px solid #0755b5;outline-offset:3px}
.brand,.cta,.links a{text-decoration:none;font-weight:650}
.brand{font-size:1.25rem;letter-spacing:-.04em;display:flex;align-items:center;gap:.45rem;color:#163848}
.cta{display:inline-block;color:white;background:#006a62;border-radius:.6rem;padding:.65rem 1rem}
.cta:hover{background:#004640}
h1,h2,p{margin:.45rem 0}h1{line-height:1.12;font-size:clamp(2rem,5vw,3.1rem);letter-spacing:-.04em;overflow-wrap:anywhere}
h2{font-size:1.2rem}small{display:block;color:#466472;font-size:.9rem}
.tag{color:#00665f;font-size:.78rem;font-weight:750;letter-spacing:.08em;text-transform:uppercase;margin-top:1.5rem}
.pair,.links{display:grid;gap:1rem;margin:1.5rem 0;grid-template-columns:repeat(auto-fit,minmax(min(21rem,100%),1fr))}
article,.links a{padding:1.2rem;background:white;border:1px solid #cfdee3;border-radius:.9rem}
article{display:flex;flex-direction:column;min-width:0}
article h2{margin:0}
article .actions{margin-top:auto;padding-top:.8rem}
strong{font-size:1.1rem;color:#00665f}
table{border-collapse:collapse;width:100%;margin:1rem 0;font-variant-numeric:tabular-nums;font-size:.92rem}
td,th{padding:.65rem .15rem;border-bottom:1px solid #dbe6e9;text-align:right;overflow-wrap:anywhere}
th{text-align:left;font-weight:500}thead th{text-align:right;font-size:.83rem}thead th:first-child{text-align:left}
.links{grid-template-columns:repeat(auto-fit,minmax(min(15rem,100%),1fr));gap:.5rem}
.links a{display:flex;align-items:baseline;gap:.65rem;padding:.65rem 1rem;overflow-wrap:anywhere}
.links a:hover{background:#e2f5ef;text-decoration:underline}
.links span{color:#405d69;font-weight:400;font-size:.92rem}
footer{border-top:1px solid #c5d9dd;margin:1.6rem 0;padding:1rem 0;overflow-wrap:anywhere}
@media(max-width:420px){main,nav,article{padding:.8rem}td,th{font-size:.83rem}}
""".replace('\n', '')

BRAND = """<a class="brand" href="/"><svg width="28" height="30" viewBox="0 0 38 40" aria-hidden="true">
<path fill="#006D66" d="M19 39C15 35 2 22 2 16.5a17 16.5 0 1 1 34 0C36 23 23 36 19 39Z"/>
<path fill="none" d="M6 17h7l3-7 5 14 3-7h8" stroke="white" stroke-width="2.4"/></svg>HeartAccess</a>"""


def document(meta, path, title, description, body):
    url = ORIGIN + path
    date = meta['snapshot']
    version = date.replace('-', '.')
    citation = f"DSouza, Royce. ({date[:4]}). {title}. In {STUDY} (version {version}, snapshot {meta['version']})."
    schema = {'@context': 'https://schema.org', '@type': 'WebPage', 'name': title,
              'url': url, 'description': description,
              'isBasedOn': {'@type': 'Dataset', 'name': STUDY, 'url': ORIGIN + '/',
                            'version': meta['version'], 'dateModified': date}}
    structured = json.dumps(schema, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · Adult congenital heart care · HeartAccess</title>
<meta name="description" content="{escape(description)}">
<link rel="canonical" href="{url}">
<script type="application/ld+json">{structured}</script><style>{CSS}</style></head>
<body><header><nav>{BRAND}<a href="/methodology">Methodology</a></nav></header>
<main>{body}
<footer id="citation"><h2>Cite this page</h2><p>{escape(citation)} {url}</p>
<p><a href="/data/credits.csv">Source credits</a> · <a href="/data/manifest.json">Data manifest</a> · <a href="/methodology">Methods and limitations</a></p>
<small>ACHA clinic directory · U.S. Census Bureau · <a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a> via Geofabrik · GeoNames</small>
</footer></main></body></html>"""


def value(number, suffix=''):
    return 'N/A' if number is None else f'{number:,}{suffix}'


def card(row, layer, st, anchor):
    title, unit, prefix, basis = {
        'housing': ('2020 Census housing', 'housing units', 'housing/', 'housing'),
        'parcel': ('Residential parcels', 'covered parcel records', '', 'parcels'),
        'grid': ('Grid estimate', 'sampled cells', 'estimates/', 'grid')
    }[layer]
    if not row:
        return f'<article><h2>{title}</h2><p>No qualifying {unit} in this area.</p></article>'
    count = row['sample_cells'] if layer == 'grid' else row['records']
    lines = []
    for label, key, suffix in [('Median drive', 'median_{}_minutes', ' min'),
                               ('Median distance', 'median_{}_miles', ' mi'),
                               ('With a route', '{}_routes', ''),
                               ('Over 60 min', '{}_pct_over_60', '%')]:
        cells = ''.join(f'<td>{value(row.get(key.format(group)), suffix)}</td>'
                        for group in ('clinic', 'accredited'))
        lines.append(f'<tr><th scope="row">{label}</th>{cells}</tr>')
    cautions = []
    if row.get('area_count'):
        cautions.append(f"{value(row['covered_areas'])} of {value(row['area_count'])} ZIP areas represented.")
    if layer == 'grid':
        cautions.append(('Retained alongside parcel observations. ' if row.get('parcel_records') else 'No qualifying parcels. ') + 'Sampled cells have equal weight and do not contribute to state totals.')
        if row.get('few_paired_routes'):
            cautions.append('Fewer than five paired routes.')
        if row.get('low_paired_coverage'):
            cautions.append('Fewer than half the cells have both routes.')
    measure = row.get('median_extra_minutes')
    if measure is not None:
        cautions.append(f'Median extra drive to an accredited center across paired routes is {value(measure)} min.')
    resource = f'zip/{st}.json' if '/' in anchor else 'states.json'
    return f"""<article><h2>{title}</h2><p><strong>{value(count)}</strong> {unit}</p>
<table aria-label="{title} route comparison"><thead><tr><th scope="col">Measure</th>
<th scope="col">Any site</th><th scope="col">Accredited</th></tr></thead>
<tbody>{''.join(lines)}</tbody></table><small>{' '.join(cautions)}</small>
<div class="actions"><a href="/?basis={basis}#{anchor}">View on map</a> ·
<a href="/data/{prefix}{resource}">{title} data (JSON)</a></div></article>"""


def profile(meta, st, state, z, housing, parcels, grid=None, directory=''):
    anchor = st + ('/' + z if z else '')
    path = '/states/' + anchor
    place = next((r['place'] for r in (housing, parcels, grid) if r and r.get('place')), '')
    # Postal labels can describe a city on the other side of a state line.
    title = f'ZIP area {z} · {state}' if z else state
    label = f'<p>Postal area name · {escape(place)}</p>' if place else ''
    description = f'Modeled driving time and distance to adult congenital heart care in {title}.'
    if housing and housing.get('median_accredited_minutes') is not None:
        description += f" Median drive to an accredited center for routed housing units is {value(housing['median_accredited_minutes'])} minutes."
    parent = f' / <a href="/states/{st}">{escape(state)}</a>' if z else ''
    basis = 'housing' if housing or not (parcels or grid) else 'parcels'
    area_note = ('This page covers only the part of the Census ZIP Code Tabulation Area within the state. '
                 'Postal names and boundaries may extend across state lines.' if z else
                 'Statewide calculations include records outside named ZIP areas when present.')
    body = f"""<a href="/states">All states and D.C.</a>{parent}
<p class="tag">Adult congenital heart care · {escape(meta['snapshot'])}</p>
<div class="row"><h1>{escape(title)}</h1><a class="cta" href="/?basis={basis}#{anchor}">Explore on map →</a></div>{label}
<p>Compare modeled drives to any eligible ACHA site and to an individually accredited center.</p>
<div class="pair">{card(housing, 'housing', st, anchor)}{card(parcels, 'parcel', st, anchor) if parcels or not grid else ''}{card(grid, 'grid', st, anchor) if grid else ''}</div>
<h2>How to read these results</h2>
<p>Medians and the share over 60 minutes use only records with a route to that destination.
N/A means unavailable. Travel times assume uncongested roads and describe areas, not individual trips.</p>
<p>Census estimates weight each block by its housing units. Parcel coverage varies by county and assessment year.
{area_note}</p>{directory}"""
    return document(meta, path, title, description, body)


def generate(root, meta, locations):
    """Use the validated map inventory, including areas without qualifying observations."""
    grouped = defaultdict(list)
    for st, z in sorted(locations):
        if not re.fullmatch('[A-Z]{2}', st) or not re.fullmatch('[0-9]{5}', z):
            raise ValueError('Invalid geographic identifier')
        grouped[st].append(z)

    def rows(rel, key):
        return {r[key]: r for r in json.loads((root/'data'/rel).read_text()) if r[key]}

    homes, parcels = rows('housing/states.json', 'state'), rows('states.json', 'state')
    if set(homes) != set(grouped) or set(parcels) != set(grouped):
        raise ValueError('State directory mismatch')
    (root/'states').mkdir(exist_ok=True)
    links = []
    for st in sorted(grouped, key=lambda code: homes[code]['state_name']):
        name = homes[st]['state_name']
        codes = grouped[st]
        links.append(f'<a href="/states/{st}">{escape(name)}<span>{len(codes):,} areas</span></a>')
        h = rows(f'housing/zip/{st}.json', 'zcta')
        p = rows(f'zip/{st}.json', 'zcta')
        g = rows(f'estimates/zip/{st}.json', 'zcta') if meta.get('estimates') else {}
        dest = root/'regions'/st
        dest.mkdir(parents=True, exist_ok=True)
        children = []
        for prefix, bunch in groupby(codes, key=lambda code: code[:3]):
            docs = {}
            for z in bunch:
                row = h.get(z) or p.get(z) or g.get(z) or {}
                place = escape(row.get('place') or '')
                children.append(f'<a href="/states/{st}/{z}">{z}<span>{place}</span></a>')
                docs[z] = profile(meta, st, name, z, h.get(z), p.get(z), g.get(z))
            (dest/f'{prefix}.json').write_text(json.dumps(docs, ensure_ascii=False, separators=(',', ':')))
        directory = (f'<h2>{len(codes):,} ZIP areas in {escape(name)}</h2>'
                     f'<a href="#citation">Skip to citation and sources</a><div class="links">{"".join(children)}</div>')
        (root/'states'/f'{st}.html').write_text(profile(meta, st, name, '', homes[st], parcels[st], directory=directory))
    title = 'States and the District of Columbia'
    description = 'Explore travel time and distance to adult congenital heart care by state and Census ZIP area.'
    body = f"""<p class="tag">HeartAccess geography · {escape(meta['snapshot'])}</p><h1>{title}</h1>
<p>{description} Select a state to compare housing and parcel results or find a ZIP area.</p>
<p><a href="/?basis=housing#US">Explore the national map</a></p><div class="links">{''.join(links)}</div>"""
    (root/'states.html').write_text(document(meta, '/states', title, description, body))
    print('Geographic profiles', len(homes), 'states and D.C. combined,', len(locations), 'state-qualified ZIP areas')
