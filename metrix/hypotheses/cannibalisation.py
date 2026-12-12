"""Does a new product take sales away from the old ones?"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from metrix.history import History
from metrix.hypotheses.base import Finding, Lab, Verdict, range_by_shops

WINDOW = 3
LIVING_DELIVERIES = 5
NOTICEABLE_DROP = -0.03
FEWEST_EVENTS = 30


def monthly_sales(history: History) -> np.ndarray:
    """Shops x products x months, without the seasonal wave."""
    start = history.clean["date"].min()
    rows, cols = history.locate(history.clean)
    dates = history.clean["date"]
    month = ((dates.dt.year - start.year) * 12 + dates.dt.month - start.month).to_numpy()
    level = history.season.per_day.stack()
    usual = level.loc[list(zip(history.clean["group"], dates.dt.month, strict=True))].to_numpy()
    result = np.zeros((*history.shape, month.max() + 1))
    np.add.at(result, (rows, cols, month), history.clean["units"].to_numpy() / usual)
    return result


@dataclass(frozen=True)
class Cannibalisation:
    key: str = "cannibalisation"
    claim: str = "Новый товар отбирает продажи у похожих старых товаров"

    def check(self, lab: Lab) -> Finding:
        changes = self._changes(lab)
        if len(changes) < FEWEST_EVENTS:
            return Finding(Verdict.UNCLEAR, f"подходящих постановок всего {len(changes)}")
        change = changes["change"].to_numpy()
        low, high = range_by_shops(change, changes["shop"].to_numpy())
        verdict = Verdict.NO if low > NOTICEABLE_DROP else Verdict.YES if high < 0 else Verdict.UNCLEAR
        evidence = (
            f"после {len(changes)} удачных постановок продажи старых товаров того же типа покупателя изменились "
            f"в среднем на {100 * np.expm1(change.mean()):+.1f}% "
            f"(от {100 * np.expm1(low):+.1f}% до {100 * np.expm1(high):+.1f}%)"
        )
        return Finding(verdict, evidence)

    def _changes(self, lab: Lab) -> pd.DataFrame:
        history, types = lab.history, lab.solution.buyer_types
        sales = monthly_sales(history)
        start = history.clean["date"].min()
        first_month = (history.pairs["first"].dt.year - start.year) * 12 + history.pairs["first"].dt.month - start.month
        first = history.grid(first_month, fill=np.inf)
        living = history.grid(history.pairs["deliveries"], fill=0) >= LIVING_DELIVERIES
        last_start = sales.shape[2] - WINDOW - 1
        events = []
        for shop, product in np.argwhere(living & (first >= WINDOW + 1) & (first <= last_start)):
            month = int(first[shop, product])
            similar = living[shop] & (types == types[product]) & (first[shop] <= 1)
            if similar.sum() >= 2:
                before = sales[shop, similar, month - WINDOW : month].sum()
                after = sales[shop, similar, month + 1 : month + 1 + WINDOW].sum()
                events.append((shop, np.log1p(after) - np.log1p(before)))
        return pd.DataFrame(events, columns=["shop", "change"])
