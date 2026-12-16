#!/usr/bin/env python3
"""Merge a day's discovered listings into data/listings.json.

Input  : data/incoming.json, a list of listings found by the discovery step (see prompts/discover.md).
Output : data/listings.json   every listing ever kept, with first_seen / last_seen / active
         data/weekly.json     new listings per ISO week (Monday start) per ZIP, for the map
         data/rejected.json   items that failed the criteria today, with the reason

Seed listings (seed=true) are the 10-14 Dec 2026 baseline. They never count as "new".
"""
import argparse, json, re, sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from areas import AREAS

DATA = Path(__file__).resolve().parent.parent / 'data'
MAX_SALE, MAX_RENT = 850_000, 4_000
MIN_BEDS, MIN_SQFT = 2, 1_000
STALE_DAYS = 10          # not seen for this long -> active=false
MIN_ITEMS = 5            # fewer incoming items than this means the discovery run failed
BAD_TYPES = ('apartment', 'condo', 'co-op', 'coop', 'room', 'studio', 'adu', 'lot', 'land')
SUFFIX = {'street': 'st', 'avenue': 'ave', 'road': 'rd', 'drive': 'dr', 'place': 'pl', 'court': 'ct',
          'lane': 'ln', 'boulevard': 'blvd', 'way': 'way', 'north': 'n', 'south': 's', 'east': 'e', 'west': 'w',
          'northeast': 'ne', 'northwest': 'nw', 'southeast': 'se', 'southwest': 'sw'}


def norm_address(addr):
    a = re.sub(r'[.,]', ' ', str(addr).lower())
    a = re.sub(r'\b(unit|apt|apartment|ste|suite)\b\s*', '#', a)
    a = re.sub(r'#\s+', '#', a)
    a = re.sub(r'\bseattle\b|\bwa\b|\b9\d{4}\b', ' ', a)
    parts = [SUFFIX.get(t, t) for t in a.split()]
    return ' '.join(parts)


def key(item):
    return f"{item['kind']}|{norm_address(item['address'])}"


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def check(it):
    """Return None if the item meets the criteria, else the reason it fails."""
    if it.get('kind') not in ('sale', 'rent'):
        return 'kind must be sale or rent'
    for f in ('address', 'zip', 'url'):
        if not it.get(f):
            return f'missing {f}'
    if str(it['zip']) not in AREAS:
        return f"zip {it['zip']} not a Seattle-area ZIP we track"
    price, beds, sqft = num(it.get('price')), num(it.get('beds')), num(it.get('sqft'))
    if price is None or beds is None or sqft is None:
        return 'missing price, beds or sqft'
    if beds < MIN_BEDS:
        return f'{beds:g} beds'
    if sqft < MIN_SQFT:
        return f'{sqft:g} sq ft'
    t = str(it.get('type') or 'house').lower()
    if any(b in t for b in BAD_TYPES):
        return f'type: {it.get("type")}'
    if it['kind'] == 'sale':
        if price >= MAX_SALE:
            return f'price ${price:,.0f} over cap'
        if it.get('offstreet') is not True:
            return 'off-street parking not confirmed'
    else:
        if price >= MAX_RENT:
            return f'rent ${price:,.0f} over cap'
        if it.get('cats_ok') is not True or it.get('dogs_ok') is not True:
            return 'cats and dogs not both confirmed'
        if it.get('offstreet') is not True:
            return 'off-street parking not confirmed'
    return None


def week_start(d):
    return d - timedelta(days=d.weekday())


def build_weekly(listings, today):
    new = [l for l in listings if not l.get('seed')]
    if not new:
        return {'baseline': 'seed', 'weeks': []}
    first = min(datetime.strptime(l['first_seen'], '%Y-%m-%d').date() for l in new)
    weeks, w = [], week_start(first)
    while w <= week_start(today):
        weeks.append({'week': w.isoformat(), 'sale': {}, 'rent': {}})
        w += timedelta(days=7)
    idx = {x['week']: x for x in weeks}
    for l in new:
        ws = week_start(datetime.strptime(l['first_seen'], '%Y-%m-%d').date()).isoformat()
        bucket = idx[ws][l['kind']]
        bucket[l['zip']] = bucket.get(l['zip'], 0) + 1
    return {'baseline': 'seed', 'weeks': weeks}


def merge(listings, incoming, today):
    today_s = today.isoformat()
    by_key = {key(l): l for l in listings}
    rejected, added, updated = [], [], 0
    seen_keys = set()
    for it in incoming:
        try:
            why = check(it)
        except Exception as e:                      # malformed item: never crash the daily run
            why = f'invalid item: {e}'
        if why:
            rejected.append({'address': it.get('address'), 'kind': it.get('kind'), 'url': it.get('url'), 'reason': why})
            continue
        k = key(it)
        if k in seen_keys:                          # same home twice in one run: just union sources
            cur = by_key[k]
            srcs = set(filter(None, (cur.get('source') or '').split('; '))) | {it.get('source') or ''}
            cur['source'] = '; '.join(sorted(s for s in srcs if s))
            continue
        seen_keys.add(k)
        rec = {
            'kind': it['kind'], 'address': it['address'].strip(), 'zip': str(it['zip']),
            'price': int(num(it['price'])), 'beds': num(it['beds']), 'baths': num(it.get('baths')),
            'sqft': int(num(it['sqft'])), 'garage': it.get('garage'), 'basement': it.get('basement'),
            'parking': it.get('parking') or '', 'pets': it.get('pets') or '', 'type': it.get('type') or 'House',
            'notes': it.get('notes') or '', 'source': it.get('source') or '', 'url': it['url'],
            'neighborhood': it.get('neighborhood') or '', 'available': it.get('available') or '',
        }
        cur = by_key.get(k)
        if cur is None:
            rec.update(first_seen=today_s, last_seen=today_s, active=True, seed=False)
            listings.append(rec)
            by_key[k] = rec
            added.append(rec)
        else:
            updated += 1
            if cur['price'] != rec['price']:
                cur.setdefault('price_history', []).append({'date': today_s, 'price': cur['price']})
                cur['price'] = rec['price']
            srcs = set(filter(None, (cur.get('source') or '').split('; '))) | set(filter(None, rec['source'].split('; ')))
            cur['source'] = '; '.join(sorted(srcs))
            for f in ('garage', 'basement'):
                if cur.get(f) is None and rec[f] is not None:
                    cur[f] = rec[f]
            cur['last_seen'], cur['active'] = today_s, True
    for l in listings:
        # Only Redfin is re-read daily, so only Redfin listings can be shown to have gone away.
        if l['last_seen'] != today_s and 'Redfin' in (l.get('source') or ''):
            age = (today - datetime.strptime(l['last_seen'], '%Y-%m-%d').date()).days
            l['active'] = age <= STALE_DAYS
    return added, updated, rejected


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--incoming', default=str(DATA / 'incoming.json'))
    ap.add_argument('--today', help='YYYY-MM-DD (tests)')
    a = ap.parse_args()
    today = datetime.strptime(a.today, '%Y-%m-%d').date() if a.today else date.today()
    listings = json.loads((DATA / 'listings.json').read_text())
    incoming = json.loads(Path(a.incoming).read_text())
    if not isinstance(incoming, list) or len(incoming) < MIN_ITEMS:
        sys.exit(f'Only {len(incoming) if isinstance(incoming, list) else 0} incoming items; treating the discovery run as failed and changing nothing.')
    added, updated, rejected = merge(listings, incoming, today)
    (DATA / 'listings.json').write_text(json.dumps(listings, indent=1) + '\n')
    (DATA / 'weekly.json').write_text(json.dumps(build_weekly(listings, today), indent=1) + '\n')
    (DATA / 'rejected.json').write_text(json.dumps({'date': today.isoformat(), 'items': rejected}, indent=1) + '\n')
    print(f'{today}: {len(added)} new, {updated} already known, {len(rejected)} rejected, '
          f'{sum(l["active"] for l in listings)} active of {len(listings)} total')
    for r in added:
        print(f"  NEW {r['kind']:4} {r['address']} {r['zip']} ${r['price']:,}")


if __name__ == '__main__':
    main()
