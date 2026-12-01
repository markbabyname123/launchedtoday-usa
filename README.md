# LaunchedToday USA

Daily directory of young US startups that just launched a product, and young US companies that just raised money, built from public records:

* SEC EDGAR daily form index and new Form D filings (public domain, US government). These are fundraising notices, not launches. Amounts are shown only when a filing states them.
* Hacker News Show HN and Launch HN posts (public Algolia API)
* Lobsters official public "show" JSON feed
* FoundrList official public product JSON feed and public product API
* YStartUps official public product JSON feed

Live site: https://launchedtoday-usa.pages.dev

The homepage has separate Just launched and Just raised sections, a combined recent feed, and dedicated pages at `/launches/` and `/raises/`.

## How it updates

`.github/workflows/daily.yml` runs every day at 11:17 UTC (6:17 AM Eastern standard time):

1. `pipeline/fetch.py` checks the last 7 days and saves any newly published day to `data/days/YYYY-MM-DD.json`.
2. `pipeline/build.py` turns all saved days (Form D for the last 365 days, launches for the last 120 days, capped at 15,000 pages) into a static site in `_site/`.
3. `pipeline/check.py` stops the job if the build looks broken, including a missing launches page.
4. New data is committed back to this repo (this also keeps the repo active).
5. `wrangler pages deploy` publishes `_site/` to the Cloudflare Pages project `launchedtoday-usa`.
6. A keepalive step re-enables the workflow so GitHub's 60-day inactivity rule cannot switch it off.

Everything runs on free tiers. Standard-library Python only, no packages to install.

Repo secrets needed: `CLOUDFLARE_API_TOKEN` (Account > Cloudflare Pages > Edit only) and `CLOUDFLARE_ACCOUNT_ID`.

## Run locally

```
python3 pipeline/fetch.py --since 2026-11-17   # backfill
python3 pipeline/build.py
python3 -m http.server -d _site 8000
```

## Owner edits

* Featured listing: `data/featured.json` (set `active` to true)
* Direct ad slots: `data/ads.json` (set a slot's `enabled` to true and add `url`, `title`, and `text`)
* Ad networks: in `data/ads.json`, set `adsense_client` plus a slot's `adsense_slot`, or `ethicalads_publisher`, or `carbon_serve` and `carbon_placement`. Leave them blank to show nothing. Use only one network at a time.
* ads.txt: edit `data/ads.txt` and add the line your network gives you. Do not invent a publisher ID.

Fonts: Fraunces and Source Sans 3, SIL Open Font License.
