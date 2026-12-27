"""Build the methods page and one self-contained archive from published inputs only."""
from collections import Counter
from html import escape
import hashlib
import json
import os
import subprocess
import re
import zipfile

from datasets.lookups.repository import ROOT, SITE, table
from datasets.lookups.navigation import header
from datasets.lookups.feed import DISCOVERY
from services.validation.files import check

ARCHIVE = 'HeartAccess-data.zip'
PUBLIC_TABLES = (
    'national.csv', 'states.csv', 'counties.csv', 'zip_areas.csv', 'clinics.csv',
    'housing/national.csv', 'housing/states.csv', 'housing/zip_areas.csv', 'housing/sources.csv',
    'changes.csv', 'county_coverage.csv', 'coverage.json', 'credits.csv', 'selection.csv',
    'sources.csv', 'validation.csv', 'road_extracts.csv', 'openaddresses_parcel_catalog.csv',
    'OpenAddresses-LICENSE.txt', 'Basesheet-LICENSE.txt', 'manifest.json',
)


def road_speeds():
    # Render the same table that the extractor uses for this study's road profile.
    source = (ROOT/'datasets/roads/extract.cpp').read_text().split('speed_table=', 1)[1].split(';', 1)[0]
    values = dict(re.findall(r'\{"([a-z_]+)",(\d+)\}', source))
    check(len(values) == 14, 'Review speed defaults in the methodology')
    return ''.join(f'<tr><th scope="row">{k.replace("_", " ").capitalize()}</th>'
                   f'<td>{v}</td><td>{values.get(k+"_link","—")}</td></tr>'
                   for k, v in values.items() if not k.endswith('_link'))


def grid_notes(meta):
    if not meta.get('estimates'):
        return '<p>This snapshot contains no grid layer.</p>'
    g = meta['estimates']
    return f"""<h3>ZIP grid estimates</h3>
    <p>The parcel map uses the grid for {g['state_zip_gaps']:,} state and ZIP combinations without qualifying parcels. A parcel with a failed route still counts as a parcel. Where coverage expands, the map shows parcels first and keeps the original grid available separately. Grid cells never enter housing, state or national totals.</p>
    <p>Project block points with housing to EPSG 6933 and divide each coordinate by 1,000 meters, rounding down. In each occupied cell within the state and ZIP area, take the block point nearest the cell center, breaking ties by block ID. Choose before checking routes. Each selected cell contributes one vote, regardless of the number of homes.</p>
    <p>Of {g['sample_cells']:,} sampled cells, {g['accredited_routes']:,} had both drives. We flag areas with one to four paired drives and areas with positive paired coverage below half. Both cautions can apply. In <a href="./?basis=parcels#TX/77833">Brenham, TX 77833</a>, 352 cells represent 820 block points. Only 202 cells have both drives. <a href="./data/estimates/method.json">Grid settings and counts</a></p>"""


def methods(root, meta, version):
    data = root/'data'
    clinics = table(data/'clinics.csv')
    positions = Counter(r['position_source'] for r in clinics if r['analysis_eligible']=='True')
    check(set(positions)=={'directory','provider','census','campus'}, 'Review position sources')
    values = dict(snapshot=meta['snapshot'], version=version, lookup=meta['version'],
                  sites=meta['sites'], accredited=meta['accredited'], listed=len(clinics),
                  units=meta['housing']['housing_units'], blocks=meta['housing']['blocks'],
                  sources=meta['sources'], parcels=meta['records'], building=meta['building_screen'],
                  counties=meta['counties_with_records'], countyTotal=meta['counties_available'],
                  roadCount=len(table(data/'road_extracts.csv')),
                  positions=(f"{positions['directory']} used directory coordinates, "
                             f"{positions['census']} used Census matches, {positions['provider']} used "
                             f"provider locations and {positions['campus']} used a campus location"),
                  paired=int(table(data/'housing/national.csv')[0]['accredited_routes']),
                  parcelPairs=int(table(data/'national.csv')[0]['accredited_routes']))
    body = (ROOT/'site/methodology.html').read_text()
    for name, value in values.items():
        body = body.replace('@@'+name+'@@', escape(f'{value:,}' if isinstance(value,int) else value))
    body = body.replace('@@speeds@@', road_speeds()).replace('@@grid@@', grid_notes(meta))
    check('@@' not in body, 'Missing methodology value')
    (root/'methodology.html').write_text(body)


def initial_view(root, markup, national):
    """Give readers the default housing results even if the interactive layer never loads."""
    summary = f"""<div class="eyebrow">National housing summary</div>
    <strong>Median drive</strong><p>{national['accredited_routes']:,} of {national['records']:,} housing units with both routes</p>
    <div class="stats"><div class="stat"><div class="label">Any ACHA site</div>
    <div class="value">{national['median_clinic_minutes']:.1f} min</div></div>
    <div class="stat center"><div class="label">Accredited center</div>
    <div class="value">{national['median_accredited_minutes']:.1f} min</div></div></div>
    <div class="extra"><strong>+{national['median_extra_minutes']:.1f} min</strong><p>Median extra time for accreditation</p></div>
    <p><a href="/states">View all state and ZIP profiles</a></p>"""
    rows = json.loads((root/'data/housing/states.json').read_text())
    def minutes(value):
        return 'Unavailable' if value is None else f'{value:.1f}'
    body = ''.join(
        f'<tr><td><a href="/states/{row["state"]}">{escape(row["state_name"])}</a></td>'
        f'<td>{row["records"]:,}</td><td>{row["accredited_routes"]:,}</td>'
        f'<td>{minutes(row["median_clinic_minutes"])}</td><td>{minutes(row["median_accredited_minutes"])}</td></tr>'
        for row in sorted(rows, key=lambda row: -row["records"]))
    columns = ('State','Housing units','Both routes','Any site · min','Accredited · min')
    head = ''.join(f'<th scope="col">{title}</th>' for title in columns)
    return (markup.replace('id="details" aria-live="polite"></aside>', f'id="details" aria-live="polite">{summary}</aside>')
            .replace('<thead id="thead"></thead><tbody id="tbody"></tbody>',
                     f'<thead id="thead"><tr>{head}</tr></thead><tbody id="tbody">{body}</tbody>'))


def optimize(root, meta):
    """Publish a readable default view and cache only public release files."""
    extra=('unpack.js','webmcp.js','research.js')
    for name in extra:
        (root/name).write_bytes((ROOT/'site'/name).read_bytes())
    national=json.loads((root/'data/housing/national.json').read_text())[0]
    coverage=100*national['covered_areas']/national['area_count']
    release=hashlib.sha256((root/'data/manifest.json').read_bytes()).hexdigest()[:16]
    page=root/'index.html'
    markup=page.read_text().replace('<html lang="en">',f'<html lang="en" data-release="{release}">')
    markup=markup.replace('Opening the adult congenital heart care atlas…',
        f"{national['records']:,} housing units across {national['covered_areas']:,} ZIP areas in 50 states and D.C.")
    markup=markup.replace('<p id="basisHelp"></p>',f'<p id="basisHelp"><strong>{coverage:.1f}% of ZIP areas represented.</strong> Each Census block’s drive is weighted by its 2020 housing count. Compare states on the same basis.</p>')
    markup=initial_view(root,markup,national)
    base='https://heartaccess.org/'
    schema={'@context':'https://schema.org','@type':'Dataset','name':'HeartAccess',
        'url':base,'version':meta['version'],'dateModified':meta['snapshot'],
        'description':'Modeled drive times and distances to adult congenital heart care in the United States by state and ZIP area.',
        'measurementTechnique':base+'methodology',
        'distribution':[{'@type':'DataDownload','encodingFormat':'text/csv','contentUrl':base+'data/'+name}
                        for name in ('housing/national.csv','housing/states.csv','housing/zip_areas.csv','states.csv','zip_areas.csv')]}
    site = {'@context':'https://schema.org', '@type':'WebSite', 'url':base, 'name':'HeartAccess',
            'publisher':{'@type':'Organization','name':'HeartAccess','url':base},
            'hasPart':[{'@type':'Blog','url':base+'blog','name':'HeartAccess research'},
                       {'@type':'WebPage','url':base+'methodology','name':'Methodology'}]}
    markup=markup.replace('</head>','<script type="application/ld+json">'+json.dumps(site)+'</script></head>')
    page.write_text(markup.replace('</head>','<script type="application/ld+json">'+json.dumps(schema).replace('<',r'\u003c')+'</script></head>'))
    (root/'_headers').write_text("""/assets/*
  Cache-Control: public, max-age=31536000, immutable
/regions/*
  X-Robots-Tag: noindex
/shapes/*
  Cache-Control: public, max-age=86400
/data/*
  Cache-Control: public, max-age=900
""")
    # The manifest is fetched with cache:no-cache. Changing it keys all new requests.
    if os.environ.get('HEARTACCESS_ESBUILD'):
        files=[str(root/name) for name in (*SITE,*extra) if name.endswith(('.js','.css'))]
        subprocess.run([os.environ['HEARTACCESS_ESBUILD'],*files,'--minify','--target=es2022',
                        '--allow-overwrite','--outdir='+str(root)],check=True)


def version_interface(root):
    """Keep each page's CSS and complete ES module graph on one build."""
    resources = {name:(root/name).read_bytes() for name in (*SITE,"unpack.js","webmcp.js","research.js") if name.endswith(('.js','.css'))}
    identity = hashlib.sha256()
    for name,content in sorted(resources.items()):
        identity.update(name.encode() + b'\0' + hashlib.sha256(content).digest())
    prefix = 'assets/' + identity.hexdigest()[:16]
    (root/prefix).mkdir(parents=True)
    # Relative ES imports resolve inside this directory. Preserve the original
    # paths too, so a previously cached document can still request its assets.
    for name,content in resources.items():
        (root/prefix/name).write_bytes(content)
    for page in (root/'index.html',root/'methodology.html'):
        markup = page.read_text()
        # Inline only the styles needed for the first view. Fetch modal styling without
        # holding up the map, and keep it available to readers with scripting disabled.
        markup = markup.replace('</head>', DISCOVERY+'</head>')
        for name, content in resources.items():
            if name.endswith('.css'):
                tag = f'<link rel="stylesheet" href="./{name}">'
                if page.name == 'index.html' and name in ('reader.css', 'journey.css'):
                    replacement = (f'<link rel="stylesheet" href="./{name}" media="print" onload="this.media=\'all\'">'
                                   f'<noscript>{tag}</noscript>')
                else:
                    replacement = f'<style>{content.decode()}</style>'
                markup = markup.replace(tag, replacement)
            markup = markup.replace(f'"./{name}"', f'"./{prefix}/{name}"')
        if page.name == 'index.html':
            check(f'./{prefix}/app.js' in markup, 'Unversioned atlas interface')
        page.write_text(markup)
    print('Web assets',prefix)


def publish(root, meta, version):
    methods(root, meta, version)
    for name in ('index', 'methodology'):
        page = root/(name+'.html')
        content = page.read_text()
        check(content.count('<!-- site-header -->') == 1, 'Missing site header in '+name)
        page.write_text(content.replace('<!-- site-header -->', header(name)))
    optimize(root, meta)
    version_interface(root)
    names = list(PUBLIC_TABLES)
    if meta.get('estimates'):
        names.extend(['estimates/zip_areas.csv','estimates/method.json'])
    entries = {name:(root/'data'/name).read_bytes() for name in names}
    # The map manifest is an index of web feeds. Give it a distinct name offline.
    entries['map-manifest.json'] = entries.pop('manifest.json')
    entries['release.json'] = (ROOT/'releases'/version/'manifest.json').read_bytes()
    entries['README.txt'] = (ROOT/'site/data-guide.txt').read_text().replace('@@version@@',version).encode()
    entries['SHA256SUMS'] = ''.join(f'{hashlib.sha256(value).hexdigest()}  {name}\n'
                                  for name,value in sorted(entries.items())).encode()
    path = root/ARCHIVE
    with zipfile.ZipFile(path,'w') as archive:
        for name,value in sorted(entries.items()):
            info = zipfile.ZipInfo(name)
            info.external_attr = 0o100644 << 16
            archive.writestr(info,value,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    with zipfile.ZipFile(path) as archive:
        check(archive.testzip() is None and set(archive.namelist()) == set(entries), path)
    print('Data archive', version, len(entries), 'files', path.stat().st_size, 'bytes')

