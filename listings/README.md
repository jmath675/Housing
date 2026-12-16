# Seattle listings: daily update

Keeps the Seattle house list (for sale under $850K, for rent under $4,000/mo; 2+ bd, 1,000+ sq ft, off-street parking,
cats and dogs OK for rentals) up to date and flags what is new each week. Everything lives in this folder so it stays
separate from the buy-vs-rent analysis scripts.

## How it works

1. `.github/workflows/daily-listings.yml` runs every day at 14:00 UTC (6 AM Pacific), or on demand from the Actions tab.
2. **Fetch:** `scripts/fetch.py` (plain Python, no API key) reads Redfin's public search pages, using Redfin's own filters for house, size,
   parking, and cats and dogs for rentals, and writes `data/incoming.json`. It only reads Redfin; Zumper, Zillow and Craigslist block scripts.
3. **Merge:** `scripts/merge.py` re-checks every item against the criteria, removes duplicates, adds the new ones to
   `data/listings.json` with a `first_seen` date, and rebuilds `data/weekly.json` (new listings per week per ZIP). Items that
   fail are logged in `data/rejected.json` with the reason. A run that finds fewer than 5 items is treated as a failure and
   changes nothing.
4. **Locate:** `scripts/locate.py` geocodes any listing without coordinates in one batch call to the free US Census
   geocoder (no key), then names its official Seattle neighborhood from `data/seattle_boundaries.geojson`
   (City of Seattle boundaries via seattleio/seattle-boundaries-data) and whether it is inside city limits. Addresses
   the geocoder can't match sit at the ZIP centre with `geo: "zip"`. The `Locate listings` workflow runs the same step
   whenever `listings.json` changes on a branch.
5. **Build:** `scripts/build_site.py` writes `site/index.html`, the zoomable neighborhood map with a pin per listing. Orange badges and "New" tags mark
   listings first seen in the last 7 days, and a chart shows new listings per week.
6. The workflow commits the changed files back to the repo.

The 190 listings from 10-14 Dec 2026 are the baseline (`"seed": true`) and never count as new.
A listing not seen for 10 days is hidden (`active: false`).

## Setup (once)

1. Repo **Settings > Actions > General > Workflow permissions**: Read and write.
2. Run it once by hand: **Actions > Daily listings update > Run workflow**, and check the log shows listings found.

No API key is needed. If Redfin changes its pages or blocks GitHub's servers, the fetch finds nothing, the run fails and GitHub emails you.

## Run locally

```
python -m unittest discover -s listings/tests -t listings/tests
python listings/scripts/fetch.py
python listings/scripts/merge.py --incoming path/to/incoming.json
python listings/scripts/locate.py
python listings/scripts/build_site.py
```

Open `listings/site/index.html` in a browser.

Zillow house rentals added on 16 Dec 2026 have `"unverified": true`: their search cards don't show pets or parking, so
the map shows them as faded pins and the "Pets and parking confirmed" filter hides them.
