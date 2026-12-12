"""Simple rule: shop type median, moved up or down by how strong this shop is for such products."""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from metrix.forecast import Forecast
from metrix.history import History
from metrix.methods.signal import log_sales, median_by_class
from metrix.shops import shop_class

CAUTION = 2  # a level based on few products is pulled towards the shop's overall level


def typical_and_gap(history: History) -> tuple[np.ndarray, np.ndarray]:
    sales = log_sales(history)
    typical = median_by_class(sales, shop_class(history.dataset.outlets))
    return typical, sales - typical


def shop_levels(gap: np.ndarray, product_groups: np.ndarray) -> np.ndarray:
    """Shops x product groups: how much better than typical the shop sells each group."""
    known = ~np.isnan(gap)
    overall = np.where(known, gap, 0).sum(1) / (known.sum(1) + CAUTION)
    levels = [
        (np.where(known, gap, 0)[:, product_groups == g].sum(1) + CAUTION * overall)
        / (known[:, product_groups == g].sum(1) + CAUTION)
        for g in np.unique(product_groups)
    ]
    return np.column_stack(levels)


@dataclass(frozen=True)
class ShopLevel:
    name: str
    about: str
    group_products: Callable[[History], np.ndarray]

    def forecast(self, history: History) -> Forecast:
        groups = self.group_products(history)
        typical, gap = typical_and_gap(history)
        position = np.searchsorted(np.unique(groups), groups)
        return Forecast.without_spread(np.expm1(np.maximum(typical + shop_levels(gap, groups)[:, position], 0)))
