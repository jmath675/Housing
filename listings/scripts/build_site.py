#!/usr/bin/env python3
"""Build site/index.html (the neighborhood map) from data/listings.json and data/weekly.json."""
import json, sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from areas import AREAS, PARTLY_OUTSIDE_CITY

ROOT = Path(__file__).resolve().parent.parent
EDGE_NOTE = 'ZIP straddles the city line; part of it is unincorporated King County. Check the address.'


def row(l):
    r = dict(a=l['address'], z=l['zip'], p=l['price'], b=l['beds'], ba=l.get('baths') or '', sf=l['sqft'],
             g=l.get('garage') is True, bs=l.get('basement') is True, u=l['url'], src=l.get('source') or '',
             fs=l['first_seen'], sd=bool(l.get('seed')))
    notes = l.get('notes') or ''
    if l['zip'] in PARTLY_OUTSIDE_CITY and EDGE_NOTE not in notes:
        notes = (notes + ' ' + EDGE_NOTE).strip() if l['kind'] == 'rent' else notes
    r['n'] = notes
    if l['kind'] == 'rent':
        r.update(nb=l.get('neighborhood') or AREAS[l['zip']][0], t=l.get('type') or '', pet=l.get('pets') or '',
                 pk=l.get('parking') or '', av=l.get('available') or '')
    return r


def main(today=None):
    today = today or date.today().isoformat()
    ls = json.loads((ROOT / 'data/listings.json').read_text())
    wk = json.loads((ROOT / 'data/weekly.json').read_text())
    act = [l for l in ls if l.get('active', True) and l['zip'] in AREAS]
    seed_n = sum(1 for l in ls if l.get('seed'))
    data = {
        'asof': today, 'baseline': seed_n,
        'areas': {z: list(v) for z, v in AREAS.items()}, 'edge': sorted(PARTLY_OUTSIDE_CITY),
        'weekly': wk['weeks'],
        'sale': [row(l) for l in act if l['kind'] == 'sale'],
        'rent': [row(l) for l in act if l['kind'] == 'rent'],
        'about': ('Sources: Redfin, plus Zumper, Zillow and Craigslist rentals from the first 14 Dec search. A daily job reads Redfin\'s '
                  'searches (house, size, parking, and cats and dogs for rentals) and adds any new matches. A listing is '
                  '"new" for 7 days after it is first seen. Redfin listings not seen for 10 days are hidden; the other rentals are not rechecked. Areas are grouped by ZIP code, '
                  'and ZIPs 98146, 98168 and 98178 include unincorporated King County (White Center, Riverton, Skyway). Confirm '
                  'details on the listing before touring or applying.'),
    }
    html = (ROOT / 'site/template.html').read_text()
    blob = json.dumps(data, separators=(',', ':')).replace('</', '<\\/')
    (ROOT / 'site/index.html').write_text(html.replace('__DATA__', blob))
    print(f"site/index.html: {len(data['sale'])} sale, {len(data['rent'])} rent")


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else None)
