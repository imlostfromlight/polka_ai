import pyarrow.parquet as pq, json, collections
from shapely import wkb
from shapely.geometry import mapping
p = pq.read_table('places.parquet').to_pylist()
tax = collections.Counter((r['taxonomy'] or {}).get('primary') for r in p)
print([k for k in tax if k and any(s in k for s in ('school','kinder','preschool','child','pet','vet','park','office','bus'))])
KIND = {}
for k in tax:
    if not k: continue
    if k in ('elementary_school','high_school','middle_school','school','primary_school','secondary_school','private_school','public_school'): KIND[k]='school'
    elif any(s in k for s in ('kindergarten','preschool','child_care','day_care')): KIND[k]='kinder'
    elif k in ('pet_store','pet_groomer','pet_boarding','pet_breeder','veterinarian','animal_or_pet_service','dog_park'): KIND[k]='pet'
    elif k in ('corporate_or_business_office','office','coworking_space','b2b_office_and_professional_service','government_office','bank_or_credit_union','financial_service'): KIND[k]='office'
    elif k in ('college_university','educational_research_institute','university'): KIND[k]='uni'
    elif k in ('bus_station','train_station','metro_station','transportation','public_transportation'): KIND[k]='transit'
r5 = lambda v: round(v, 5)
pois = []
for r in p:
    k = KIND.get((r['taxonomy'] or {}).get('primary'))
    if not k: continue
    g = wkb.loads(r['geometry'])
    pois.append([k, r5(g.x), r5(g.y), (r['names'] or {}).get('primary') or ''])
b = pq.read_table('buildings.parquet').to_pylist()
blds = []
for r in b:
    c = r['class']
    g = wkb.loads(r['geometry'])
    cls = {'apartments':'home','residential':'home','house':'house','detached':'house','school':'school','kindergarten':'kinder','office':'office','commercial':'office','retail':'retail','university':'uni','college':'uni'}.get(c, 'other')
    if cls in ('school','kinder','uni') :
        pois.append([cls, r5(g.centroid.x), r5(g.centroid.y), ''])
    if cls == 'uni': cls = 'school'
    if cls == 'other' and g.area < 2e-8: continue
    poly = g if g.geom_type == 'Polygon' else max(g.geoms, key=lambda x: x.area)
    poly = poly.simplify(0.00002)
    blds.append([cls, [[r5(x), r5(y)] for x, y in poly.exterior.coords]])
t = pq.read_table('transportation.parquet').to_pylist()
keep = {'primary':3,'secondary':2,'tertiary':1,'residential':0,'living_street':0,'unclassified':0}
roads = []
for r in t:
    if r['class'] not in keep: continue
    g = wkb.loads(r['geometry'])
    roads.append([keep[r['class']], [[r5(x), r5(y)] for x, y in g.coords]])
print(collections.Counter(x[0] for x in pois), len(blds), collections.Counter(x[0] for x in blds), len(roads))
json.dump({"pois": pois, "buildings": blds, "roads": roads, "bbox": [76.86, 43.21, 76.97, 43.27]}, open('almaty.json','w'), ensure_ascii=False, separators=(',',':'))
import os; print(os.path.getsize('almaty.json')/1e6, 'MB')

# ---- realistic base layers ----
from shapely.geometry import box
B = box(76.86, 43.21, 76.97, 43.27)
def rings(g):
    g = g.intersection(B).simplify(0.00003)
    polys = [g] if g.geom_type == 'Polygon' else [x for x in getattr(g, 'geoms', []) if x.geom_type == 'Polygon']
    return [[[r5(x), r5(y)] for x, y in p.exterior.coords] for p in polys if p.area > 3e-9]
def lines(g):
    g = g.intersection(B).simplify(0.00002)
    ls = [g] if g.geom_type == 'LineString' else [x for x in getattr(g, 'geoms', []) if x.geom_type == 'LineString']
    return [[[r5(x), r5(y)] for x, y in l.coords] for l in ls]
GREEN = {'grass','park','wood','forest','grassland','flowerbed','pitch','playground','scrub','garden','meadow','recreation_ground','golf_course','cemetery'}
areas = []
for t in ('land_use', 'land'):
    for r in pq.read_table(f'{t}.parquet').to_pylist():
        c = r['class']; g = wkb.loads(r['geometry'])
        if g.geom_type not in ('Polygon', 'MultiPolygon'): continue
        k = 'green' if c in GREEN else 'school' if c in ('school','kindergarten','university','college') else 'res' if c == 'residential' else None
        if k: areas += [[k, x] for x in rings(g)]
water_a, water_l = [], []
for r in pq.read_table('water.parquet').to_pylist():
    g = wkb.loads(r['geometry'])
    if g.geom_type in ('Polygon', 'MultiPolygon'): water_a += rings(g)
    elif r['class'] in ('river', 'stream', 'canal'): water_l += lines(g)
names = {}
for r in pq.read_table('transportation.parquet').to_pylist():
    if r['class'] not in ('primary', 'secondary', 'tertiary') or not r['names'] or not r['names'].get('primary'): continue
    g = wkb.loads(r['geometry']); n = r['names']['primary']
    if n not in names or g.length > names[n].length: names[n] = g
labels = []
for n, g in names.items():
    if g.length < 0.004: continue
    mid = g.interpolate(0.5, normalized=True); a = g.interpolate(0.45, normalized=True); b2 = g.interpolate(0.55, normalized=True)
    import math
    ang = math.degrees(math.atan2(-(b2.y - a.y), (b2.x - a.x) * math.cos(math.radians(43.24))))
    if ang > 90: ang -= 180
    if ang < -90: ang += 180
    labels.append([n, r5(mid.x), r5(mid.y), round(ang)])
out = json.load(open('almaty.json'))
out.update({"areas": areas, "water": water_a, "rivers": water_l, "labels": labels})
json.dump(out, open('almaty.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print('areas', len(areas), 'water', len(water_a), len(water_l), 'labels', len(labels), os.path.getsize('almaty.json') / 1e6, 'MB')
