"""Publish a fixed edition using an explicit inventory. Never scan the reporting directory."""
import json
import zipfile
from datasets.lookups.navigation import INLINE, header
from datasets.lookups.feed import FEED
from . import build as edition
from .visuals import e, read, titles, tabs, pane

HERE = edition.HERE
BASE = "https://heartaccess.org/"
POST = "blog/virginia-heart-care"
URL = BASE + POST
FILES = URL + "/"
REPO = "https://github.com/RoyceLeonD/heartaccess/tree/main/studies/virginia"
OFFLINE = "HeartAccess-Virginia-Rural-Urban-Travel-Times.html"
DATE = "2026-12-27"
TABLES = ("groups", "areas", "population", "census-counts", "census_h2", "origins",
          "maps", "search_context", "sensitivity", "scenarios")
CHARTS = {
    "travel": ("03-destinations", "origins",
               "Median drives to listed and individually accredited sites, with housing coverage in ten Virginia ZIP areas."),
    "coverage": ("01-people", "population",
                 "Routes were missing for 40.00% of rural housing units and 0.29% of urban units in the sample."),
    "count": ("02-monterey", "origins",
              "In Monterey, 247 of 974 housing units contributed to the estimated 89-minute median."),
    "search": ("04-richmond-search", "maps",
               "In Richmond, a specialty query returned a directory street address in third place. A general query did not."),
}
KIT = (OFFLINE, "HeartAccess-Virginia-Reporting.ipynb", "HeartAccess-Virginia-Urban-Rural.ipynb",
       "HeartAccess-Virginia-Research.pdf", "scenarios.html", "RESEARCH.md", "README.md")
PUBLIC = tuple("data/"+name+".csv" for name in TABLES) + tuple(
    f"art/{name}.{ext}" for name,_,_ in CHARTS.values() for ext in ("png","svg"))


def bounds_svg():
    """Accessible static counterpart to the interactive rank assumptions."""
    groups = {r['group']:r for r in read('groups')}
    result = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 860 440" role="img" aria-labelledby="title desc">',
              '<title id="title">How far can the rural median move?</title>',
              '<desc id="desc">Median one-way minutes to a listed clinic. Across three scenarios, the urban median rounds to six minutes.</desc>',
              '<rect width="860" height="440" fill="#fcfbf6"/>',
              '<g fill="#143849" font-family="system-ui,sans-serif" font-size="18">',
              '<text x="36" y="40" fill="#006c65" font-size="15" font-weight="700">HEARTACCESS    /    VIRGINIA</text>',
              '<text x="36" y="88" font-family="Georgia,serif" font-size="34">How far can the rural median move?</text>',
              '<text x="36" y="121">Median minutes to a listed clinic in ten ZIP areas, weighted by housing units</text>']
    for n,(label,field) in enumerate([('Missing first','clinic_lower_minutes'),('Routed only','median_clinic_minutes'),('Missing last','clinic_upper_minutes')]):
        y = 158 + 78*n
        result.append(f'<text x="36" y="{y+28}">{label}</text>')
        for group,color in [('Rural','#006c65'),('Urban','#a34022')]:
            m = float(groups[group][field])
            result.append(f'<text x="207" y="{y+15}">{group}</text><rect x="278" y="{y}" width="{m*4:.2f}" height="16" fill="{color}"/><text x="{292+m*4:.2f}" y="{y+15}">{m:.1f}</text>')
            y += 26
    result.append('<text x="36" y="409" font-size="15">Missing drives rank below or above all routed drives in each group. Atlas snapshot Dec. 23, 2026.</text></g></svg>')
    return '\n'.join(result)


def bounds():
    """Use pooled endpoints. Never interpolate a median between the two extremes."""
    rows = {r['group']:r for r in read('groups')}
    scenarios = [
        ('optimistic','Shortest','clinic_lower_minutes','Rank all missing drives below the shortest modeled drive in each group.'),
        ('routed','Routed only','median_clinic_minutes','Count only housing units with both travel times.'),
        ('pessimistic','Longest','clinic_upper_minutes','Rank all missing drives above the longest modeled drive in each group.'),
    ]
    def gap(key):
        return float(rows['Rural'][key]) - float(rows['Urban'][key])
    panels = []
    for key,label,field,note in scenarios:
        bars = ''
        for group in ('Rural','Urban'):
            minutes = float(rows[group][field])
            bars += f'''<div class="ha-band"><div><b>{group}</b><strong>{minutes:.1f} min</strong></div>
              <div class="ha-track"><div style="width:{minutes/120:.4%}"></div></div></div>'''
        change = gap(field) - gap('median_clinic_minutes')
        result = 'Baseline for comparison.' if not change else f'{abs(change):.1f} minutes {"wider" if change>0 else "narrower"} than the routed gap.'
        panels.append(pane('limits', key, f'{note}{bars}<b>Gap of {gap(field):.1f} minutes.</b> {result}', key=='routed'))
    controls = tabs('limits', [(key,label) for key,label,_,_ in scenarios], selected=1)
    return f'''<figure class="ha-chart bounds-plot" id="limits" aria-label="Sensitivity to missing drive times">
      <h3>How much could the median change?</h3>Where would the missing drives fall?
      {controls}<div aria-live="polite">{''.join(panels)}</div>
      <figcaption class="ha-caption">Median minutes to a listed clinic, weighted by housing units. Both scales run from 0 to 120 minutes. The extremes show how far the median could move. Gaps use unrounded estimates. <a href="{FILES}art/05-bounds.svg">Chart (SVG)</a> · <a href="{FILES}data/groups.csv">See the bounds (CSV)</a></figcaption></figure>'''


def page(title, path, description, body, extra=''):
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)} | HeartAccess</title>
    <meta name="description" content="{e(description)}"><link rel="canonical" href="{BASE}{path}">
    <link rel="icon" href="{edition.ico}"><style>{edition.css}{STYLE}</style>{extra}{INLINE}</head>
    <body>{header(path)}<main class="paper">{body}</main>
    <footer class="end">{edition.logo}<a href="/methodology">Methodology</a>
    <a href="/privacy">Privacy</a><a href="{REPO}">Research on GitHub ↗</a></footer></body></html>'''


STYLE = """
.paper{width:min(89%,790px);margin:clamp(32px,6vw,82px) auto 80px}
.paper h1{font:normal clamp(40px,6vw,66px)/1.08 Georgia;letter-spacing:-.043em;margin:12px 0 27px}
.paper h2{font:normal clamp(28px,4vw,39px)/1.14 Georgia;margin:38px 0 14px;letter-spacing:-.032em}
.paper p{margin:0 0 20px}.paper h2 a{color:var(--ink);text-decoration:none}.paper h2 a:hover{color:var(--teal)}
.paper .lead{font:18px/1.6 var(--font);color:var(--muted)}
.paper .issue{margin-top:46px;padding-top:22px;border-top:2px solid var(--teal)}
.feed a{display:inline-flex;align-items:center;gap:7px}.feed input{width:100%;padding:10px;font:16px var(--font)}
.feed [hidden]{display:none}.feed [role=status]{color:var(--teal)}
.issue h2{margin-top:15px}.issue .tools{margin-bottom:32px}
.paper img,.exports img{display:block;width:100%;height:auto}
.exports{display:flex;align-items:center;gap:16px;flex-wrap:wrap;margin-top:14px;font:600 13px var(--font)}
.exports details{flex-basis:100%;font-weight:400}.exports summary{cursor:pointer;color:var(--teal)}
.exports img{margin:16px 0}.bounds-plot .ha-band:first-of-type .ha-track div{background:var(--teal)}
.bounds-plot .ha-tabs{flex-wrap:wrap}.bounds-plot .ha-band strong{color:var(--ink)}
.end{font-size:14px}#citation{overflow-wrap:anywhere}
@media(max-width:600px){.paper{font-size:18px}.exports{gap:11px}}
"""


def publish(root):
    if edition.s.encode() != (HERE/OFFLINE).read_bytes():
        raise ValueError("The offline article and its source differ. Rebuild with python3 -m studies.virginia.build")
    out = root/POST
    out.mkdir(parents=True)
    for path in PUBLIC:
        target = out/path
        target.parent.mkdir(exist_ok=True)
        target.write_bytes((HERE/path).read_bytes())
    chart = 'art/05-bounds.svg'
    (out/chart).write_text(bounds_svg())
    with zipfile.ZipFile(out/'study.zip','w') as archive:
        archive.writestr(zipfile.ZipInfo(chart), (out/chart).read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
        for path in (*KIT,*PUBLIC):
            archive.writestr(zipfile.ZipInfo(path), (HERE/path).read_bytes(), compress_type=zipfile.ZIP_DEFLATED)

    post = edition.s.replace(edition.offline_header, header("article"))
    post = post.replace('<div class="tools" id="data"', f'<p id="citation"><strong>Cite this article.</strong> HeartAccess. {edition.title}. December 27, 2026. <a href="{URL}">{URL}</a></p><div class="tools" id="data"')
    markdown = (HERE/'article.md').read_text()
    images, figures = [], []
    for key,(art,table,caption) in CHARTS.items():
        png = FILES+'art/'+art+'.png'
        svg = FILES+'art/'+art+'.svg'
        csv = FILES+'data/'+table+'.csv'
        anchor = URL+'#va-'+key
        images.append({"@type":"ImageObject","contentUrl":png,"encodingFormat":"image/png","caption":caption})
        figures.append(dict(name=titles[key],url=anchor,caption=caption,png=png,svg=svg,data=csv))
        links = f'''<figcaption class="exports"><a href="{csv}">Data (CSV)</a><a href="{svg}">Vector (SVG)</a>
        <a href="{png}">Image (PNG)</a><details><summary>View the printable chart</summary>
        <img loading="lazy" width="2400" height="1530" src="/{POST}/art/{art}.png" alt="{e(caption)}">{e(caption)}</details></figcaption>'''
        fig = edition.figs[key]
        post = post.replace(fig,fig.replace('</figure>',links+'</figure>'))
        markdown = markdown.replace('[figure:'+key+']',f'![{caption}]({png})\n\n{caption} [Interactive chart]({anchor}) · [SVG]({svg}) · [CSV]({csv})')
    markdown = markdown.replace('**Sensitivity analysis.**', f'![Median bounds for the ten Virginia areas]({FILES}{chart})\n\n[Compare the assumptions]({URL}#limits) · [CSV]({FILES}data/groups.csv)\n\n**Sensitivity analysis.**')
    figures.append(dict(svg=FILES+chart,name='Median sensitivity to missing routes',url=URL+'#limits',data=FILES+'data/groups.csv',
                        caption='Ranking missing rural trips first or last yields median bounds of 89.4 to 112.3 minutes.'))
    (out/'figures.json').write_text(json.dumps(figures,indent=2,ensure_ascii=False)+'\n')
    download = FILES+'study.zip'
    md_url = FILES+'article.md'
    markdown += f'\n## Downloads and citation\n\n[Study archive with notebooks]({download}) · [Figures and data]({FILES}figures.json) · [Methods and code]({REPO})\n\nHeartAccess. {edition.title}. December 27, 2026. Atlas snapshot December 23, 2026. [Original article]({URL}).\n'
    (out/'article.md').write_text(markdown)
    dataset = {"@type":"Dataset","name":"Virginia travel times and route coverage, ten selected ZIP areas",
               "description":"Housing-weighted estimates from the December 23, 2026 atlas. Maps observations and hypothetical search scenarios are distinct from modeled travel.",
               "url":URL+'#data',"version":"2026.12.23","creator":edition.meta["author"],
               "distribution":[{"@type":"DataDownload","contentUrl":FILES+'data/'+t+'.csv',"encodingFormat":"text/csv","name":t} for t in TABLES]}
    schema = dict(edition.meta,url=URL,mainEntityOfPage=URL,datePublished=DATE,dateModified=DATE,
                  image=images,publisher=edition.meta['author'],hasPart=dataset,articleSection='Health care access')
    post = post.replace(json.dumps(edition.meta,ensure_ascii=False),json.dumps(schema,ensure_ascii=False))
    post = post.replace('<script>'+edition.js+'</script>', '<script type="module">'+edition.js+'</script>')
    post = post.replace('</head>', f'''<link rel="canonical" href="{URL}">
        <link rel="alternate" type="text/markdown" href="{md_url}">
        <link rel="describedby" type="application/json" href="{FILES}figures.json">
        <meta name="robots" content="index,follow,max-image-preview:large">
        <meta property="og:url" content="{URL}"><meta property="og:image" content="{images[0]['contentUrl']}">
        <meta property="og:image:alt" content="{images[0]['caption']}"><meta name="twitter:card" content="summary_large_image">
        <style>{STYLE}</style>{INLINE}</head>''')
    post = post.replace('<p><strong>Sensitivity analysis.',bounds()+'<p><strong>Sensitivity analysis.')
    for name in ('population','origins','maps','groups'):
        post = post.replace(edition.data('text/csv;charset=UTF-8',(HERE/'data'/f'{name}.csv').read_bytes()),FILES+'data/'+name+'.csv')
    post = post.replace('<button type="button" onclick="window.print()',f'''<a href="{download}" download>Study and notebooks (ZIP)</a>
        <a href="{md_url}">Markdown</a><a href="{FILES}figures.json">Figures (JSON)</a>
        <a href="{REPO}">Study on GitHub ↗</a><button type="button" onclick="window.print()''')
    post = post.replace('href="https://heartaccess.org/methodology.html"', 'href="/blog">Research blog</a><a href="/privacy">Privacy</a><a href="/methodology"')
    (root/(POST+'.html')).write_text(post)
    feed_schema = {"@context":"https://schema.org","@type":"Blog","name":"HeartAccess research",
                   "url":BASE+"blog","inLanguage":"en-US","publisher":edition.meta["author"],
                   "blogPost":[{"@type":"BlogPosting","headline":edition.title,"url":URL,
                                "datePublished":DATE,"image":images[0],"author":edition.meta["author"]}]}
    blog = f''' <div class="eyebrow">HeartAccess &nbsp; / &nbsp; Research blog</div><h1>Access to heart care</h1>
      <p class="lead">Reporting on the distance between finding a specialist and getting to an appointment.</p>
      <div class="tools feed"><a id="rss" href="{FEED}" type="application/rss+xml"><svg aria-hidden="true" width="16" height="16" viewBox="0 0 20 20" fill="none"><circle cx="4" cy="16" r="2" fill="currentColor"/><path d="M2 9a9 9 0 0 1 9 9M2 3a15 15 0 0 1 15 15" stroke="currentColor" stroke-width="2.5"/></svg>RSS feed</a>
      <button type="button" id="copy-feed" hidden>Copy RSS link</button><span id="feed-status" role="status"></span>
      <input id="feed-url" aria-label="RSS feed URL" readonly hidden></div>
      <section class="issue"><div class="eyebrow">Virginia &nbsp; / &nbsp; December 27, 2026</div>
      <h2><a href="/{POST}">{edition.title}</a></h2><p>{edition.dek}</p>
      <div class="tools"><a href="/{POST}">Read the study →</a><a href="{md_url}">Markdown</a><a href="{download}">Study ZIP</a></div>
      <a href="/{POST}#drive"><img src="/{POST}/art/{CHARTS['travel'][0]}.svg" decoding="async" alt="{images[0]['caption']}" width="2400" height="1530"></a></section>'''
    (root/'blog.html').write_text(page('Research blog','blog','HeartAccess studies on geographic access to specialty care.',blog,
        f'<script type="application/ld+json">{json.dumps(feed_schema)}</script><script type="module" src="/feed.js"></script>'))
    privacy = '<div class="eyebrow">Effective December 27, 2026</div><h1>Privacy policy</h1>' + (HERE.parents[1]/'site/privacy-content.html').read_text()
    (root/'privacy.html').write_text(page('Privacy policy','privacy','How HeartAccess handles location searches, research data and feedback.',privacy))
    with (root/'_headers').open('a') as headers:
        headers.write(f'/{POST}/article.md\n  Content-Type: text/markdown; charset=utf-8\n  Link: <{URL}>; rel="canonical"\n/{POST}/study.zip\n  Content-Disposition: attachment; filename="HeartAccess-Virginia-study.zip"\n')
    return dict(title=edition.title,description=edition.dek,url=URL,published=DATE,atlas_snapshot='2026-12-23',markdown=md_url,
                download=download,repository=REPO,figures=FILES+'figures.json',
                images=[f[k] for f in figures for k in ('png','svg') if k in f],tables=[d['contentUrl'] for d in dataset['distribution']])
