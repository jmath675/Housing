# Daily Seattle house discovery

You are running unattended in a GitHub Action. Find Seattle houses that currently match Josh's criteria and write them to
`listings/data/incoming.json`. Do not edit any other file. A script merges your output into the list and works out what is new.

## Criteria (all required)

- Single-family house, townhouse or duplex side. Not an apartment, condo, co-op, room, studio, ADU or lot.
- Inside Seattle (ZIPs in `listings/scripts/areas.py`). Skip listings outside those ZIPs.
- 2+ bedrooms and 1,000+ sq ft.
- At least one off-street parking space (garage, driveway, carport or private lot). Street parking only does not count.
- **For sale:** list price under $850,000.
- **For rent:** rent under $4,000 a month, and the listing allows both cats and dogs (limits like "one pet under 40 lb" are fine, but note them in `pets`).

## Where to look

Read the first 3 pages of each search. Use fetch URLs without long query strings (very long URLs are rejected).

- Sale: Redfin, `https://www.redfin.com/city/16163/WA/Seattle/filter/property-type=house,max-price=850k,min-beds=2,min-sqft=1k-sqft,min-parking=1`
- Rent: Redfin `https://www.redfin.com/city/16163/WA/Seattle/rentals/filter/property-type=house,max-price=4k,min-beds=2,min-sqft=1k-sqft,dogs-allowed,cats-allowed,has-parking`
- Rent: Zumper `https://www.zumper.com/houses-for-rent/seattle-wa/2+beds/under-4000?pets=cats,dogs&sqft-min=1000` (and `&page=2`, `&page=3`)
- Rent: Zillow `https://www.zillow.com/seattle-wa/rent-houses/` and `/2_p/`, `/3_p/`
- Rent: Craigslist `https://www.craigslist.org/search/subarea/see?cat=apa&housing_type=6&max_price=3999&minSqft=1000&min_bedrooms=2&pets_cat=1&pets_dog=1`
- If a site cannot be fetched, skip it and say so in `run_notes`. Never invent a listing.

## Checking listings

1. Read `listings/data/listings.json`. A listing whose address is already there needs no page visit. Copy its basic fields from the search result.
2. For each address that is **not** in the file, open the listing's own page and confirm every criterion, especially pets, parking, house type and square footage. Search cards often leave these out.
3. Set `offstreet`, `cats_ok` and `dogs_ok` to `true` only when the page says so. Use `null` when it does not say. The merge script rejects anything unconfirmed.
4. Use the rent shown on the listing page, not a stale search card. Rental price history oddities, listings with no address, video-only tours or rent far below similar homes are possible scams: still include them if they meet the criteria, but say so in `notes`.
5. Redfin sometimes labels places outside Seattle (White Center, Skyway, Burien) as Seattle. Keep them only if the ZIP is in `areas.py`; the site flags those ZIPs.

## Output

Write `listings/data/incoming.json`: one JSON array, one object per listing, with these fields (omit nothing; use null if unknown):

```json
{"kind": "sale|rent", "address": "1234 NW 70th St", "zip": "98117", "price": 799000, "beds": 3, "baths": 2, "sqft": 1600,
 "type": "House|Townhouse|Duplex unit", "offstreet": true, "garage": true, "basement": false,
 "parking": "attached garage + driveway", "pets": "cats and dogs, 1 each (rent only)", "cats_ok": true, "dogs_ok": true,
 "neighborhood": "Ballard", "available": "now", "source": "Redfin|Zumper|Zillow|Craigslist", "url": "https://...", "notes": ""}
```

Rules: `price` is the number only (monthly rent for rentals). `source` is the site you found it on. If the same home is on several sites, output it once and join the sources with `; `. `garage` and `basement` are `true`, `false` or `null`.
After the array is written, finish with a one-line summary of how many listings you found and which sites failed.
