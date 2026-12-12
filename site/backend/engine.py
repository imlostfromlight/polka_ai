"""Model wrapper for the website: everything is computed once at start, then each request takes milliseconds."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = Path(os.environ.get("METRIX_REPO", HERE.parent.parent)).resolve()
DATA = Path(os.environ.get("METRIX_DATA", REPO / "data")).resolve()
sys.path.insert(0, str(REPO))

from metrix.config import TIERS  # noqa: E402
from metrix.correction import _failure_rate_by_product, _model, correct, is_failed  # noqa: E402
from metrix.data import load_dataset  # noqa: E402
from metrix.methods.votes import NOISE, NOISE_PER_DELIVERY  # noqa: E402
from metrix.money import chance_to_sell_a_pack, expected_money, packs_in_two_months  # noqa: E402
from metrix.pipeline import solve  # noqa: E402
from metrix.categories import LEVELS, ROUNDS  # noqa: E402
from metrix.shops import passport  # noqa: E402

ASSUMED_DELIVERIES = 6  # a product the shop says it already sells counts as well known
NOTICEABLE_VOTE = 0.05
HOPELESS_PACKS = 0.5


def _tier_centres(units: np.ndarray, count: int) -> np.ndarray:
    demand = np.log1p(units)
    centres = np.quantile(demand, (np.arange(count) + 0.5) / count)
    for _ in range(ROUNDS):
        tier = np.abs(demand[:, None] - centres).argmin(1)
        centres = np.array([np.median(demand[tier == t]) if (tier == t).any() else centres[t] for t in range(count)])
    return centres


def _num(x: float) -> str:
    return f"{x:,.0f}".replace(",", " ")


@dataclass
class Engine:
    def __post_init__(self) -> None:
        ds = load_dataset(DATA)
        sol = solve(ds)
        self.ds, self.sol, self.h, self.model = ds, sol, sol.history, sol.model
        self.outlets, self.skus = ds.outlets.reset_index(drop=True), ds.skus.reset_index(drop=True)
        m = self.model
        # passport weights: expected = features @ weights, recovered exactly by least squares
        feats = passport(self.outlets)
        self.weights = np.linalg.lstsq(feats, m.expected, rcond=None)[0]
        # correction model, same as metrix.correction.correct
        f = m.forecast
        ans = ds.answers
        rows, cols = self.h.locate(ans)
        from metrix.correction import _features

        target = np.log1p(ans["units_per_month"].to_numpy(float))
        self.ridge = _model().fit(_features(f, self.h, rows, cols), target)
        self.spread_scale = float(np.nanmedian(sol.forecast.spread / f.spread))
        self.fail_by_product = _failure_rate_by_product(self.h)
        self.groups = pd.get_dummies(self.skus["group"]).to_numpy(float)
        self.links = m.links
        self.buyer = sol.buyer_types
        # tiers per product, built on non-chain shops as in metrix.categories
        chain = self.outlets["is_key_account"].to_numpy() == 1
        self.centres = [_tier_centres(sol.forecast.units[~chain, c], TIERS) for c in range(len(self.skus))]
        # standing products per shop, for similar shops
        self.sells = self.h.grid(self.h.pairs["deliveries"], fill=0) >= 2
        self.plan = sol.plan

    # ---------- reference data ----------
    def meta(self) -> dict:
        o, s = self.outlets, self.skus
        return {
            "types": sorted(o.loc[o["is_key_account"] == 0, "type"].unique().tolist()),
            "districts": sorted(o["district"].unique().tolist(), key=lambda d: int(d[1:])),
            "localities": sorted(o["locality"].unique().tolist()),
            "reps": sorted(o["rep_id"].unique().tolist()),
            "skus": [
                {"id": r.sku_id, "name": r.name, "group": r.group, "price": int(r.price_kzt), "pack": int(r.min_pack),
                 "buyer": str(self.buyer[i])}
                for i, r in enumerate(s.itertuples())
            ],
            "typical": o.groupby("type")[["area_m2", "checkouts"]].median().round().to_dict("index"),
        }

    def shop(self, outlet_id: str) -> dict:
        idx = self.outlets.index[self.outlets["outlet_id"] == outlet_id]
        if not len(idx):
            raise KeyError(outlet_id)
        r = int(idx[0])
        o = self.outlets.iloc[r]
        known = ~np.isnan(self.model.signal[r])
        return {
            "type": o["type"], "area_m2": None if pd.isna(o["area_m2"]) else float(o["area_m2"]),
            "checkouts": None if pd.isna(o["checkouts"]) else float(o["checkouts"]),
            "district": o["district"], "locality": o["locality"], "is_key_account": bool(o["is_key_account"]),
            "products": {self.skus.sku_id[c]: round(float(np.expm1(self.model.signal[r, c])), 1)
                         for c in np.flatnonzero(known)},
        }

    # ---------- forecast for any shop, typed in by hand ----------
    def recommend(self, p: dict) -> dict:
        o, s, m = self.outlets, self.skus, self.model
        is_ka = bool(p.get("is_key_account"))
        row = pd.DataFrame([{
            "outlet_id": "NEW", "type": "сеть" if is_ka else p["type"], "area_m2": p.get("area_m2"),
            "checkouts": p.get("checkouts"), "district": p["district"], "locality": p["locality"],
            "is_key_account": int(is_ka), "opened_at": None, "rep_id": None,
        }])
        both = pd.concat([o, row.astype(o.dtypes.to_dict(), errors="ignore")], ignore_index=True)
        feats = passport(both)[-1]
        expected = feats @ self.weights
        products = {k: float(v) for k, v in (p.get("products") or {}).items() if k in set(s.sku_id)}
        col_of = {sid: i for i, sid in enumerate(s.sku_id)}
        known = np.array(sorted(col_of[k] for k in products), dtype=int)
        signal = np.full(len(s), np.nan)
        for k, v in products.items():
            signal[col_of[k]] = np.log1p(max(v, 0))
        cov = m.covariance
        if len(known):
            noise = np.full(len(known), NOISE + NOISE_PER_DELIVERY / ASSUMED_DELIVERIES)
            block = cov[np.ix_(known, known)] + np.diag(noise)
            inv = np.linalg.inv(block)
            gain = cov[:, known] @ inv
            mean = expected + gain @ (signal[known] - expected[known])
            var = np.diag(cov - gain @ cov[:, known].T)
        else:
            gain, mean, var = None, expected.copy(), np.diag(cov).copy()
        spread = np.sqrt(np.maximum(var, 1e-6))
        log = np.maximum(mean, 0)
        X = np.column_stack([
            log, log**2, spread, np.full(len(s), np.log1p(len(known))), np.zeros(len(s)), self.fail_by_product,
            np.full(len(s), float(bool(p.get("is_new")))), np.log(s["min_pack"].to_numpy(float)),
            np.log(s["price_kzt"].to_numpy(float)), self.groups,
        ])
        units = np.expm1(np.maximum(self.ridge.predict(X), 0))
        spread = spread * self.spread_scale
        oid = p.get("outlet_id")
        if oid and (o["outlet_id"] == oid).any() and not p.get("edited"):
            # a known shop that was not edited: use exactly the forecast that went into the submission
            r = int(np.flatnonzero(o["outlet_id"] == oid)[0])
            units, spread = self.sol.forecast.units[r].copy(), self.sol.forecast.spread[r].copy()
        price, pack = s["price_kzt"].to_numpy(float), s["min_pack"].to_numpy(float)
        money = expected_money(units, spread, price, pack)
        chance = chance_to_sell_a_pack(units, spread, pack)
        names = s["name"].to_numpy()

        def why(c: int) -> str:
            if gain is None:
                return f"Точки такого типа и района обычно берут этот товар, ждём {_num(units[c])} шт. в месяц."
            votes = gain[c] * (signal[known] - expected[known])
            well = signal[known] > expected[known]
            order = [i for i in np.argsort(-votes)[:2] if votes[i] > NOTICEABLE_VOTE and well[i]]
            if not order:
                return f"Точки такого типа и района обычно берут этот товар, ждём {_num(units[c])} шт. в месяц."
            proof = " и ".join(f"{names[known[i]]} ({_num(products[s.sku_id[known[i]]])} шт.)" for i in order)
            return f"Вы хорошо берёте {proof}. Покупатели те же, ждём {_num(units[c])} шт. в месяц."

        def category(c: int) -> str:
            if is_ka:
                return "сеть"
            tier = int(np.abs(np.log1p(units[c]) - self.centres[c]).argmin())
            return f"{self.buyer[c]}: {LEVELS[TIERS][tier]}"

        rows = []
        for c in range(len(s)):
            if s.sku_id[c] in products:
                continue
            hopeless = packs_in_two_months(units[c], pack[c]) < HOPELESS_PACKS
            rows.append({
                "sku_id": s.sku_id[c], "name": names[c], "group": s.group[c], "buyer": str(self.buyer[c]),
                "units": round(float(units[c]), 1), "kzt_2m": round(float(2 * units[c] * price[c])),
                "money": round(float(money[c])), "chance": round(float(chance[c]), 2),
                "pack": int(pack[c]), "pack_kzt": int(pack[c] * price[c]), "category": category(c),
                "reason": why(c) if not hopeless else
                f"Ждём {units[c]:.1f} шт. в месяц, партия {int(pack[c])} шт. не разойдётся за 2 месяца. "
                f"Заморозите {_num(pack[c] * price[c])} ₸.",
                "hopeless": bool(hopeless),
                "risky": s.group[c] == "Корма для животных" or is_ka or bool(p.get("is_new")),
            })
        recs = sorted([r for r in rows if not r["hopeless"] and r["money"] > 0], key=lambda r: -r["money"])
        avoid = sorted([r for r in rows if r["hopeless"]], key=lambda r: -r["pack_kzt"])
        current = [{"sku_id": k, "name": names[col_of[k]], "units": v, "category": category(col_of[k]),
                    "kzt": round(v * price[col_of[k]])} for k, v in products.items()]
        return {
            "recommend": recs[:10], "avoid": avoid[:10], "current": current,
            "bundles": self._bundles(known), "similar": self._similar(mean, p),
            "confidence": "низкая" if (is_ka or p.get("is_new") or len(known) < 3) else "обычная",
        }

    def _bundles(self, known: np.ndarray) -> list[dict]:
        names = self.skus["name"].to_numpy()
        out = []
        sources = known if len(known) else np.argsort(-np.diag(self.model.covariance))[:3]
        for k in sources:
            links = self.links[k].copy()
            links[k] = -1
            if len(known):
                links[known] = -1
            j = int(links.argmax())
            out.append({"have": names[k], "add": names[j], "add_id": self.skus.sku_id[j], "link": round(float(links[j]), 2)})
        return sorted(out, key=lambda b: -b["link"])[:6]

    def _similar(self, mean: np.ndarray, p: dict, n: int = 6) -> list[dict]:
        o = self.outlets
        dist = np.sqrt(((self.model.mean - mean) ** 2).sum(1))
        same_type = o["type"].to_numpy() == ("сеть" if p.get("is_key_account") else p["type"])
        dist = dist + np.where(same_type, 0, 1.0)
        names = self.skus["name"].to_numpy()
        res = []
        for r in np.argsort(dist)[:n]:
            sig = self.model.signal[r]
            top = [c for c in np.argsort(-np.nan_to_num(sig, nan=-1))[:3] if not np.isnan(sig[c])]
            res.append({
                "outlet_id": o.outlet_id[r], "type": o.type[r], "district": o.district[r],
                "area_m2": None if pd.isna(o.area_m2[r]) else float(o.area_m2[r]),
                "similarity": round(float(np.exp(-dist[r] / 4)), 2),
                "top": [f"{names[c]} ({_num(np.expm1(sig[c]))} шт.)" for c in top],
            })
        return res

    # ---------- districts ----------
    def districts(self, sku_id: str | None) -> list[dict]:
        o, pairs = self.outlets, self.h.pairs.merge(self.outlets[["outlet_id", "district"]], on="outlet_id")
        units = self.sol.forecast.units
        out = []
        c = None if not sku_id else int(np.flatnonzero(self.skus.sku_id == sku_id)[0])
        for d, grp in o.groupby("district"):
            rows = grp.index.to_numpy()
            pp = pairs[pairs["district"] == d]
            if c is not None:
                pp = pp[pp["sku_id"] == sku_id]
            out.append({
                "district": d, "shops": int(len(grp)),
                "potential": round(float(np.median(units[rows, c] if c is not None else units[rows].sum(1))), 1),
                "fail_rate": round(float(is_failed(pp).mean()), 2) if len(pp) else None,
                "placements": int(len(pp)),
            })
        return sorted(out, key=lambda x: int(x["district"][1:]))

    # ---------- rep plan ----------
    def rep(self, rep_id: str) -> dict:
        pl = self.plan[self.plan["rep_id"] == rep_id].merge(self.skus[["sku_id", "name"]], on="sku_id")
        rep = self.ds.reps.set_index("rep_id").loc[rep_id]
        cur = pl[pl.action == "current"]
        new = pl[pl.action == "new"].sort_values("amount_kzt", ascending=False)
        bad = pl[pl.action == "do_not_sell"]
        cols = ["outlet_id", "sku_id", "name", "units", "amount_kzt", "kg", "reason"]
        return {
            "rep_id": rep_id, "rep_name": rep["rep_name"], "supervisor_id": rep["supervisor_id"],
            "current": {"rows": int(len(cur)), "units": float(cur.units.sum()), "kzt": float(cur.amount_kzt.sum()),
                        "kg": float(cur.kg.sum())},
            "new": new[cols].to_dict("records"),
            "do_not_sell": bad.sort_values("amount_kzt")[cols].head(30).to_dict("records"),
            "do_not_sell_total": int(len(bad)),
        }
