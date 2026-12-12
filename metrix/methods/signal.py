"""Monthly sales as seen by the methods: unknown cells are NaN, failed placements are counted."""

import numpy as np
import pandas as pd

from metrix.history import History

SINGLE_DELIVERY_SHARE = 0.5
TOO_RECENT_DAYS = 20


def usable_pairs(history: History) -> pd.DataFrame:
    """A first delivery made days ago says nothing yet."""
    pairs = history.pairs
    return pairs[(pairs["deliveries"] > 1) | (pairs["age"] >= TOO_RECENT_DAYS)]


def log_sales(history: History) -> np.ndarray:
    """A product delivered once did not sell out, so only half of its visible sales is counted."""
    pairs = usable_pairs(history)
    single = pairs["deliveries"] == 1
    return history.grid(
        np.log1p(pairs["target_rate"].where(~single, pairs["target_rate"] * SINGLE_DELIVERY_SHARE)), np.nan
    )


def median_by_class(values: np.ndarray, classes: np.ndarray) -> np.ndarray:
    """Median of each product inside the shop's class; the product's overall median when the class has none."""
    table = pd.DataFrame(values)
    overall = table.median().fillna(0)
    return table.groupby(classes).transform("median").fillna(overall).to_numpy()
