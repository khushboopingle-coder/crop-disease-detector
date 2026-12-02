"""'Where to buy near me': agro shops / Krishi Seva Kendras / fertilizer shops near the farmer,
from OpenStreetMap (Overpass API, free). Only the rounded location (about 100 m) is sent.
If none are found within 10 km, the nearest Krishi Vigyan Kendra (KVK) is shown instead.
"""
import math
import re
from functools import lru_cache

import requests

# (url, seconds to wait) — the public servers can be slow when busy
ENDPOINTS = (("https://overpass-api.de/api/interpreter", 80), ("https://overpass.private.coffee/api/interpreter", 40))
HEADERS = {"User-Agent": "KrushiGuard-KisanMitra/1.0 (farming assistant; OpenStreetMap Overpass)"}
SHOP_TAGS = "agrarian|farm|garden_centre|fertilizer|agricultural|seeds|agricultural_supplies"
NAME_RX = ("krishi seva|krushi seva|kisan seva|agro|fertili[sz]er|seeds|beej|khat bhandar|pesticide|agri ",
           "कृषी सेवा|कृषि सेवा|कृषी केंद्र|कृषि केंद्र|खत|बीज|बियाणे|ॲग्रो|एग्रो|अ‍ॅग्रो")
KVK_RX = "krishi vigyan kendra|krishi vigyan|kvk|कृषी विज्ञान केंद्र|कृषि विज्ञान केंद्र"


def km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _overpass(query):
    last = None
    for url, wait in ENDPOINTS:
        try:
            r = requests.post(url, data={"data": query}, headers=HEADERS, timeout=wait)
            r.raise_for_status()
            return r.json().get("elements", [])
        except Exception as e:
            last = e
    raise RuntimeError(f"OpenStreetMap search failed: {last}")


def _place(el, lat, lon):
    tags = el.get("tags", {})
    y = el.get("lat") or el.get("center", {}).get("lat")
    x = el.get("lon") or el.get("center", {}).get("lon")
    if y is None or x is None:
        return None
    name = tags.get("name") or tags.get("name:en") or tags.get("name:mr") or tags.get("brand") or ""
    addr = ", ".join(v for v in (tags.get("addr:street"), tags.get("addr:city") or tags.get("addr:village")) if v)
    return {"name": name, "lat": y, "lon": x, "km": round(km(lat, lon, y, x), 1), "addr": addr,
            "phone": tags.get("phone") or tags.get("contact:phone") or "",
            "maps": f"https://www.google.com/maps/search/?api=1&query={y:.6f},{x:.6f}"}


def _is_agro(tags):
    if re.fullmatch(SHOP_TAGS, tags.get("shop", "")):
        return True
    name = " ".join(tags.get(k, "") for k in ("name", "name:en", "name:mr", "name:hi"))
    return bool(re.search("|".join(NAME_RX), name, re.I))


@lru_cache(maxsize=256)
def _near(lat, lon, radius_m=10000):
    # light query: every shop / office within 10 km (tags only), then keep the agro ones here
    q = f"""[out:json][timeout:25];
nwr(around:{radius_m},{lat},{lon})["shop"];
out tags center;"""
    out, seen = [], set()
    for el in _overpass(q):
        if not _is_agro(el.get("tags", {})):
            continue
        p = _place(el, lat, lon)
        if not p:
            continue
        if not p["name"]:
            p["name"] = "Agro shop"
        key = (p["name"].lower(), round(p["lat"], 3), round(p["lon"], 3))
        if key in seen:
            continue
        seen.add(key)
        out.append(p)
    return tuple(sorted(out, key=lambda p: p["km"])[:12])


@lru_cache(maxsize=256)
def _kvk(lat, lon, radius_m=80000):
    q = f"""[out:json][timeout:40];
nwr(around:{radius_m},{lat},{lon})["name"~"Vigyan|KVK"];
out tags center 30;"""
    found = [p for p in (_place(el, lat, lon) for el in _overpass(q)) if p and p["name"]]
    found = [p for p in found if re.search(KVK_RX, p["name"], re.I)]
    return tuple(sorted(found, key=lambda p: p["km"])[:3])


def kvk_search_link(lat, lon):
    """Google Maps search for Krishi Vigyan Kendras around the farmer (many KVKs are not on OpenStreetMap)."""
    return f"https://www.google.com/maps/search/krishi+vigyan+kendra/@{lat:.4f},{lon:.4f},10z"


def maps_search_link(lat, lon):
    """Backup when the map server is busy: Google Maps search for agro shops around the farmer."""
    return f"https://www.google.com/maps/search/krishi+seva+kendra+agro+fertilizer+shop/@{lat:.4f},{lon:.4f},13z"


def where_to_buy(lat, lon):
    """{'shops': [...within 10 km...], 'kvk': [...nearest KVKs if no shops...]}"""
    lat, lon = round(float(lat), 3), round(float(lon), 3)      # about 100 m: enough to find shops
    shops = list(_near(lat, lon))
    kvk = []
    if not shops:
        try:
            kvk = list(_kvk(lat, lon))
        except Exception:
            kvk = []
    return {"shops": shops, "kvk": kvk, "maps": maps_search_link(lat, lon), "kvk_maps": kvk_search_link(lat, lon)}
