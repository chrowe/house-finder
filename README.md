# Montpelier, VT — Property Finder

Browse and filter every property in Montpelier, VT (not just active listings) to help narrow down a house search.

See [DESIGN.md](DESIGN.md) for the full design doc and roadmap.

## Data sources

- **Vermont VCGI statewide parcel data** (`fetch.py` → `data.json`): every parcel in Montpelier with owner, address, acreage, property type, and Grand List (assessed) values. Covers all ~3,020 parcels regardless of whether they're for sale. `fetch.py` also writes `parcels_map.json`, simplified boundary outlines from the same VCGI polygons, which the app draws on the map and the property page.
- **Montpelier assessor record cards** via Patriot Properties (`enrich.py` → `accounts.jsonl`, merged in by `merge.py`): adds bedrooms, bathrooms, year built, building style, and last sale price/date where available.
- **Realtor.com listing data** via the [HomeHarvest](https://github.com/ZacharyHampton/HomeHarvest) package (`listings.py` → `listings.json`, merged in by `merge_listings.py`): adds listing status (for sale/pending/sold/etc.), list price, an estimated market value, and a link to the listing, joined by normalized street address (there's no shared ID with this source). ⚠️ This scrapes Realtor.com, which almost certainly prohibits it in their Terms of Service — accepted here only as personal, non-commercial, low-volume use for one person's house search. See [AGENTS.md](AGENTS.md).
- **FEMA flood hazard data** (`flood.py` → `flood_zones.json`, merged in by `merge_flood.py`): adds a flood-risk level (minimal/moderate/high/floodway) for each parcel, based on whether its centroid falls inside a mapped FEMA flood zone. `flood.py` also writes `flood_zones_map.json`, a simplified copy of the same zones (~350KB vs. the full ~7.7MB) that the app fetches on demand to show the actual zone shapes on the map.
- **Our own value estimate** (`estimate_value.py`, no fetch step — pure computation on `data.json`): for the ~2,000 parcels with no real Realtor.com estimate, extrapolates one from the assessed value (`REAL_FLV`) using the median ratio of real Realtor.com estimates to assessed value, observed across the ~1,000 parcels that have both (split by property type where there's enough data, see [AGENTS.md](AGENTS.md)). Stored as a separate `ourEstValue` field — never overwrites or is shown as if it were `mktEstValue`. See [#31](https://github.com/chrowe/house-finder/issues/31).

Most properties won't have listing data — it only covers ones with a Realtor.com record in roughly the last 10 years.

## Rebuilding the data

```bash
python3 fetch.py      # refresh base parcel data from VCGI (fast, ~1 request)
python3 enrich.py      # scrape assessor record-card details (slow & resumable — the
                        # site rate-limits aggressively, so this paces itself at
                        # ~1 request every 2-3s and can take a few hours; safe to
                        # stop and rerun, it picks up where it left off)
python3 merge.py       # join enrich.py's output onto data.json

# listings.py needs the homeharvest package, which needs a real venv (this
# system's python3 has no pip and blocks system-wide installs — see AGENTS.md):
uv venv .venv && uv pip install --python .venv/bin/python -U homeharvest   # 2.1+ for the price history
.venv/bin/python listings.py   # pulls ~10 years of Realtor.com listing history
python3 merge_listings.py      # join listings.json onto data.json (plain python3 is fine, no homeharvest import)

python3 flood.py        # fetch FEMA flood hazard zone polygons for Montpelier (fast, ~1 request)
python3 merge_flood.py  # join flood_zones.json onto data.json (point-in-polygon per parcel centroid)

python3 estimate_value.py  # compute ourEstValue for parcels with no real mktEstValue (pure computation, no fetch)
```

## Running locally

```bash
python3 -m http.server 8000
```

Then open http://localhost:8000/. This serves the static site only: My Status
and notes fall back to Firebase, and there's no Claude's take column data.

To run with the notes database too (needs Node; uses a local SQLite copy of
D1, nothing in your Cloudflare account):

```bash
npx wrangler d1 migrations apply house-finder --local -c db/wrangler.toml --persist-to .wrangler/state
printf 'OWNER_TOKEN=dev-owner\nAGENT_TOKEN=dev-agent\n' > .dev.vars   # gitignored
npx wrangler pages dev . --persist-to .wrangler/state \
  --d1 DB=$(sed -n 's/^database_id = "\(.*\)"/\1/p' db/wrangler.toml)
```

Then open http://localhost:8788/ and paste `dev-owner` as the key. (The
`--d1 DB=` id has to match `database_id` in `db/wrangler.toml` so both
commands use the same local database; the `sed` reads it from there.)

## Deploying (Cloudflare Pages)

Live at https://montpelier-house-finder.pages.dev/, hosted on [Cloudflare Pages](https://pages.cloudflare.com/) the same way as [log-heating-oil-price](https://github.com/chrowe/log-heating-oil-price): Cloudflare's GitHub integration deploys `main` to production on every push, and every other branch (feature PRs, and the monthly `automated-data-refresh` PR) gets its own preview at `https://<branch-name-with-slashes-as-dashes>.montpelier-house-finder.pages.dev/`.

This is a static site (`index.html` + `data.json` + `meta.json` + `version.json` + `flood_zones_map.json` + `parcels_map.json`) — no build step. One-time setup in the Cloudflare dashboard: Workers & Pages → Create → Pages → Connect to Git → `chrowe/house-finder`, project name `montpelier-house-finder`, production branch `main`, framework preset **None**, build command **empty**, build output directory **`/`**. Nothing in the repo configures it; that's all in the dashboard.

`meta.json` holds a `lastUpdated` timestamp, written by `merge.py`/`merge_listings.py`/`merge_flood.py`/`estimate_value.py` each time they regenerate `data.json`, and shown in the app header.

## Categorizing properties and saved filters

Open any property's detail page to mark it Interested/Maybe/Rejected/Visited and leave notes. These are saved in the notes database (Cloudflare D1, #111), which syncs across your devices and also holds **Claude's take**, a separate Fit/Maybe/No column that an agent can fill in without touching your own calls. Anyone with the link can read; editing needs your key, pasted once per browser. Saved filter combinations in the sidebar still sync through Firebase, which is also the fallback for notes when the database isn't reachable. See [AGENTS.md](AGENTS.md) for the API and the Firestore setup.

## Notes database (one-time setup)

Run from the repo root (`npx wrangler login` first):

1. Create the database, then paste the `database_id` it prints into `db/wrangler.toml` and commit it (the id isn't a secret):
   ```bash
   npx wrangler d1 create house-finder
   ```
2. Create the tables:
   ```bash
   npx wrangler d1 migrations apply house-finder --remote -c db/wrangler.toml
   ```
3. In the Cloudflare dashboard: Workers & Pages → `montpelier-house-finder` → Settings → Bindings → Add → **D1 database**, variable name **`DB`**, database `house-finder`. Do it for Production, and for Preview too if branch previews should see the same notes.
4. Make two keys and store them as secrets (each command prompts for the value):
   ```bash
   openssl rand -hex 24   # run twice: one owner key, one agent key
   npx wrangler pages secret put OWNER_TOKEN --project-name montpelier-house-finder
   npx wrangler pages secret put AGENT_TOKEN --project-name montpelier-house-finder
   ```
   These commands set the Production secrets. Branch previews need their own copy: in the dashboard, Settings → Variables and Secrets → Preview → add `OWNER_TOKEN` and `AGENT_TOKEN` as type **Secret** (same values are fine). The dashboard also works for Production instead of the commands.
5. Redeploy (push, or Deployments → Retry deployment), open the site, paste the owner key in the sidebar, and press **Copy notes from Firebase** once.

Later schema changes: add a new numbered file in `db/migrations/` and rerun step 2.
