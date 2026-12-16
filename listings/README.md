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
4. **Build:** `scripts/build_site.py` writes `site/index.html`, the neighborhood map. Orange badges and "New" tags mark
   listings first seen in the last 7 days, and a chart shows new listings per week.
5. The workflow commits the changed files back to the repo.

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
python listings/scripts/build_site.py
```

Open `listings/site/index.html` in a browser.
