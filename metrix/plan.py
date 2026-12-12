"""The monthly plan of every rep: what sells, what to add, what not to sell."""

import numpy as np
import pandas as pd
from numpy.typing import ArrayLike

from metrix import reasons
from metrix.config import (
    DEAD_AFTER_DAYS,
    MAX_NEW_PER_REP,
    MAX_NEW_PER_SHOP,
    MAX_WARNINGS_PER_REP,
    PLAN_MONTHS,
)
from metrix.forecast import Forecast
from metrix.history import History
from metrix.methods.registry import method
from metrix.methods.votes import VotesModel
from metrix.money import expected_money, packs_in_two_months
from metrix.shops import is_chain

COLUMNS = ["rep_id", "outlet_id", "sku_id", "action", "units", "amount_kzt", "kg", "reason"]
ACTIONS = ("current", "new", "do_not_sell")
HOPELESS_PACKS = 0.5


def is_dead(pairs: pd.DataFrame) -> pd.Series:
    return (pairs["deliveries"] == 1) & (pairs["silence"] > DEAD_AFTER_DAYS)


def is_hopeless(units: ArrayLike, pack: ArrayLike) -> np.ndarray:
    return packs_in_two_months(units, pack) < HOPELESS_PACKS


def empty_shelves(history: History, answers: pd.DataFrame) -> pd.DataFrame:
    """Pairs never delivered and without a published answer, with everything needed to rank them."""
    free = np.ones(history.shape, bool)
    free[history.locate(history.shipments[["outlet_id", "sku_id"]].drop_duplicates())] = False
    free[history.locate(answers)] = False
    rows, cols = np.nonzero(free)
    outlets, skus = history.dataset.outlets.iloc[rows], history.dataset.skus.iloc[cols]
    return pd.DataFrame(
        {
            "row": rows,
            "col": cols,
            "rep_id": outlets["rep_id"].to_numpy(),
            "outlet_id": outlets["outlet_id"].to_numpy(),
            "sku_id": skus["sku_id"].to_numpy(),
            "price": skus["price_kzt"].to_numpy(),
            "pack": skus["min_pack"].to_numpy(),
            "chain": is_chain(outlets),
        }
    )


def _best_per_rep(table: pd.DataFrame, by: str, per_rep: int) -> pd.DataFrame:
    ranked = table.sort_values([by, "outlet_id", "sku_id"], ascending=[False, True, True])
    allowed = ranked["chain"] | (ranked.groupby("outlet_id").cumcount() < MAX_NEW_PER_SHOP)
    return ranked[allowed].groupby("rep_id").head(per_rep)


def new_placements(shelves: pd.DataFrame, forecast: Forecast, model: VotesModel, history: History) -> pd.DataFrame:
    units, spread = (grid[shelves["row"], shelves["col"]] for grid in (forecast.units, forecast.spread))
    money = expected_money(units, spread, shelves["price"].to_numpy(), shelves["pack"].to_numpy())
    worth_it = (money > 0) & ~is_hopeless(units, shelves["pack"])
    chosen = _best_per_rep(shelves.assign(units=units, money=money)[worth_it], "money", MAX_NEW_PER_REP)
    why = [reasons.why_new(model, history, p.row, p.col, p.units) for p in chosen.itertuples()]
    return chosen.assign(action="new", reason=why)


def tempting_mistakes(shelves: pd.DataFrame, forecast: Forecast, history: History) -> pd.DataFrame:
    """Placements that look fine by shop type but will not sell even half a pack in two months."""
    typical = method("type").forecast(history).units[shelves["row"], shelves["col"]]
    units = forecast.units[shelves["row"], shelves["col"]]
    table = shelves.assign(typical=typical, expected=units, temptation=typical * shelves["price"])
    looks_fine = packs_in_two_months(typical, table["pack"]) >= 1
    chosen = _best_per_rep(table[looks_fine & is_hopeless(units, table["pack"])], "temptation", MAX_WARNINGS_PER_REP)
    why = [reasons.why_not(p.typical, p.expected, p.pack) for p in chosen.itertuples()]
    return chosen.assign(action="do_not_sell", units=0.0, reason=why)


def standing_products(history: History) -> pd.DataFrame:
    pairs = history.pairs.merge(history.dataset.outlets[["outlet_id", "rep_id"]], on="outlet_id").merge(
        history.dataset.skus[["sku_id", "price_kzt", "min_pack"]], on="sku_id"
    )
    dead = is_dead(pairs)
    level = pairs["group"].map({g: history.season.level(g, PLAN_MONTHS) for g in pairs["group"].unique()})
    why = [
        reasons.why_dead(p.silence, p.min_pack * p.price_kzt) if stop else reasons.why_current(p.deliveries, p.silence)
        for p, stop in zip(pairs.itertuples(), dead, strict=True)
    ]
    units = (pairs["rate"] * level).where(~dead, 0.0).round(1)
    return pairs.assign(action=np.where(dead, "do_not_sell", "current"), units=units, reason=why)[dead | (units > 0)]


def build_plan(forecast: Forecast, model: VotesModel, history: History) -> pd.DataFrame:
    shelves = empty_shelves(history, history.dataset.answers)
    parts = [
        standing_products(history),
        new_placements(shelves, forecast, model, history),
        tempting_mistakes(shelves, forecast, history),
    ]
    plan = pd.concat([part[["rep_id", "outlet_id", "sku_id", "action", "units", "reason"]] for part in parts])
    plan = plan.merge(history.dataset.skus[["sku_id", "price_kzt", "weight_kg"]], on="sku_id")
    units = plan["units"].round(1)
    plan = plan.assign(
        units=units, amount_kzt=(units * plan["price_kzt"]).round(), kg=(units * plan["weight_kg"]).round(2)
    )
    return plan.sort_values(
        ["rep_id", "action", "amount_kzt", "outlet_id", "sku_id"], ascending=[True, True, False, True, True]
    )[COLUMNS].reset_index(drop=True)


def supervisor_summary(plan: pd.DataFrame, reps: pd.DataFrame) -> pd.DataFrame:
    """One row per rep, grouped by supervisor: money now, money from new placements, number of stops."""
    by_action = plan.pivot_table(
        index="rep_id", columns="action", values="amount_kzt", aggfunc=["sum", "size"], fill_value=0
    ).reindex(columns=pd.MultiIndex.from_product([["sum", "size"], ACTIONS]), fill_value=0)
    summary = pd.DataFrame(
        {
            "current_kzt": by_action[("sum", "current")],
            "new_kzt": by_action[("sum", "new")],
            "new_placements": by_action[("size", "new")],
            "do_not_sell": by_action[("size", "do_not_sell")],
        }
    ).reset_index()
    return reps.merge(summary, on="rep_id").sort_values(["supervisor_id", "new_kzt"], ascending=[True, False])
