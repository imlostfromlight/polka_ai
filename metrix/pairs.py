"""One row per "shop and product" that was ever delivered."""

import pandas as pd

from metrix.config import DAYS_PER_MONTH, TARGET_MONTHS
from metrix.season import Season

KEY = ["outlet_id", "sku_id"]
SHORTEST_HISTORY_DAYS = 14


def summarise_pairs(clean: pd.DataFrame, season: Season, end: pd.Timestamp) -> pd.DataFrame:
    sales = clean[~clean["is_return"]]
    pairs = (
        sales.groupby(KEY)
        .agg(
            group=("group", "first"),
            first=("date", "min"),
            last=("date", "max"),
            deliveries=("date", "nunique"),
            delivered=("units", "sum"),
        )
        .reset_index()
    )
    returned = clean[clean["is_return"]].groupby(KEY)["units"].sum().rename("returned")
    pairs = pairs.merge(returned.reset_index(), on=KEY, how="left").fillna({"returned": 0})
    usual_days = season.usual_days(pairs["group"], pairs["first"], end).clip(min=SHORTEST_HISTORY_DAYS)
    rate = (pairs["delivered"] + pairs["returned"]).clip(lower=0) / usual_days * DAYS_PER_MONTH
    target_level = pairs["group"].map({g: season.level(g, TARGET_MONTHS) for g in pairs["group"].unique()})
    return pairs.assign(
        age=(end - pairs["first"]).dt.days + 1,
        silence=(end - pairs["last"]).dt.days,
        rhythm=(pairs["last"] - pairs["first"]).dt.days / (pairs["deliveries"] - 1).clip(lower=1),
        rate=rate,
        target_rate=rate * target_level,
    )
