"""Fetch FEMA National Flood Hazard Layer (NFHL) "Flood Hazard Zones" polygons
for Montpelier's bounding box and save as GeoJSON-ish rings, for #6.

Source: FEMA's public ArcGIS REST service (confirmed live, not a third-party
mirror): https://hazards.fema.gov/arcgis/rest/services/public/NFHL/MapServer/28

Fields used:
  FLD_ZONE   - letter zone code (A, AE, X, D, ...)
  ZONE_SUBTY - subtype, e.g. "FLOODWAY", "0.2 PCT ANNUAL CHANCE FLOOD HAZARD"
  SFHA_TF    - "T"/"F": whether this is a Special Flood Hazard Area (the
               regulatory 1%-annual-chance floodplain lenders require flood
               insurance for)

Writes, for the effective (current) map:
  flood_zones.json      - full-precision geometry, gitignored (regenerable
                           pipeline input for merge_flood.py's point-in-
                           polygon classification; keep this at full
                           precision so classifications near a zone
                           boundary don't silently shift).
  flood_zones_map.json  - simplified (Douglas-Peucker) + coordinate-rounded,
                           committed, served to the browser for the optional
                           "show flood zones" map layer (#68). Full-precision
                           geometry was ~7.7MB/198k points - way too heavy to
                           ship for a visual overlay; simplifying to ~11m
                           tolerance cuts that to ~350KB with no visible
                           difference at town zoom levels.

Also writes flood_layers.json, the list of flood map layers the browser
offers as separate toggles, so a new FEMA map never hides the old one:
  - "current": the effective map above.
  - "pending"/"preliminary": FEMA's not-yet-effective maps for the area, from
    its PrelimPending services, written to flood_zones_<kind>_map.json when
    FEMA has any for Montpelier.
  - "previous": each earlier effective map. When FEMA's effective map changes,
    the old flood_zones_map.json is copied to flood_zones_history/ first.

Usage: python3 flood.py
Fast, ~1 request (131 polygons for Montpelier, well under the 2000-record
server cap) - safe to rerun anytime, no rate limit concerns like enrich.py.
"""
import json, math, os, urllib.request, urllib.parse
from datetime import datetime, timezone

URL = "https://hazards.fema.gov/arcgis/rest/services/public/NFHL/MapServer/28/query"
# Montpelier parcel bounding box (from data.json), +0.01 deg buffer.
BBOX = {"xmin": -72.62, "ymin": 44.225, "xmax": -72.516, "ymax": 44.321, "spatialReference": {"wkid": 4326}}
SIMPLIFY_TOLERANCE = 0.0001  # degrees, ~11m at this latitude

def perp_dist(p, a, b):
    if a == b:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    x1, y1 = a; x2, y2 = b; x0, y0 = p
    num = abs((x2 - x1) * (y0 - y1) - (x0 - x1) * (y2 - y1))
    den = math.hypot(x2 - x1, y2 - y1)
    return num / den

def simplify_ring(points, eps):
    """Douglas-Peucker. Pure stdlib since this project avoids extra deps
    where it reasonably can (no shapely/numpy for one script)."""
    if len(points) < 3:
        return points
    a, b = points[0], points[-1]
    idx, dmax = 0, 0
    for i in range(1, len(points) - 1):
        d = perp_dist(points[i], a, b)
        if d > dmax:
            idx, dmax = i, d
    if dmax > eps:
        left = simplify_ring(points[:idx + 1], eps)
        right = simplify_ring(points[idx:], eps)
        return left[:-1] + right
    return [a, b]

# Extra FEMA map editions shown as their own toggleable map layers, beside
# the effective map. FEMA publishes not-yet-effective maps in a separate
# folder of the same ArcGIS server: "Preliminary" (released for review and
# appeal) and "Pending" (final, waiting for its effective date). Neither is
# needed for the effective map to refresh, so a failure here is logged and
# skipped, never fatal. The layer is found by name rather than a hardcoded
# id, since FEMA's layer numbering differs between these services.
SERVICE_ROOT = "https://hazards.fema.gov/arcgis/rest/services"
EXTRA_EDITIONS = [
    ("pending", "Pending FEMA map (not yet in effect)", "PrelimPending/Pending_NFHL"),
    ("preliminary", "Preliminary FEMA map (draft, under review)", "PrelimPending/Prelim_NFHL"),
]
# Effective date of the current map = latest FIRM panel effective date in
# the bbox (NFHL layer 3, "FIRM Panels"). Only used to label the layer.
PANELS_URL = "https://hazards.fema.gov/arcgis/rest/services/public/NFHL/MapServer/3/query"
LAYERS_FILE = "flood_layers.json"
HISTORY_DIR = "flood_zones_history"

def get_json(url, params):
    params = dict(params, f="json")
    with urllib.request.urlopen(url + "?" + urllib.parse.urlencode(params), timeout=60) as r:
        d = json.load(r)
    if "error" in d:
        raise RuntimeError(d["error"])
    return d

def bbox_params(**extra):
    return dict({
        "where": "1=1",
        "geometry": json.dumps(BBOX),
        "geometryType": "esriGeometryEnvelope",
        "spatialRel": "esriSpatialRelIntersects",
        "inSR": 4326,
        "outSR": 4326,
    }, **extra)

def fetch_zones(url):
    d = get_json(url, bbox_params(outFields="FLD_ZONE,ZONE_SUBTY,SFHA_TF", returnGeometry="true"))
    return [{"zone": f["attributes"]["FLD_ZONE"], "subty": f["attributes"]["ZONE_SUBTY"],
             "sfha": f["attributes"]["SFHA_TF"] == "T", "rings": f["geometry"]["rings"]}
            for f in d.get("features", [])]

def simplify(zones):
    return [{
        "zone": z["zone"], "subty": z["subty"], "sfha": z["sfha"],
        "rings": [[[round(x, 5), round(y, 5)] for x, y in simplify_ring(r, SIMPLIFY_TOLERANCE)]
                  for r in z["rings"]],
    } for z in zones]

def effective_date():
    """Latest FIRM panel effective date in the bbox, as YYYY-MM-DD, or None."""
    try:
        d = get_json(PANELS_URL, bbox_params(outFields="EFF_DATE", returnGeometry="false"))
        ms = [f["attributes"]["EFF_DATE"] for f in d.get("features", []) if f["attributes"].get("EFF_DATE")]
        if ms:
            return datetime.fromtimestamp(max(ms) / 1000, timezone.utc).date().isoformat()
    except Exception as e:
        print(f"couldn't read FIRM panel effective date: {e}")
    return None

def find_zone_layer(service):
    d = get_json(f"{SERVICE_ROOT}/{service}/MapServer", {})
    for layer in d.get("layers", []):
        if "flood hazard zone" in layer["name"].lower():
            return f"{SERVICE_ROOT}/{service}/MapServer/{layer['id']}/query"
    return None

def canonical(zones):
    # FEMA doesn't promise a stable feature order, so a reordered response
    # alone must not count as a new map edition.
    return sorted(json.dumps(z, sort_keys=True) for z in zones)

def load_json(path, default):
    try:
        return json.load(open(path))
    except (FileNotFoundError, ValueError):
        return default

def main():
    today = datetime.now(timezone.utc).date().isoformat()
    old_layers = {l["id"]: l for l in load_json(LAYERS_FILE, [])}
    old_current = old_layers.get("current", {})
    layers = []

    zones = fetch_zones(URL)
    json.dump(zones, open("flood_zones.json", "w"), separators=(",", ":"))
    simplified = simplify(zones)

    # Keep the map being replaced. If FEMA changed the effective map since the
    # last run, the committed flood_zones_map.json is the previous edition:
    # copy it into flood_zones_history/ before overwriting, so it stays
    # viewable as its own layer instead of disappearing.
    previous = load_json("flood_zones_map.json", None)
    if previous is not None and canonical(previous) != canonical(simplified):
        os.makedirs(HISTORY_DIR, exist_ok=True)
        path = f"{HISTORY_DIR}/flood_zones_map_until_{today}.json"
        json.dump(previous, open(path, "w"), separators=(",", ":"))
        since = old_current.get("effective")
        old_layers[f"until-{today}"] = {
            "id": f"until-{today}", "kind": "previous", "file": path,
            "label": f"Previous FEMA map ({'effective ' + since + ' to ' if since else 'until '}{today})",
            "effective": since, "replaced": today,
        }
        print(f"effective map changed - previous edition kept in {path}")
    json.dump(simplified, open("flood_zones_map.json", "w"), separators=(",", ":"))

    eff = effective_date() or old_current.get("effective")
    layers.append({"id": "current", "kind": "current", "file": "flood_zones_map.json",
                   "label": f"Current FEMA map{' (effective ' + eff + ')' if eff else ''}",
                   "effective": eff})
    print(f"{len(zones)} effective flood zone polygons")

    for edition, label, service in EXTRA_EDITIONS:
        path = f"flood_zones_{edition}_map.json"
        try:
            url = find_zone_layer(service)
            extra = fetch_zones(url) if url else []
        except Exception as e:
            # Keep the last good copy, if any, rather than dropping the layer
            # because of one failed request.
            print(f"{edition}: skipped ({e})")
            if edition in old_layers and os.path.exists(path):
                layers.append(old_layers[edition])
            continue
        if extra:
            json.dump(simplify(extra), open(path, "w"), separators=(",", ":"))
            layers.append({"id": edition, "kind": edition, "file": path, "label": label, "fetched": today})
        elif os.path.exists(path):
            # Gone from FEMA's service: became effective (now the current
            # map) or was withdrawn. Either way it's no longer a separate map.
            os.remove(path)
        print(f"{edition}: {len(extra)} flood zone polygons")

    layers += sorted((l for l in old_layers.values() if l["kind"] == "previous"),
                     key=lambda l: l["replaced"], reverse=True)
    json.dump(layers, open(LAYERS_FILE, "w"), indent=1)

if __name__ == "__main__":
    main()
