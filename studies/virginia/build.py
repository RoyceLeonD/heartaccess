"""Render the dated article and its embedded CSVs without a web runtime."""
import base64
import json
import re
from pathlib import Path
from .visuals import e, figures, root

HERE = Path(__file__).resolve().parent
def data(mime,data):
 return 'data:'+mime+';base64,'+base64.b64encode(data).decode()
def html(text):
 t=e(text,quote=False)
 t=re.sub(r'\[([^\]]+)\]\(([^)]+)\)',r'<a href="\2" target="_blank" rel="noopener noreferrer">\1</a>',t)
 t=re.sub(r'\*\*(.*?)\*\*',r'<strong>\1</strong>',t)
 return t
md=(HERE/'article.md').read_text().strip().split('\n\n')
figs=figures()
chart=(HERE/'figures.css').read_text()
css=(HERE/'story.css').read_text()
js=(HERE/'app.js').read_text()
brand='<svg viewBox="0 0 38 40" fill="none" aria-hidden="true"><path fill="#006D66" d="M19 39C15 35 2 22 2 16.5a17 16.5 0 1 1 34 0C36 23 23 36 19 39Z"/><path d="M6 17h7l3-7 5 14 3-7h8" stroke="white" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>'
logo='<a class="logo" href="https://heartaccess.org/">'+brand+'HeartAccess</a>'
ico=data('image/svg+xml',brand.replace('<svg ','<svg xmlns="http://www.w3.org/2000/svg" ').encode())
title=md[0][2:];dek=md[2].strip('*')
meta={'@context':'https://schema.org','@type':'Article','headline':title,'description':dek,'inLanguage':'en-US','author':{'@type':'Organization','name':'HeartAccess','url':'https://heartaccess.org/'},'about':['Virginia','Adult congenital heart disease','Geographic access to health care']}
heading=title
summary='''<section class="range" aria-label="One-way drive in minutes">
<div class="caption">Estimated one-way drive, minutes</div>
<div class="legend"><span>Range</span><span>Median</span></div>
<div class="row"><b>Rural</b><strong>99 min</strong></div>
<div class="linechart" role="img" aria-label="Rural, 70 to 125 minutes, median 99"><i style="left:54.1667%;width:42.2949%"></i><b style="left:76.359%"></b></div>
<div class="bounds"><span>70–125 min</span><span>544 blocks</span></div>
<div class="row"><b>Urban</b><strong>6 min</strong></div>
<div class="linechart" role="img" aria-label="Urban, 1 to 18 minutes, median 6"><i style="left:0.7564%;width:13.1923%"></i><b style="left:4.628%"></b></div>
<div class="bounds"><span>1–18 min</span><span>1,089 blocks</span></div>
<div class="axis"><span>0</span><span>30</span><span>60</span><span>90</span><span>120</span></div>
<p>Times to the nearest listed clinic by road, rounded to the nearest minute. Medians are weighted by housing units. The ranges exclude 217 blocks without travel estimates.</p>
<a href="#drive">Compare the 10 study areas ↓</a></section>'''
offline_header=f'''<header><div class="bar">{logo}<nav aria-label="HeartAccess"><a href="#methods">Methods</a><a href="#data">Get the data</a><a class="atlas" href="https://heartaccess.org/">Open atlas ↗</a></nav></div></header>'''
s=f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} | HeartAccess</title><meta name="description" content="{e(dek)}"><meta name="theme-color" content="#006c65">
<meta property="og:title" content="{e(title)}"><meta property="og:type" content="article"><meta property="og:description" content="{e(dek)}"><meta property="og:site_name" content="HeartAccess"><link rel="icon" href="{ico}">
<script type="application/ld+json">{json.dumps(meta,ensure_ascii=False)}</script><style>{chart}{css}</style></head>
<body id="top"><a class="skip" href="#story">Skip to the article</a>
{offline_header}
<main><div class="cover"><div class="hero"><div><div class="eyebrow">Cross-sectional analysis &nbsp; / &nbsp; Virginia</div>
<h1>{heading}</h1><p class="dek">{dek}</p>
<div class="by"><b>HeartAccess</b><span>·</span><time datetime="2026-12-27">December 27, 2026</time><span>·</span><span>7 min read</span></div></div>{summary}</div></div>
<nav class="below" aria-label="Article sections"><a href="#story">Findings</a><a href="#drive">Drive times</a><a href="#unmeasured">Coverage</a><a href="#monterey">Monterey</a><a href="#words">Search terms</a><a href="#care">Follow-up</a><a href="#transport">Transportation</a><a href="#methods">Methods</a></nav>
<article id="story">'''
ids=iter(['drive','unmeasured','monterey','words','care','transport','implications','methods'])
for p in md[3:]:
 if p.startswith('[figure:'):
  k=p[8:-1]
  s+=figs[k]
 elif p.startswith('## '):
  id=next(ids)
  if id=='methods':s+='<section class="method">'
  s+='<h2 id="'+id+'">'+html(p[3:])+'</h2>'
 elif p.startswith('> '):s+='<blockquote>'+html(p[2:])+'</blockquote>'
 else:s+='<p>'+html(p)+'</p>'
 s+='\n'
s+='<div class="tools" id="data" aria-label="Download the data">'
for f,lab in [('population','Coverage CSV'),('origins','Travel CSV'),('maps','Search results CSV'),('groups','Group medians CSV')]:
 b=(root/(f+'.csv')).read_bytes()
 s+='<a download="HeartAccess-'+f+'.csv" href="'+data('text/csv;charset=UTF-8',b)+'">'+lab+' ↓</a>'
s+='''<button type="button" onclick="window.print()">Print article</button></div></section></article>
</main><footer class="end">'''+logo+'''<a href="https://heartaccess.org/methodology.html">Atlas methodology</a><a href="https://github.com/RoyceLeonD/heartaccess">GitHub ↗</a><a href="#top">Back to top ↑</a></footer>
<script>'''+js+'''</script></body></html>'''
if __name__ == "__main__":
    print(s, end="")
