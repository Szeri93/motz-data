#!/usr/bin/env python3
"""Kafelki punktów po drodze dla motz.

Wejście (stdin): GeoJSON Sequence z `osmium export` (punkty i obrysy).
Wyjście: site/t/<lat10>_<lon10>.csv — kafelek 0,1° × 0,1°, wiersze rozdzielone tabulatorem:
    lat  lon  typ  nazwa  godziny_otwarcia
typ: S sklep, F stacja paliw, W woda pitna, N nocleg, R restauracja/bar/kawiarnia, M miasto/miasteczko (5. kolumna = liczba mieszkańców).
Kafelek większy niż LIMIT jest dzielony na 4 (plik zawiera wtedy tylko "#split", a dane są w <nazwa>_0..3.csv).
Karoo przyjmuje najwyżej 100 KB odpowiedzi, stąd limit.
"""
import sys, json, math, os, collections, datetime

LIMIT = 90_000
OUT = sys.argv[1] if len(sys.argv) > 1 else "site"

def kind(t):
    a, s, tr = t.get("amenity"), t.get("shop"), t.get("tourism")
    if a == "fuel": return "F"
    if a == "drinking_water": return "W"
    if a in ("restaurant", "fast_food", "cafe"): return "R"
    if t.get("place") in ("city", "town"): return "M"
    if s in ("supermarket", "convenience", "bakery"): return "S"
    if tr in ("hotel", "guest_house", "hostel", "motel", "alpine_hut", "wilderness_hut", "apartment"): return "N"
    return None

def centroid(g):
    t, c = g["type"], g["coordinates"]
    if t == "Point": return c[1], c[0]
    pts = []
    def walk(x):
        if isinstance(x[0], (int, float)): pts.append(x)
        else:
            for y in x: walk(y)
    walk(c)
    return sum(p[1] for p in pts) / len(pts), sum(p[0] for p in pts) / len(pts)

def clean(s): return (s or "").replace("\t", " ").replace("\n", " ").strip()[:60]

tiles = collections.defaultdict(list); n = 0
for line in sys.stdin:
    line = line.strip().lstrip("\x1e")
    if not line: continue
    f = json.loads(line); p = f.get("properties") or {}
    k = kind(p)
    if not k or not f.get("geometry"): continue
    lat, lon = centroid(f["geometry"])
    name = clean(p.get("name") or p.get("brand"))
    extra = clean(p.get("population")) if k == "M" else clean(p.get("opening_hours"))
    row = f"{lat:.5f}\t{lon:.5f}\t{k}\t{name}\t{extra}\n"
    tiles[(math.floor(lat * 10), math.floor(lon * 10))].append((lat, lon, row)); n += 1

os.makedirs(f"{OUT}/t", exist_ok=True)
lat_min = lon_min = 1e9; lat_max = lon_max = -1e9; big = 0
for (la, lo), rows in tiles.items():
    lat_min, lat_max = min(lat_min, la), max(lat_max, la); lon_min, lon_max = min(lon_min, lo), max(lon_max, lo)
    name = f"{OUT}/t/{la}_{lo}"
    body = "".join(r for _, _, r in rows)
    if len(body.encode()) <= LIMIT:
        open(name + ".csv", "w").write(body); continue
    big += 1
    open(name + ".csv", "w").write("#split\n")
    for q in range(4):   # 0: SW, 1: SE, 2: NW, 3: NE (0,05°)
        sub = [r for la2, lo2, r in rows if (math.floor(la2 * 20) % 2) * 2 + (math.floor(lo2 * 20) % 2) == q]
        sb = "".join(sub).encode()[:LIMIT].decode(errors="ignore")
        open(f"{name}_{q}.csv", "w").write(sb[: sb.rfind("\n") + 1])

meta = {"version": datetime.date.today().isoformat(), "tile_deg": 0.1, "points": n, "tiles": len(tiles), "split": big,
        "countries": [c for c in os.environ.get("COUNTRIES", "").split() if c],
        "bbox": [lat_min / 10, lon_min / 10, (lat_max + 1) / 10, (lon_max + 1) / 10],
        "source": "© OpenStreetMap contributors, ODbL"}
json.dump(meta, open(f"{OUT}/meta.json", "w"), indent=1)
print(json.dumps(meta))
