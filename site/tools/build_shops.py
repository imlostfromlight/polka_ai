"""Real shops of a few blocks of central Almaty and their catchment areas, for the map tab.

Shops come from Overture Maps places (built on OpenStreetMap and other open sources). The case data has no
addresses, so we know nothing about these shops' sales: the site forecasts them from their type and surroundings.

    pip install pyarrow shapely
    python site/tools/build_shops.py            # downloads places once into site/tools/cache/
"""

import json
import math
from pathlib import Path

import pyarrow.compute as pc
import pyarrow.dataset as ds
import pyarrow.fs as fs
import pyarrow.parquet as pq
from shapely import wkb
from shapely.geometry import LineString, MultiPoint, Point, Polygon
from shapely.ops import unary_union, voronoi_diagram

HERE = Path(__file__).resolve().parent
PUBLIC = HERE.parent / "public"
CACHE = HERE / "cache" / "places.parquet"
RELEASE = "2026-11-18.0"

# The area: about 1.6 x 1.6 km between Abylai Khan, Zhibek Zholy, Dostyk and Kabanbai Batyr.
BOX = (76.936, 43.248, 76.956, 43.262)
LAT0 = 43.255
KX, KY = 111320 * math.cos(math.radians(LAT0)), 110540

TYPE = {
    "grocery_store": "продуктовый", "food_and_beverage_store": "продуктовый", "produce_store": "продуктовый",
    "convenience_store": "магазин у дома", "liquor_store": "магазин у дома", "beer_wine_spirits_store": "магазин у дома",
    "candy_store": "магазин у дома", "tobacco_shop": "киоск", "gas_station": "АЗС", "fueling_station": "АЗС",
    "superstore": "супермаркет", "cafe": "кафе", "coffee_shop": "кафе",
}
CHAINS = ("small", "magnum", "galmart", "рамстор", "ramstor", "froot", "anvar", "toimart", "interfood", "eurospar", "spar")
NOT_FOOD = ("iqos", "фарфор", "coffeemag", "vape")
# How far people walk to each kind of shop: about 2 minutes to a kiosk, 5 minutes (400 m) to a corner shop,
# 10 minutes (800 m) to a supermarket. Then each catchment is cut by nearer competitors and by big roads.
WALK = {"киоск": 150, "кафе": 250, "магазин у дома": 300, "продуктовый": 400, "АЗС": 500, "сеть": 500, "супермаркет": 800}
TIER = {"супермаркет": "big", "сеть": "store", "продуктовый": "store", "магазин у дома": "store", "киоск": "store", "АЗС": "store", "кафе": "cafe"}


def to_m(x, y):
    return ((x - BOX[0]) * KX, (y - LAT0) * KY)


def to_deg(x, y):
    return (round(BOX[0] + x / KX, 6), round(LAT0 + y / KY, 6))


def download():
    s3 = fs.S3FileSystem(anonymous=True, region="us-west-2")
    d = ds.dataset(f"overturemaps-us-west-2/release/{RELEASE}/theme=places/type=place/", filesystem=s3, format="parquet")
    pad = 0.01
    f = ((pc.field("bbox", "xmin") > BOX[0] - pad) & (pc.field("bbox", "xmax") < BOX[2] + pad)
         & (pc.field("bbox", "ymin") > BOX[1] - pad) & (pc.field("bbox", "ymax") < BOX[3] + pad))
    t = d.to_table(filter=f, columns=["id", "names", "taxonomy", "confidence", "geometry", "addresses", "operating_status"])
    CACHE.parent.mkdir(exist_ok=True)
    pq.write_table(t, CACHE)


def shops():
    out = []
    for r in pq.read_table(CACHE).to_pylist():
        kind = (r["taxonomy"] or {}).get("primary")
        name = ((r["names"] or {}).get("primary") or "").strip()
        if kind not in TYPE or (r["confidence"] or 0) < 0.5 or r["operating_status"] not in (None, "open"):
            continue
        if not name or any(w in name.lower() for w in NOT_FOOD):
            continue
        g = wkb.loads(r["geometry"])
        t = TYPE[kind]
        if "супермаркет" in name.lower() or "supermarket" in name.lower():
            t = "супермаркет"
        if any(c in name.lower() for c in CHAINS):
            t = "сеть"
        addr = ((r["addresses"] or [{}])[0] or {}).get("freeform") or ""
        p = Point(to_m(g.x, g.y))
        # the same shop listed twice by different sources: keep one
        if any(o["name"].lower()[:8] == name.lower()[:8] and o["pt"].distance(p) < 80 for o in out):
            continue
        out.append({"id": r["id"][:12], "name": name, "type": t, "addr": addr, "pt": p, "lng": round(g.x, 6), "lat": round(g.y, 6),
                    "inside": BOX[0] <= g.x <= BOX[2] and BOX[1] <= g.y <= BOX[3]})
    return out


def catchments(items, geo):
    def roads(level):
        return unary_union([LineString([to_m(*p) for p in line]) for c, line in geo["roads"] if c >= level and len(line) > 1]).buffer(12)
    # people rarely cross a wide avenue for a corner shop or a cafe, but they do for a supermarket
    barriers = {"big": roads(3), "store": roads(2), "cafe": roads(2)}
    for tier in ("big", "store", "cafe"):
        # a corner shop loses buyers to every shop nearby, a supermarket only to other supermarkets
        rivals = [o for o in items if TIER[o["type"]] == tier or (tier == "store" and TIER[o["type"]] == "big")]
        mine = [o for o in items if TIER[o["type"]] == tier]
        if not mine:
            continue
        cells = voronoi_diagram(MultiPoint([o["pt"] for o in rivals]), envelope=Point(0, 0).buffer(20000)) if len(rivals) > 1 else None
        for o in mine:
            area = o["pt"].buffer(WALK[o["type"]], 32)
            if cells is not None:
                area = area.intersection(next(c for c in cells.geoms if c.contains(o["pt"])))
            cut = area.difference(barriers[tier])
            parts = list(getattr(cut, "geoms", [cut]))
            near = min(parts, key=lambda q: q.distance(o["pt"])) if parts and not cut.is_empty else area
            o["zone"] = near.simplify(4)


def count(o, geo):
    z = o["zone"]
    c = {k: 0 for k in ("school", "kinder", "uni", "office", "pet", "home")}
    for k, x, y, *_ in geo["pois"]:
        if k in c and z.contains(Point(to_m(x, y))):
            c[k] += 1
    for k, ring in geo["buildings"]:
        if k in ("home", "house") and z.contains(Point(to_m(*ring[0]))):
            c["home"] += 1
    big = [LineString([to_m(*p) for p in line]) for k, line in geo["roads"] if k >= 2 and len(line) > 1]
    c["road"] = int(any(r.distance(o["pt"]) < 40 for r in big))
    return c


def main():
    if not CACHE.exists():
        download()
    geo = json.loads((PUBLIC / "almaty.json").read_text())
    items = shops()
    catchments(items, geo)
    rows = []
    for o in items:
        if not o["inside"]:
            continue  # shops just outside the box only cut the catchments of shops inside it
        ring = [to_deg(x, y) for x, y in (o["zone"].exterior.coords if isinstance(o["zone"], Polygon) else max(o["zone"].geoms, key=lambda q: q.area).exterior.coords)]
        rows.append({"id": o["id"], "name": o["name"], "type": o["type"], "addr": o["addr"], "lng": o["lng"], "lat": o["lat"],
                     "zone": ring, "zone_m2": round(o["zone"].area), "walk": WALK[o["type"]], "around": count(o, geo)})
    out = {"box": BOX, "release": RELEASE, "shops": rows}
    (PUBLIC / "real_shops.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    from collections import Counter
    print(len(rows), Counter(r["type"] for r in rows))


if __name__ == "__main__":
    main()
