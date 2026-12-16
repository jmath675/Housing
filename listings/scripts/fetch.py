#!/usr/bin/env python3
"""Fetch today's matching listings from Redfin's public search pages (no API key) and write data/incoming.json.

Plain standard-library Python. It makes about 20 page requests a day with an honest User-Agent and a pause between
requests. The searches use Redfin's own filters (house, 2+ beds, 1,000+ sq ft, parking, and for rentals cats and dogs
allowed), so those facts come from the filter, not from reading each listing. Rows say so in `notes`; confirm on the listing.
Garage and basement are set only by separate searches that filter for them.

Reads listings from each page's schema.org JSON-LD. If Redfin changes its pages or blocks the request, this finds nothing,
merge.py refuses to run on fewer than 5 items, and the workflow fails visibly.

  python fetch.py            write data/incoming.json
  python fetch.py --dry-run  print what would be fetched, request nothing
"""
import argparse, json, re, sys, time, urllib.error, urllib.request
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / 'data'
BASE = 'https://www.redfin.com/city/16163/WA/Seattle'
UA = 'SeattleListingsBot/1.0 (+https://github.com/jmath675/housing; personal housing search, 1 run a day)'
PAGES = 5
PAUSE = 4.0

COMMON = 'property-type=house,min-beds=2,min-sqft=1k-sqft'
SEARCHES = [  # (kind, extra filters, tags it proves)
    ('sale', f'{BASE}/filter/{COMMON},max-price=850k,min-parking=1', {}),
    ('sale', f'{BASE}/filter/{COMMON},max-price=850k,min-parking=1,has-garage', {'garage': True}),
    ('sale', f'{BASE}/filter/{COMMON},max-price=850k,min-parking=1,basement-type=finished+unfinished', {'basement': True}),
    ('rent', f'{BASE}/rentals/filter/{COMMON},max-price=4k,dogs-allowed,cats-allowed,has-parking', {}),
]
NOTE = {'sale': 'Off-street parking per Redfin search filter; confirm on the listing.',
        'rent': 'Cats, dogs and parking per Redfin search filter; confirm limits on the listing.'}


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'text/html'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode('utf-8', 'replace')


def jsonld_blobs(html):
    for m in re.finditer(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S):
        try:
            yield json.loads(m.group(1))
        except ValueError:
            continue


def walk(o):
    if isinstance(o, list):
        for x in o:
            yield from walk(x)
    elif isinstance(o, dict):
        yield o
        for v in o.values():
            if isinstance(v, (dict, list)):
                yield from walk(v)


def value(x):
    if isinstance(x, dict):
        x = x.get('value', x.get('price'))
    try:
        return float(str(x).replace(',', '').replace('$', ''))
    except (TypeError, ValueError):
        return None


def parse(html, kind):
    """Pull listings out of one search page's JSON-LD."""
    out = []
    for blob in jsonld_blobs(html):
        for o in walk(blob):
            addr = o.get('address')
            if not isinstance(addr, dict) or not addr.get('streetAddress') or not o.get('url'):
                continue
            offers = o.get('offers') if isinstance(o.get('offers'), dict) else {}
            out.append({
                'kind': kind, 'address': addr['streetAddress'].strip(), 'zip': str(addr.get('postalCode') or ''),
                'price': value(offers.get('price')) or value(o.get('price')),
                'beds': value(o.get('numberOfBedrooms')) or value(o.get('numberOfRooms')),
                'baths': value(o.get('numberOfBathroomsTotal')) or value(o.get('numberOfBathrooms')),
                'sqft': value(o.get('floorSize')),
                'url': o['url'] if o['url'].startswith('http') else 'https://www.redfin.com' + o['url'],
            })
    return out


def run(dry=False):
    found = {}
    for kind, url, tags in SEARCHES:
        for page in range(1, PAGES + 1):
            u = url if page == 1 else f'{url}/page-{page}'
            if dry:
                print('would fetch', u)
                continue
            try:
                items = parse(get(u), kind)
            except (urllib.error.URLError, TimeoutError) as e:
                print(f'  {u}: {e}', file=sys.stderr)
                break
            print(f'  {u}: {len(items)} listings')
            if not items:
                break
            for it in items:
                cur = found.setdefault((kind, it['url']), {**it, 'source': 'Redfin', 'type': 'House',
                                                           'offstreet': True, 'notes': NOTE[kind]})
                if kind == 'rent':
                    cur.update(cats_ok=True, dogs_ok=True)
                cur.update(tags)
            time.sleep(PAUSE)
    return list(found.values())


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    items = run(a.dry_run)
    if not a.dry_run:
        (DATA / 'incoming.json').write_text(json.dumps(items, indent=1) + '\n')
        print(f'{len(items)} listings written to data/incoming.json')
