#!/usr/bin/env python3
"""Warstwa nawierzchni dla motz: komórki ~110 m (0,001° × 0,0015°), w których jest droga nieutwardzona.

Wejście (stdin): GeoJSON Sequence linii z `osmium export` (drogi polne/leśne i drogi z surface=…).
Wyjście: site/s/<lat10>_<lon10>.txt — mapa bitowa 100 × 67 komórek (bit nr wiersz × 67 + kolumna, od najmłodszego
bitu bajtu), zapisana base64 (~1,1 KB na kafelek). Uruchamiane po kolei dla każdego kraju: dopisuje do istniejących plików. Drogi bez znacznika surface (poza track/path) traktujemy jak utwardzone.
"""
import sys, json, math, os, collections, base64

OUT = sys.argv[1] if len(sys.argv) > 1 else "site"
ROWS, COLS = 100, 67          # 0,1° / 0,001° i 0,1° / 0,0015°
PAVED = {"asphalt", "paved", "concrete", "concrete:plates", "concrete:lanes", "paving_stones", "sett", "metal", "wood", "chipseal", "bricks"}
UNPAVED = {"unpaved", "gravel", "fine_gravel", "compacted", "dirt", "ground", "earth", "grass", "sand", "mud", "pebblestone", "rock", "woodchips", "grass_paver", "unhewn_cobblestone", "cobblestone"}

def unpaved(p):
    s = (p.get("surface") or "").split(";")[0]
    if s in PAVED: return False
    if s in UNPAVED: return True
    hw = p.get("highway")
    if hw == "track": return p.get("tracktype") != "grade1"
    return hw in ("path", "bridleway")

cells = collections.defaultdict(set); n = 0
def mark(lat, lon):
    la, lo = math.floor(lat * 10), math.floor(lon * 10)
    r = min(ROWS - 1, int((lat * 10 - la) * ROWS)); c = min(COLS - 1, int((lon * 10 - lo) * COLS))
    cells[(la, lo)].add(r * COLS + c)

for line in sys.stdin:
    line = line.strip().lstrip("\x1e")
    if not line: continue
    f = json.loads(line); g = f.get("geometry") or {}
    if g.get("type") != "LineString" or not unpaved(f.get("properties") or {}): continue
    pts = g["coordinates"]; n += 1
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        steps = max(1, int(max(abs(y2 - y1) / 0.0005, abs(x2 - x1) / 0.0007)))
        for k in range(steps + 1):
            t = k / steps; mark(y1 + (y2 - y1) * t, x1 + (x2 - x1) * t)

os.makedirs(f"{OUT}/s", exist_ok=True)
NB = (ROWS * COLS + 7) // 8
for (la, lo), cs in cells.items():
    path = f"{OUT}/s/{la}_{lo}.txt"
    bits = bytearray(NB)
    if os.path.exists(path):   # kafelek na granicy krajów: dopisz do tego, co zapisał poprzedni kraj
        bits = bytearray(base64.b64decode(open(path).read().strip()))
    for i in cs: bits[i >> 3] |= 1 << (i & 7)
    open(path, "w").write(base64.b64encode(bytes(bits)).decode())
print(json.dumps({"surface_ways": n, "surface_tiles": len(cells)}))
