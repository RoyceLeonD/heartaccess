"""Shared, server-rendered navigation. Only the atlas has live dialog controls."""
from functools import cache

from datasets.lookups.repository import ROOT
from datasets.lookups.feed import DISCOVERY

TEMPLATE = (ROOT/'site/header.html').read_text()
# Static profiles include the header styling in the initial response.
INLINE = '<style>' + (ROOT/'site/header.css').read_text() + '</style>' + DISCOVERY


@cache
def header(page):
    active = {'index': '/', 'states': '/', 'methodology': '/methodology',
              'blog': '/blog', 'article': '/blog'}.get(page)
    if page == 'index':
        cite = '<button class="siteCite" id="cite" aria-haspopup="dialog">Cite</button>'
        exports = '<button class="siteExports" id="export" aria-haspopup="dialog">Exports</button>'
    else:
        citation = '#citation' if page in ('article', 'states') else '/?panel=cite'
        download = '#data' if page == 'article' else '/?panel=files'
        cite = f'<a class="siteCite" href="{citation}">Cite</a>'
        exports = f'<a class="siteExports" href="{download}">Exports</a>'
    markup = TEMPLATE.format(cite=cite, exports=exports)
    if active:
        current = 'location' if page in ('article', 'states') else 'page'
        link = f'class="siteSection" href="{active}"'
        markup = markup.replace(link, f'{link} aria-current="{current}"')
    return markup
