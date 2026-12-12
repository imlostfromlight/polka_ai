"""Exports the model to site/public/data.json, so the site can run in the browser without a server.

    python site/tools/export.py --data path/to/data
"""
import argparse, json, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "public"
args = argparse.ArgumentParser()
args.add_argument("--data", default=str(HERE.parent.parent / "data"))
os.environ["METRIX_DATA"] = str(Path(args.parse_args().data).resolve())
sys.path.insert(0, str(HERE))
import numpy as np, pandas as pd
from engine import Engine, ASSUMED_DELIVERIES, NOISE, NOISE_PER_DELIVERY, NOTICEABLE_VOTE, HOPELESS_PACKS
from metrix.shops import passport
from metrix.money import SCENARIOS
from metrix.categories import LEVELS
from metrix.config import TIERS
e = Engine()
o, s, m = e.outlets, e.skus, e.model
r2 = lambda a, d=3: np.round(np.asarray(a, float), d).tolist()
# passport layout
dummies = list(pd.get_dummies(o[["type", "locality", "district"]]).columns)
typ_med = o.groupby("type")["area_m2"].median().fillna(o["area_m2"].median())
fill = o["area_m2"].fillna(o.groupby("type")["area_m2"].transform("median").fillna(o["area_m2"].median()))
logmean = np.log(fill).groupby(o["type"]).mean()
# check reconstruction
F = passport(o)
assert F.shape[1] == 2 + len(dummies)
sc = e.ridge.named_steps['standardscaler']; rg = e.ridge.named_steps['ridgecv']
sig = m.signal
names = s["name"].to_numpy()
def top3(r):
    v = sig[r]; idx = [c for c in np.argsort(-np.nan_to_num(v, nan=-1))[:3] if not np.isnan(v[c])]
    return [f"{names[c]} ({np.expm1(v[c]):,.0f} шт.)".replace(",", " ") for c in idx]
shops = {}
for i, row in o.iterrows():
    sh = e.shop(row.outlet_id)
    shops[row.outlet_id] = sh
data = {
    "meta": e.meta(),
    "dummies": dummies, "area_median_by_type": typ_med.to_dict(), "area_median_all": float(o["area_m2"].median()),
    "logmean_by_type": logmean.to_dict(),
    "weights": r2(e.weights, 5), "cov": r2(m.covariance, 5), "noise": NOISE + NOISE_PER_DELIVERY / ASSUMED_DELIVERIES,
    "scaler_mean": r2(sc.mean_, 6), "scaler_scale": r2(sc.scale_, 6), "coef": r2(rg.coef_, 6), "intercept": float(rg.intercept_),
    "spread_scale": e.spread_scale, "fail_by_product": r2(e.fail_by_product, 5), "groups": r2(e.groups, 0),
    "centres": [r2(c, 4) for c in e.centres], "levels": list(LEVELS[TIERS]), "buyer": [str(b) for b in e.buyer],
    "scenarios": r2(SCENARIOS, 6), "noticeable": NOTICEABLE_VOTE, "hopeless": HOPELESS_PACKS,
    "links": r2(e.links, 3),
    "outlets": {"id": o.outlet_id.tolist(), "type": o.type.tolist(), "district": o.district.tolist(),
                "area": [None if pd.isna(a) else float(a) for a in o.area_m2], "top": [top3(r) for r in range(len(o))]},
    "mean": r2(m.mean, 2),
    "fc_units": r2(e.sol.forecast.units, 2), "fc_spread": r2(e.sol.forecast.spread, 3),
    "shops": shops,
    "districts": {"": e.districts(None), **{sid: e.districts(sid) for sid in s.sku_id}},
    "reps": {rid: e.rep(rid) for rid in e.meta()["reps"]},
}
# ---- additions: chance per plan row, team summary, before/after ----
from metrix.money import chance_to_sell_a_pack, placement_money, expected_money
from metrix.correction import honest_forecast
fu, fs = e.sol.forecast.units, e.sol.forecast.spread
row_of = {x: i for i, x in enumerate(o.outlet_id)}; col_of = {x: i for i, x in enumerate(s.sku_id)}
pack_of = dict(zip(s.sku_id, s.min_pack))
for rid, rp in data["reps"].items():
    for r in rp["new"]:
        i, c = row_of[r["outlet_id"]], col_of[r["sku_id"]]
        r["chance"] = round(float(chance_to_sell_a_pack(fu[i:i+1, c], fs[i:i+1, c], pack_of[r["sku_id"]])[0]), 2)
    pl = e.plan[e.plan.rep_id == rid]
    rp["outlets"] = int((o.rep_id == rid).sum())
    rp["pairs"] = rp["outlets"] * len(s)
    rp["empty"] = rp["pairs"] - int((pl.action == "current").sum())
    rp["dead"] = int(pl.reason.str.startswith("Завезли один раз").sum())
# every hypothesis of the repo, with its table: the site shows the same numbers as the report and the slides
from metrix.hypotheses.base import Lab
from metrix.hypotheses.registry import HYPOTHESES
lab = Lab(e.ds, e.sol)
data["findings"] = {}
for h in HYPOTHESES:
    f = h.check(lab)
    data["findings"][h.key] = {"claim": h.claim, "verdict": f.verdict.value, "evidence": f.evidence,
                               "table": json.loads(f.table.to_json(orient="split", index=False, force_ascii=False))}
    print("checked", h.key)
from metrix.__main__ import compare_methods
data["methods"] = json.loads(compare_methods(lab).to_json(orient="records", force_ascii=False))
json.dump(data, open(OUT / 'data.json', 'w'), ensure_ascii=False, separators=(",", ":"), default=float)
print(os.path.getsize(OUT / 'data.json') / 1e6, 'MB')
