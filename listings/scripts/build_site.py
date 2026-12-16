#!/usr/bin/env python3
"""Build site/index.html (the zoomable neighborhood map) from data/listings.json, data/weekly.json and
data/seattle_boundaries.geojson. Run scripts/locate.py first so every listing has lat/lon and a neighborhood."""
import json, sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from areas import AREAS
import locate

ROOT = Path(__file__).resolve().parent.parent
TOL = 0.00018   # ~15-20 m: plenty for a city map, keeps the page small


def _simplify(ring, tol=TOL):
    """Ramer-Douglas-Peucker on one ring of [lon, lat]."""
    if len(ring) < 5:
        return ring
    def rdp(pts):
        (x0, y0), (x1, y1) = pts[0], pts[-1]
        dx, dy = x1 - x0, y1 - y0
        n = (dx * dx + dy * dy) ** .5 or 1e-12
        far, idx = 0, 0
        for i in range(1, len(pts) - 1):
            d = abs(dy * pts[i][0] - dx * pts[i][1] + x1 * y0 - y1 * x0) / n
            if d > far:
                far, idx = d, i
        if far <= tol:
            return [pts[0], pts[-1]]
        return rdp(pts[:idx + 1])[:-1] + rdp(pts[idx:])
    mid = len(ring) // 2
    out = rdp(ring[:mid + 1])[:-1] + rdp(ring[mid:])
    return out if len(out) >= 4 else ring


def shapes():
    out = []
    feats = [f for n in ('seattle_boundaries', 'seattle_context')
             for f in json.loads((ROOT / f'data/{n}.geojson').read_text())['features']]
    for f in feats:
        g = f['geometry']
        polys = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
        rings = [[[round(x, 4), round(y, 4)] for x, y in _simplify(r)] for poly in polys for r in poly]
        if f['properties'].get('outside'):
            continue        # outside-city areas are drawn as plain land via seattle_context.geojson
        n = f['properties']['name']
        out.append({'n': locate.ALIAS.get(n, n), 'd': locate.ALIAS.get(f['properties'].get('district', ''), f['properties'].get('district', '')), 'r': rings})
    return out


def row(l):
    r = dict(a=l['address'], z=l['zip'], p=l['price'], b=l['beds'], ba=l.get('baths') or '', sf=l['sqft'],
             g=l.get('garage') is True, bs=l.get('basement') is True, u=l['url'], src=l.get('source') or '',
             fs=l['first_seen'], sd=bool(l.get('seed')), n=l.get('notes') or '',
             la=l.get('lat'), lo=l.get('lon'), ap=l.get('geo') != 'census',
             nb=l.get('neighborhood') or 'Unknown', ds=l.get('district') or '', ic=l.get('in_city') is not False)
    if l['kind'] == 'rent':
        r.update(t=l.get('type') or '', pet=l.get('pets') or '', pk=l.get('parking') or '', av=l.get('available') or '',
                 vf=bool(l.get('unverified')))
    return r


def main(today=None):
    today = today or date.today().isoformat()
    ls = json.loads((ROOT / 'data/listings.json').read_text())
    wk = json.loads((ROOT / 'data/weekly.json').read_text())
    act = [l for l in ls if l.get('active', True) and l['zip'] in AREAS]
    seed_n = sum(1 for l in ls if l.get('seed'))
    data = {
        'asof': today, 'baseline': seed_n, 'shapes': shapes(),
        'weekly': wk['weeks'],
        'sale': [row(l) for l in act if l['kind'] == 'sale'],
        'rent': [row(l) for l in act if l['kind'] == 'rent'],
        'about': ('Sources: Redfin, plus Zumper, Zillow and Craigslist rentals. A daily job reads Redfin\'s searches '
                  '(house, size, parking, and cats and dogs for rentals) and adds any new matches. A listing is "new" for 7 days '
                  'after it is first seen. Redfin listings not seen for 10 days are hidden; the other rentals are not rechecked. '
                  'Each address is placed with the US Census geocoder, and its neighborhood comes from the City of Seattle '
                  'neighborhood boundaries (via seattleio/seattle-boundaries-data). Pins with a dashed ring could not be matched '
                  'to an exact address and sit at the ZIP centre. Listings outside Seattle city limits (for example White Center, '
                  'Skyway or Boulevard Park) are marked as such. Confirm details on the listing before touring or applying.'),
    }
    html = (ROOT / 'site/template.html').read_text()
    blob = json.dumps(data, separators=(',', ':')).replace('</', '<\\/')
    (ROOT / 'site/index.html').write_text(html.replace('__DATA__', blob))
    print(f"site/index.html: {len(data['sale'])} sale, {len(data['rent'])} rent, {len(blob)//1024} KB data")


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else None)
