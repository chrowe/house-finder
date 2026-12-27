"""Join listings.json (Realtor.com data via HomeHarvest) onto data.json by
normalized street address (there's no shared ID between the two sources).
Overwrites data.json in place. Run after merge.py.
"""
import json, re
from datetime import date, datetime, timedelta, timezone

SUFFIX_MAP = {"TERR": "TER", "LANE": "LN", "WY": "WAY", "HILL": "HL"}
KNOWN_SUFFIXES = {"ST", "RD", "DR", "AVE", "TER", "TERR", "LN", "LANE", "CIR", "WAY",
                   "WY", "PL", "CT", "HTS", "HL", "HILL", "ROW", "HOLW", "GRN"}

def normalize_addr(s):
    toks = re.sub(r"[^A-Z0-9 ]", " ", (s or "").upper()).split()
    if not toks:
        return ""
    # VCGI appends a trailing unit number after the street suffix (e.g. "...ST 2") — drop it for matching
    if len(toks) >= 3 and toks[-1].isdigit() and toks[-2] in KNOWN_SUFFIXES:
        toks = toks[:-1]
    if len(toks) >= 2 and toks[-1] in SUFFIX_MAP:
        toks[-1] = SUFFIX_MAP[toks[-1]]
    return " ".join(toks)

def high_list_price(r):
    """Highest price a home was listed at in the run-up to its last sale, from
    Realtor.com's price history, or None if the history doesn't say.

    Walks back from the sale and stops at the previous sale or at a gap of over
    a year with no listing activity, so a home pulled in the fall and relisted
    cheaper in the spring counts as one attempt to sell, but an unrelated
    listing from years earlier doesn't.
    """
    if not r.get("last_sold_date"):
        return None
    sold = date.fromisoformat(str(r["last_sold_date"])[:10])
    history = [e for e in (r.get("property_history") or []) if e.get("date")]
    is_rent = lambda e: "rent" in (e.get("event_name") or "").lower()
    rentals = {e.get("source_listing_id") for e in history if is_rent(e)} - {None}
    events = sorted(((date.fromisoformat(str(e["date"])[:10]), e) for e in history
                     if not is_rent(e) and e.get("source_listing_id") not in rentals),
                    key=lambda x: x[0], reverse=True)
    # Some rental events are just "Price Changed"; a monthly rent is far below any
    # plausible asking price for the same home.
    floor = (r.get("sold_price") or 0) / 4
    prices, prev = [], sold
    for day, e in events:
        if day > sold:
            continue
        name = (e.get("event_name") or "").lower()
        if "sold" in name:
            # The same sale is often recorded twice (MLS and deed), weeks apart.
            if sold - day <= timedelta(days=60):
                continue
            break
        if prev - day > timedelta(days=365):
            break
        prev = day
        if (e.get("price") or 0) > floor and ("list" in name or "price" in name) and "removed" not in name:
            prices.append(e["price"])
    if not prices:
        return None
    # list_price is the final asking price only while the sale is the latest event;
    # on a home that's back on the market it belongs to the new listing.
    if r.get("status") == "SOLD" and r.get("list_price"):
        prices.append(r["list_price"])
    return max(prices)

def main():
    parcels = json.load(open("data.json"))
    listings = json.load(open("listings.json"))

    by_addr = {}
    for r in listings:
        key = normalize_addr(r["street"])
        if key:
            by_addr[key] = r

    matched = 0
    for p in parcels:
        r = by_addr.get(normalize_addr(p.get("E911ADDR")))
        if not r:
            continue
        matched += 1
        p["mktStatus"] = r.get("status")
        p["mktListPrice"] = r.get("list_price")
        p["mktSoldPrice"] = r.get("sold_price")
        p["mktEstValue"] = r.get("estimated_value")
        p["mktUrl"] = r.get("property_url")
        # A run where Realtor.com withheld the price history shouldn't erase what
        # an earlier run found for the same sale.
        high = high_list_price(r)
        if high is not None or p.get("mktSoldDate") != r.get("last_sold_date"):
            p["mktHighListPrice"] = high
        p["mktSoldDate"] = r.get("last_sold_date")

    json.dump(parcels, open("data.json", "w"), separators=(",", ":"))
    json.dump({"lastUpdated": datetime.now(timezone.utc).isoformat()}, open("meta.json", "w"))
    print(f"matched {matched} of {len(parcels)} parcels to a Realtor.com listing record")

if __name__ == "__main__":
    main()
