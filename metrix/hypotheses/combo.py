"""Does a product survive better where a certain other product sells well?"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from metrix.correction import is_failed, placed_later
from metrix.history import History
from metrix.hypotheses.base import Finding, Lab, Verdict
from metrix.methods.signal import median_by_class
from metrix.shops import shop_class

STRONG, WEAK = 1.25, 0.8
FEWEST_SHOPS = 10
CONVINCING = 1.96


def relative_sales(history: History) -> np.ndarray:
    """Sales of standing products compared with the median shop of the same type."""
    standing = history.pairs[history.pairs["deliveries"] >= 2]
    sales = history.grid(standing["target_rate"], np.nan)
    return sales / np.maximum(median_by_class(sales, shop_class(history.dataset.outlets)), 1e-9)


@dataclass(frozen=True)
class Combo:
    key: str
    claim: str
    anchor: str
    product: str

    def check(self, lab: Lab) -> Finding:
        history = lab.history
        skus = history.dataset.skus["sku_id"].tolist()
        if self.anchor not in skus or self.product not in skus:
            return Finding(Verdict.UNCLEAR, f"в данных 0 точек: нет товара {self.anchor} или {self.product}")
        placed = history.pairs[placed_later(history) & (history.pairs["sku_id"] == self.product)]
        rows, _ = history.locate(placed)
        level = relative_sales(history)[rows, skus.index(self.anchor)]
        failed = is_failed(placed).to_numpy()
        strong, weak = failed[level > STRONG], failed[level < WEAK]
        return _compare(strong, weak)


def _compare(strong: np.ndarray, weak: np.ndarray) -> Finding:
    table = pd.DataFrame(
        {
            "парный товар продаётся": ["хорошо", "плохо"],
            "точек": [len(strong), len(weak)],
            "провалов, %": [round(100 * group.mean(), 1) if len(group) else np.nan for group in (strong, weak)],
        }
    )
    if min(len(strong), len(weak)) < FEWEST_SHOPS:
        return Finding(Verdict.UNCLEAR, f"точек для сравнения всего {len(strong)} и {len(weak)}", table)
    share = np.concatenate([strong, weak]).mean()
    error = np.sqrt(share * (1 - share) * (1 / len(strong) + 1 / len(weak)))
    distance = (weak.mean() - strong.mean()) / max(error, 1e-9)
    evidence = (
        f"без второго заказа {100 * strong.mean():.0f}% там, где парный товар идёт хорошо (точек: {len(strong)}), "
        f"и {100 * weak.mean():.0f}%, где плохо (точек: {len(weak)})"
    )
    verdict = Verdict.YES if distance > CONVINCING else Verdict.NO if distance < -CONVINCING else Verdict.UNCLEAR
    return Finding(verdict, evidence, table)
