"""Split shops into demand levels, separately for every product."""

import numpy as np
import pandas as pd

from metrix.config import TIERS
from metrix.forecast import Forecast
from metrix.history import History
from metrix.shops import is_chain

CHAIN = "сеть"
LEVELS = {
    3: ("слабый спрос", "средний спрос", "сильный спрос"),
    4: ("почти нет спроса", "слабый спрос", "средний спрос", "сильный спрос"),
    5: ("почти нет спроса", "слабый спрос", "средний спрос", "сильный спрос", "очень сильный спрос"),
    6: ("почти нет спроса", "слабый спрос", "ниже среднего", "выше среднего", "сильный спрос", "очень сильный спрос"),
}
ROUNDS = 50


def demand_tiers(units: np.ndarray, count: int) -> np.ndarray:
    """Tier of each shop, 0 is the weakest. Borders minimise the distance to the tier's median."""
    demand = np.log1p(units)
    centres = np.quantile(demand, (np.arange(count) + 0.5) / count)
    for _ in range(ROUNDS):
        tier = np.abs(demand[:, None] - centres).argmin(1)
        centres = np.array([np.median(demand[tier == t]) if (tier == t).any() else centres[t] for t in range(count)])
    return np.abs(demand[:, None] - centres).argmin(1)


def build_categories(forecast: Forecast, history: History, buyer_types: np.ndarray, tiers: int = TIERS) -> pd.DataFrame:
    if tiers not in LEVELS:
        raise ValueError(f"категорий на товар должно быть от 3 до 6, а не {tiers}")
    outlets, skus = history.dataset.outlets, history.dataset.skus
    chain = is_chain(outlets)
    names = np.full(history.shape, CHAIN, dtype=object)
    for col, buyers in enumerate(buyer_types):
        labels = np.array([f"{buyers}: {level}" for level in LEVELS[tiers]], dtype=object)
        names[~chain, col] = labels[demand_tiers(forecast.units[~chain, col], tiers)]
    return pd.DataFrame(
        {
            "outlet_id": np.repeat(outlets["outlet_id"].to_numpy(), len(skus)),
            "sku_id": np.tile(skus["sku_id"].to_numpy(), len(outlets)),
            "category": names.ravel(),
        }
    )


def category_guide(categories: pd.DataFrame, forecast: Forecast, history: History) -> pd.DataFrame:
    """What each category means in units, with one example shop closest to its median."""
    cells = categories.assign(units=forecast.units.ravel())
    grouped = cells.groupby(["sku_id", "category"])["units"]
    cells = cells.assign(distance=(cells["units"] - grouped.transform("median")).abs())
    example = cells.sort_values(["distance", "outlet_id"]).drop_duplicates(["sku_id", "category"])
    guide = grouped.agg(shops="size", units_from="min", units_median="median", units_to="max").reset_index()
    return (
        guide.merge(example[["sku_id", "category", "outlet_id"]], on=["sku_id", "category"])
        .rename(columns={"outlet_id": "example_outlet_id"})
        .merge(history.dataset.skus[["sku_id", "name"]], on="sku_id")
        .sort_values(["sku_id", "units_median"])
        .round(1)
        .reset_index(drop=True)
    )
