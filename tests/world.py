"""A tiny invented distributor: kids shops buy kids products, road shops buy road products."""

import numpy as np
import pandas as pd

START = pd.Timestamp("2025-12-01")
SKUS = pd.DataFrame(
    [
        ("S10", "Шоколадное яйцо", "Импульс", 690, 0.02, 12),
        ("S24", "Сок детский", "Напитки и энергетики", 190, 0.21, 27),
        ("S15", "Шоколад детский", "Шоколад плиточный", 450, 0.05, 20),
        ("S19", "Энергетик", "Напитки и энергетики", 650, 0.47, 12),
        ("S20", "Энергетик малый", "Напитки и энергетики", 420, 0.27, 24),
        ("S05", "Жвачка мятная", "Импульс", 260, 0.014, 30),
    ],
    columns=["sku_id", "name", "group", "price_kzt", "weight_kg", "min_pack"],
)
KIDS = {"S10", "S24", "S15"}


def _outlets(count):
    rows = []
    for n in range(count):
        chain = n % 12 == 0
        kind = "сеть" if chain else ("АЗС" if n % 3 == 0 else "магазин у дома")
        rows.append(
            {
                "outlet_id": f"O{n:04d}",
                "type": kind,
                "area_m2": np.nan if n % 17 == 0 else 40.0 + n,
                "checkouts": 1.0,
                "district": f"Р{n % 3 + 1:02d}",
                "locality": "село" if n % 10 == 0 else "город",
                "is_key_account": int(chain),
                "opened_at": "2026-09-10" if n % 20 == 1 else np.nan,
                "rep_id": f"R{n % 3 + 1:02d}",
            }
        )
    return pd.DataFrame(rows)


def true_demand(outlets, rng):
    lean = rng.normal(0, 1.0, len(outlets))
    size = rng.normal(2.6, 0.35, len(outlets)) + 1.5 * outlets["is_key_account"].to_numpy()
    sign = np.array([1.0 if sku in KIDS else -1.0 for sku in SKUS["sku_id"]])
    return np.exp(size[:, None] + lean[:, None] * sign[None, :] + rng.normal(0, 0.1, (len(outlets), 6)))


def _deliveries(outlet, sku, demand, first):
    stock, rows = 0.0, []
    for day in pd.date_range(first, "2026-11-28", freq="14D"):
        if stock <= 0:
            packs = max(1, round(demand / 2 / sku.min_pack))
            units = packs * sku.min_pack
            rows.append((day, outlet, sku.sku_id, units, round(units * sku.price_kzt * 0.965)))
            stock += units
        stock -= demand * 14 / 30.4
    return rows


def make_world(count=72, seed=0):
    rng = np.random.default_rng(seed)
    outlets = _outlets(count)
    demand = true_demand(outlets, rng)
    placed = rng.random(demand.shape) < 0.55
    rows = []
    for n, outlet in enumerate(outlets.itertuples()):
        start = START if pd.isna(outlet.opened_at) else pd.Timestamp(outlet.opened_at)
        for k, sku in enumerate(SKUS.itertuples()):
            if placed[n, k]:
                late = (
                    pd.DateOffset(days=int(rng.integers(90, 240)))
                    if rng.random() < 0.4 and start == START
                    else pd.DateOffset(days=0)
                )
                rows += _deliveries(outlet.outlet_id, sku, demand[n, k], start + late)
    shipments = pd.DataFrame(rows, columns=["date", "outlet_id", "sku_id", "units", "amount_kzt"])
    shipments = shipments.assign(
        doc_id=[f"РН-{n:06d}" for n in range(len(shipments))],
        doc_type="отгрузка",
        date=shipments["date"].dt.strftime("%Y-%m-%d"),
    )[["doc_id", "date", "outlet_id", "sku_id", "doc_type", "units", "amount_kzt"]]
    empty = [(n, k) for n, k in zip(*np.nonzero(~placed), strict=True)]
    pairs = pd.DataFrame(
        {
            "outlet_id": [outlets["outlet_id"][n] for n, _ in empty],
            "sku_id": [SKUS["sku_id"][k] for _, k in empty],
            "units_per_month": [round(demand[n, k] * 2) / 2 for n, k in empty],
        }
    )
    with_answer = pairs["outlet_id"].isin(outlets["outlet_id"][::2])
    reps = pd.DataFrame(
        {
            "rep_id": ["R01", "R02", "R03"],
            "rep_name": ["Айгерим", "Ерлан", "Дана"],
            "supervisor_id": ["SV1", "SV1", "SV2"],
        }
    )
    return {
        "outlets": outlets,
        "skus": SKUS,
        "reps": reps,
        "shipments": shipments,
        "val_pairs": pairs[with_answer].reset_index(drop=True),
        "test_pairs": pairs.loc[~with_answer, ["outlet_id", "sku_id"]].reset_index(drop=True),
    }


def save_world(world, folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name, table in world.items():
        table.to_csv(folder / f"{name}.csv", index=False)
    return folder
