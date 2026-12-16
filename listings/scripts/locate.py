#!/usr/bin/env python3
"""Put every listing on the map: geocode its address and name its official Seattle neighborhood.

1. Geocode: listings without lat/lon are sent in one batch to the US Census geocoder
   (geocoding.geo.census.gov, free, no key). Addresses it cannot match fall back to the ZIP's centre and are
   marked geo="zip" so the map can say the pin is approximate.
2. Neighborhood: each point is tested against the City of Seattle neighborhood boundaries in
   data/seattle_boundaries.geojson (from github.com/seattleio/seattle-boundaries-data). This sets
   neighborhood (e.g. "Greenwood"), district (e.g. "Greenwood" or "Ballard") and in_city (inside Seattle city limits).

Usage: python locate.py            geocode missing points, then assign neighborhoods to all listings
       python locate.py --offline  skip the geocoder; only (re)assign neighborhoods
"""
import argparse, csv, io, json, re, sys, time, uuid
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from areas import AREAS

DATA = Path(__file__).resolve().parent.parent / 'data'
CENSUS = 'https://geocoding.geo.census.gov/geocoder/locations/addressbatch'
OUTSIDE = 'Unincorporated King County'
# Display names. The City atlas calls the Licton Springs area "North College Park"; outside the city the
# King County layer has broad areas, so name them the way listings and locals do.
ALIAS = {'North College Park': 'Licton Springs', 'White Center': 'White Center / North Highline',
         'West Hill': 'Skyway (West Hill)'}


# ---------- geocoding ----------

def street_for_geocoder(addr):
    """'2311 A 48th Ave SW' -> '2311 48th Ave SW'; drop unit numbers the Census matcher trips on."""
    a = str(addr).split(',')[0]
    a = re.sub(r'\s*(#|\bunit\b|\bapt\b|\bste\b)\s*\S+$', '', a, flags=re.I)
    a = re.sub(r'^(\d+)\s*-?\s*[A-Z]\b\s+(?=\d|[NSEW]\b|[A-Z][a-z])', r'\1 ', a)   # house-number suffix "2311 A"
    a = re.sub(r'^(\d+)[A-Z]\b', r'\1', a)                                       # "4507A Linden" -> "4507 Linden"
    return a.strip()


def census_batch(rows, timeout=600):
    """rows: [(id, street, zip)] -> {id: (lat, lon, matched_address)} for matched rows."""
    buf = io.StringIO()
    w = csv.writer(buf)
    for i, street, z in rows:
        w.writerow([i, street, 'Seattle', 'WA', z])
    boundary = uuid.uuid4().hex
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="benchmark"\r\n\r\nPublic_AR_Current\r\n'
            f'--{boundary}\r\nContent-Disposition: form-data; name="addressFile"; filename="a.csv"\r\n'
            f'Content-Type: text/csv\r\n\r\n{buf.getvalue()}\r\n--{boundary}--\r\n').encode()
    req = urllib.request.Request(CENSUS, data=body, method='POST',
                                 headers={'Content-Type': f'multipart/form-data; boundary={boundary}',
                                          'User-Agent': 'seattle-listings-map/1.0'})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                text = r.read().decode('utf-8', 'replace')
            break
        except Exception as e:  # network hiccup: retry with backoff
            if attempt == 2:
                raise
            print(f'census geocoder error ({e}); retrying', file=sys.stderr)
            time.sleep(10 * (attempt + 1))
    out = {}
    for rec in csv.reader(io.StringIO(text)):
        if len(rec) >= 6 and rec[2] == 'Match' and rec[5]:
            lon, lat = (float(v) for v in rec[5].split(','))
            out[rec[0]] = (round(lat, 6), round(lon, 6), rec[4])
    return out


def geocode_missing(listings):
    todo = [(str(i), street_for_geocoder(l['address']), str(l['zip']))
            for i, l in enumerate(listings) if l.get('lat') is None or l.get('geo') == 'zip']
    if not todo:
        return 0, 0
    hits = {}
    for k in range(0, len(todo), 1000):   # the service takes up to 10,000 per batch; keep requests small
        hits.update(census_batch(todo[k:k + 1000]))
    for i, _, z in todo:
        l = listings[int(i)]
        if i in hits:
            l['lat'], l['lon'], l['geo_match'] = hits[i]
            l['geo'] = 'census'
        elif l.get('lat') is None:
            _, la, lo = AREAS.get(z, (None, None, None))
            l['lat'], l['lon'], l['geo'] = la, lo, 'zip'
    return len(todo), sum(1 for i, *_ in todo if i in hits)


# ---------- neighborhoods ----------

def _in_ring(x, y, ring):
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def _polys(geom):
    return [geom['coordinates']] if geom['type'] == 'Polygon' else geom['coordinates']


class Boundaries:
    def __init__(self, path=DATA / 'seattle_boundaries.geojson'):
        fc = json.loads(Path(path).read_text())
        self.hoods, self.outside, self.city = [], [], None
        for f in fc['features']:
            polys = _polys(f['geometry'])
            xs = [p[0] for poly in polys for p in poly[0]]
            ys = [p[1] for poly in polys for p in poly[0]]
            item = ((min(xs), min(ys), max(xs), max(ys)), polys, f['properties'])
            if f['properties']['name'] == '__city_limits__':
                self.city = item
            elif f['properties'].get('outside'):
                self.outside.append(item)
            else:
                self.hoods.append(item)

    @staticmethod
    def _hit(item, x, y):
        (x0, y0, x1, y1), polys, _ = item
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            return False
        # even-odd over outer ring and holes
        return any(sum(_in_ring(x, y, ring) for ring in poly) % 2 == 1 for poly in polys)

    def locate(self, lat, lon):
        """-> (neighborhood, district, in_city). Outside the city, district is 'Outside Seattle'."""
        name = lambda n: ALIAS.get(n, n)
        for item in self.hoods:
            if self._hit(item, lon, lat):
                return name(item[2]['name']), name(item[2]['district']), True
        if self.city and self._hit(self.city, lon, lat):
            return 'Seattle (unnamed area)', '', True
        for item in self.outside:
            if self._hit(item, lon, lat):
                return name(item[2]['name']), 'Outside Seattle', False
        return OUTSIDE, 'Outside Seattle', False


def assign(listings, b=None):
    b = b or Boundaries()
    for l in listings:
        if l.get('lat') is None:
            continue
        l['neighborhood'], l['district'], l['in_city'] = b.locate(l['lat'], l['lon'])
    return listings


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--offline', action='store_true')
    ap.add_argument('--file', default=str(DATA / 'listings.json'))
    a = ap.parse_args()
    p = Path(a.file)
    ls = json.loads(p.read_text())
    if not a.offline:
        n, hit = geocode_missing(ls)
        print(f'geocoded {hit} of {n} addresses with the Census geocoder')
    assign(ls)
    p.write_text(json.dumps(ls, indent=1, ensure_ascii=False) + '\n')
    approx = sum(1 for l in ls if l.get('geo') == 'zip')
    out = sum(1 for l in ls if l.get('in_city') is False)
    print(f'{len(ls)} listings: {approx} placed at ZIP centre (no address match), {out} outside city limits')


if __name__ == '__main__':
    main()
