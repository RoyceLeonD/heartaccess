"""RSS and machine-readable links shared by all public pages."""
from datetime import datetime, timezone
from email.utils import format_datetime
from xml.etree import ElementTree as ET

BASE = 'https://heartaccess.org/'
FEED = BASE + 'blog/feed.xml'
DISCOVERY = (f'<link rel="alternate" type="application/rss+xml" title="HeartAccess research" href="{FEED}">'
             '<link rel="describedby" type="text/plain" href="/llms.txt">'
             '<link rel="describedby" type="application/json" href="/ai-catalog.json">')


def write_feed(root, articles):
    rss = ET.Element('rss', version='2.0', attrib={'xmlns:atom': 'http://www.w3.org/2005/Atom'})
    channel = ET.SubElement(rss, 'channel')
    ET.SubElement(channel, 'title').text = 'HeartAccess research'
    ET.SubElement(channel, 'link').text = BASE + 'blog'
    ET.SubElement(channel, 'description').text = 'Public research and reporting on access to specialty heart care.'
    ET.SubElement(channel, 'language').text = 'en-US'
    ET.SubElement(channel, 'atom:link', href=FEED, rel='self', type='application/rss+xml')
    for entry in sorted(articles, key=lambda item: item['published'], reverse=True):
        item = ET.SubElement(channel, 'item')
        ET.SubElement(item, 'title').text = entry['title']
        ET.SubElement(item, 'link').text = entry['url']
        ET.SubElement(item, 'guid', isPermaLink='true').text = entry['url']
        date = datetime.fromisoformat(entry['published']+'T00:00:00-05:00')
        ET.SubElement(item, 'pubDate').text = format_datetime(date.astimezone(timezone.utc), usegmt=True)
        ET.SubElement(item, 'description').text = entry['description']
        ET.SubElement(item, 'atom:link', rel='alternate', type='text/markdown', href=entry['markdown'])
    path = root/'blog/feed.xml'
    ET.ElementTree(rss).write(path, encoding='utf-8', xml_declaration=True)
    if len(ET.parse(path).findall('channel/item')) != len(articles):
        raise ValueError('Feed and article inventory disagree')
    with (root/'_headers').open('a') as headers:
        headers.write('/blog/feed.xml\n  Content-Type: application/rss+xml; charset=utf-8\n  Cache-Control: public, max-age=900\n')
