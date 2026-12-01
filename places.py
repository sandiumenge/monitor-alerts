"""Places: where each search looks, and what the push measures the distance from.

Declared per search in kinds/<name>.json:

  "area":          {"Amsterdam": 15, "Utrecht": 6}
                   search around these public city centres (postcodes in config.json "centers"), radius in km
  "distance_from": ["home_amsterdam", "home_utrecht", "work"]
                   the push shows the distance to the NEAREST of these personal points (and the trip cost in the
                   P score uses it too)

Personal points are private: the ALERT_POINTS secret (GitHub) or data/points.json (gitignored), never in git or in
the run log. Format: [{"name": "home_amsterdam", "lat": …, "lon": …}, …]. Points saved before names existed
([{lat, lon}, {lat, lon}, {lat, lon, work: true}]) are named here: the work point "work", the home nearest
Amsterdam centre "home_amsterdam", the other "home_utrecht".
"""
import json
import math
import os
from pathlib import Path

import hunt

ROOT = Path(__file__).resolve().parent
LABEL = {"home_amsterdam": "home 🏠", "home_utrecht": "Utrecht home 🏠", "work": "work 💼"}
CITY_LL = {"Amsterdam": (52.3731, 4.8926), "Utrecht": (52.0907, 5.1214)}  # public city centres (Dam, Domplein)
ALL = ["home_amsterdam", "home_utrecht", "work"]


def km_between(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def load_points():
    """{name: {lat, lon}} of the personal points."""
    f = ROOT / "data" / "points.json"
    raw = os.environ.get("ALERT_POINTS", "").strip() or (f.read_text(encoding="utf-8") if f.exists() else "")
    try:
        pts = json.loads(raw) if raw else []
    except ValueError:
        return {}
    out = {p["name"]: p for p in pts if p.get("name")}
    homes = [p for p in pts if not p.get("name") and not p.get("work")]
    for p in pts:
        if not p.get("name") and p.get("work"):
            out.setdefault("work", p)
    if homes:
        ams = dict(zip(("lat", "lon"), CITY_LL["Amsterdam"]))
        homes.sort(key=lambda p: km_between(p, ams))
        out.setdefault("home_amsterdam", homes[0])
        if len(homes) > 1:
            out.setdefault("home_utrecht", homes[1])
    return out


POINTS = load_points()


def area(K):
    """{city: radius km} this search looks around (kinds/<name>.json "area"; default config.json radius_by_center)."""
    a = K.cfg.get("area")
    if a:
        return a
    return {c: hunt.CFG.get("radius_by_center", {}).get(c, hunt.CFG["radius_km"]) for c in hunt.CFG["centers"]}


def distance_from(K):
    return K.cfg.get("distance_from") or ALL


def distance(r, K):
    """(km, point name) to the nearest point the search measures from; (Marktplaats' km to the search centre, None)
    when the listing has no coordinates or no points are configured."""
    pts = [(n, POINTS[n]) for n in distance_from(K) if n in POINTS]
    if r.get("lat") is None or r.get("lon") is None or not pts:
        return (r.get("km") or 0), None
    return min(((km_between(r, p), n) for n, p in pts), key=lambda x: x[0])
