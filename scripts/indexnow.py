"""Notify IndexNow only about the published study and its affected entry points."""
import argparse
import csv
import json
from pathlib import Path
import re
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
HOST = "heartaccess.org"
BASE = "https://" + HOST + "/"
KEY = (ROOT/'site/indexnow.txt').read_text().strip()


def payload():
    if not re.fullmatch('[a-f0-9]{32}', KEY):
        raise ValueError('Invalid ownership key')
    paths = ['', 'blog', 'blog/virginia-heart-care', 'methodology', 'privacy', 'states', 'states/VA']
    with (ROOT/'studies/virginia/data/areas.csv').open() as stream:
        for row in csv.DictReader(stream):
            if not re.fullmatch('[0-9]{5}', row['zcta']):
                raise ValueError('Invalid study geography')
            paths.append('states/VA/' + row['zcta'])
    return dict(host=HOST, key=KEY, keyLocation=BASE+KEY+'.txt', urlList=[BASE+p for p in paths])


def fetch(url, data=None):
    headers = {'User-Agent':'HeartAccess-Publisher/1.0 (+https://github.com/RoyceLeonD/heartaccess)'}
    if data is not None:
        headers['Content-Type'] = 'application/json; charset=utf-8'
    try:
        return urlopen(Request(url, headers=headers, data=data), timeout=30)
    except HTTPError as error:
        print('HTTP', error.code, 'for', url, 'CF-Ray', error.headers.get('CF-Ray', 'unavailable'))
        raise


def submit(body):
    with fetch(body['keyLocation']) as response:
        if response.read(1024).decode().strip() != KEY:
            raise ValueError('The published key is missing')
    for url in body['urlList']:
        with fetch(url) as response:
            html = response.read().decode()
            if response.url != url or f'rel="canonical" href="{url}"' not in html or '/blog/feed.xml' not in html:
                raise ValueError('Check the deployed page at '+url)
    print('Verified the public ownership proof and',len(body['urlList']),'canonical URLs')
    with fetch('https://api.indexnow.org/indexnow', json.dumps(body).encode()) as response:
        print('IndexNow HTTP', response.status, 'for', len(body['urlList']), 'URLs')
        if response.status not in (200, 202):
            raise ValueError('Unexpected IndexNow response')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--submit', action='store_true', help='Notify the live IndexNow endpoint')
    if parser.parse_args().submit:
        submit(payload())
    else:
        print(*payload()['urlList'], sep='\n')
