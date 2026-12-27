# Changelog

User-facing changes only, newest first. See [DESIGN.md](DESIGN.md) for the full
roadmap and [AGENTS.md](AGENTS.md) for implementation notes.

Each deploy to the live site gets its own numbered build (numbers increase
over time; entries below are listed newest-first). The app's update banner
tells you which build you're on and which is latest, so you can read down
from the top and stop once you reach your own build number — everything
above it is new since you last refreshed.

## Build 47 — 2026-12-27 10:21 ET

New **High List $ vs Sale** column: the highest price a home was listed at before its last sale, and how far above or below that it sold. Click the header to sort by the percentage. It's on the property page too, under Sale history. Prices in gray italics are the final asking price only, for homes where the earlier price cuts haven't been collected yet.

## Build 46 — 2026-12-23 20:40 ET

Your statuses and notes now save to a database on the site itself, so they follow you to any device once you paste your key, and a new **Claude's Take** column (Fit / Maybe / No, with the reason) shows classifications an agent can add without touching your own calls. Filter it from its column header like the others. A "Copy notes from Firebase" button in the sidebar brings over anything saved before.
## Build 45 — 2026-12-23 20:16 ET

Sorting by Sale Date now goes by date. Before, it sorted the dates as text, so they came out grouped by month (all the 1/… dates, then 10/…, 11/…) instead of oldest to newest. Sales with no date now sort last instead of first, and a $0 Last Sale $ (no recorded price, already hidden on the property page) is now blank in the table and sorts last instead of first. Flood Risk now sorts by severity (minimal, moderate, high, floodway) instead of alphabetically.

Last Sale $ and Sale Date now include sales from 2025 and 2026. The town's records stop around September 2024, so when Realtor.com has a newer sale for a property, that sale is shown instead, and the property page notes it came from Realtor.com. Condo sales that Realtor.com can't match to one unit are left out.

Added a Last sale date filter (from and to) to the sidebar. Set just "from" to find recent sales, or just "to" to find places that haven't sold in a long time. It uses the same dates as the Sale Date column, including newer sales from Realtor.com. Properties with no recorded sale date are left out whenever it's set.

## Build 44 — 2026-12-20 17:36 ET

Two map additions. "Label points with" writes any column's value (year built, beds, est. value...) next to every point. "Built by" is a year slider: slide it back and only properties built in that year or earlier stay on the map, or press Play to watch the town fill in from the oldest building to today.

## Build 43 — 2026-12-20 17:33 ET

Each FEMA flood map is now its own layer with its own checkbox on the map and on property pages, so you can overlay maps instead of one replacing the other. The current map is drawn solid, a preliminary or pending FEMA map (once FEMA publishes one for Montpelier) dashed, and earlier maps dotted. When FEMA's map changes, the old one is kept as a "Previous FEMA map" layer. Property pages list the flood risk under each map and say whether it's higher or lower than the current one.

## Build 41 — 2026-12-19 09:35 ET

Property boundaries are now drawn on the map (toggle "Show property boundaries"), and the property page outlines that lot and zooms to fit it. Click inside any lot on the map to see its details. Outlines appear after the next data refresh.

## Build 40 — 2026-12-17 09:45 ET

Added a Showers filter and column (full baths plus 3/4 baths). It replaces the Bathrooms filter, which counted full baths only; an old link with a Bathrooms setting now opens with the same number of showers. The Baths column now lists each kind of bath, like "1 full, 2 3/4, 1 half", and sorting it uses a listing-style total (a 3/4 bath counts as 1, a half bath as 0.5).

## Build 39 — 2026-12-17 09:08 ET

Added a Units (min/max) filter to the sidebar, so you can narrow to single-family homes (max 1) or multi-family properties (min 2). Properties with no unit count on their assessor record are left out whenever the filter is set.

## Build 38 — 2026-10-26 08:28 ET

Added a "My Status" column and filter — see all the properties you've tagged/left notes on at a glance, instead of opening each one individually.

## Build 37 — 2026-10-25 19:19 ET

Added Zillow and Redfin search links to the property page. Zillow links directly (no API key); Redfin falls back to a Google site-search since no reliable direct address-search URL was found for it.

## Build 36 — 2026-10-25 18:53 ET

Moved saved filters from browser-only storage to the shared database — they now sync across your devices like property categorization already does. (Needs one more Firestore rules update — see AGENTS.md.)

## Build 35 — 2026-10-25 18:48 ET

Fixed corrupted square-footage values — decimal values like "1237.5" were being mangled into garbage (e.g. 12375, or far worse for longer decimals) instead of rounded correctly. Affected 269 of 2,579 parcels with sqft data; fixed now.

## Build 34 — 2026-10-25 18:40 ET

The square-footage backfill is complete — 2,579 of 3,020 parcels now have square footage (the rest genuinely have none on record, not missing data).

## Build 33 — 2026-10-25 18:31 ET

Added Square feet and $/Sqft range filters in the sidebar, next to Bathrooms.

## Build 32 — 2026-10-25 18:19 ET

Refreshed square-footage coverage (2,430 of 3,020 parcels now, up from 2,335) as the backfill continues.

## Build 31 — 2026-10-25 18:18 ET

Added saved filters — name and save your current filter combination, apply or remove it later. Saved in your browser only (not synced across devices).

## Build 30 — 2026-10-25 18:14 ET

Added Sq Ft and $/Sqft columns (and to the property detail page) — partial coverage for now since the square-footage backfill from build 10 is still running, improves automatically as it finishes.

## Build 29 — 2026-10-25 18:00 ET

Reordered table columns to lead with what matters most for deciding on a property (status, beds/baths, price, acres, year) — historical/technical fields (owner, sale history, SPAN) now come last.

## Build 28 — 2026-10-25 17:55 ET

Replaced Google Sign-In with silent anonymous auth and one shared database — no sign-in needed to categorize a property anymore. (Needs Anonymous Auth enabled in the Firebase console before it works — see AGENTS.md.)

## Build 27 — 2026-10-25 17:46 ET

Added a "View on Google Street View" link to the property page — opens Google Maps Street View at that exact spot in a new tab. No API key needed.

## Build 26 — 2026-10-25 17:43 ET

Added sign-in (Google) and property categorization — mark a property Interested/Maybe/Rejected/Visited with notes, synced across your devices. The first feature in this app backed by a real database (Firebase) rather than just static files.

## Build 25 — 2026-10-25 17:31 ET

Added a "Find similar properties" button on the detail page — ranks other properties by type, beds/baths/acres/value/year built, and physical proximity (a simple normalized-distance comparison, not a learned model).

## Build 24 — 2026-10-25 17:27 ET

Added a per-property detail page — click any address (in the table or on the map) to see every field we have for that property in one place, plus a small map. Shareable as a link, and comes back with the browser's back button.

## Build 23 — 2026-10-25 15:09 ET

Split sorting and filtering in the column headers: click the small ↕ icon to sort, click the header text itself to open the filter (on the 3 filterable columns). Previously clicking almost anywhere on a header sorted it, which could be confused with opening the filter.

## Build 22 — 2026-10-25 11:32 ET

Added a "Show FEMA flood zones" toggle on the map, showing the actual flood zone shapes (not just which parcels fall in one) — simplified from FEMA's ~7.7MB source to ~350KB so it's a quick optional layer, not a slow default.

## Build 21 — 2026-10-25 11:18 ET

Properties with no mapped flood risk now show "No flood risk" instead of a blank cell — the data was always there (every property defaults to minimal risk), it just wasn't being displayed.

## Build 20 — 2026-10-25 11:15 ET

Combined the two estimate columns/filters (Realtor.com's real estimate and our rough extrapolation) into one — they were always mutually exclusive per property, so having them side by side was confusing. The combined column still shows which kind it is (the rough one stays in italics).

## Build 19 — 2026-10-25 10:35 ET

Added the exact release time to every build heading (previously just the date) — see [#59](https://github.com/chrowe/house-finder/issues/59).

## Build 18 — 2026-10-25 10:33 ET

Moved the Property type, Listing status, and Flood risk filters from the sidebar into dropdown menus on their column headers, with a live count next to each option (Listing status and Flood risk are now multi-select too, like Property type already was).

## Build 17 — 2026-10-25 10:27 ET

Replaced the custom horizontal-scroll slider (build 12) with a persistent native scrollbar — forces it visible even on systems that auto-hide scrollbars (e.g. macOS), with no custom JS needed.

## Build 16 — 2026-10-25 10:21 ET

Added **Our estimate**, a rough value estimate (based on assessed value) for the ~2,000 properties with no real Realtor.com estimate — clearly labeled and kept separate from the real one.

## Build 15 — 2026-10-25 10:18 ET

Base parcel data (owners, addresses, assessed/Grand List values) and flood zones now refresh automatically on a monthly schedule, via a reviewed pull request.

## Build 14 — 2026-10-25 10:17 ET

Added an option to color map points by property type, flood risk, or listing status, with a legend. Also added a "What's new" / Changelog link to the header, always visible (not just inside the update banner).

## Build 13 — 2026-10-25 10:13 ET

Added a changelog, linked from the "new version available" banner.

## Build 12 — 2026-10-25 10:07 ET

Added a horizontal scroll slider below the table, for when there are more columns than fit on screen. (Replaced in build 17.)

## Build 11 — 2026-10-25 10:02 ET

Added a **Flood risk** filter and column, based on FEMA's flood hazard maps.

## Build 10 — 2026-10-25 09:50 ET

Started backfilling square footage for every property (in progress — will show up in a filter once it finishes).

## Build 9 — 2026-10-25 09:42 ET

Recovered assessor data (beds/baths/year built/etc.) for 283 more condo units that previously couldn't be matched.

## Build 8 — 2026-10-25 09:31 ET

A property with no current listing now shows "Not listed" instead of a blank cell, with a filter option for it.

## Build 7 — 2026-10-25 09:30 ET

Clicking a column header to sort now shows an arrow for the active column and direction.

## Build 6 — 2026-10-25 09:28 ET

Update checks are now more responsive — checks every minute, and immediately when you switch back to the tab (was every 5 minutes).

## Build 5 — 2026-10-25 09:24 ET

Added a banner that tells you when a new version of the app is available, with a refresh button.

## Build 4 — 2026-10-25 09:12 ET

Added a "data last updated" date in the header.

## Build 3 — 2026-10-25 08:47 ET

Added listing status and an estimated market value, sourced from Realtor.com.

## Build 2 — 2026-10-25 08:44 ET

Added a "Suggest a feature / report a bug" link in the header.

## Build 1 — 2026-10-25 07:34 ET

Finished the full town-wide assessor scrape — beds/baths/year built/sale history now cover far more of the ~3,020 properties.

## 2026-10-24

- Filter selections are now saved in the page URL, so a filtered view can be bookmarked or shared.
- Property type filter is now multi-select instead of one-at-a-time.
- Added beds, bathrooms, year built, last sale price, and distance-to-downtown filters.
- Added the assessor record-card scraper (bedrooms, bathrooms, year built, sale history).
- **Initial release:** browse and filter every property in Montpelier, VT — table and map views, filterable by assessed value, acreage, property type, and homestead status.
