"""The organisers' starter notebook, repeated exactly. It scores 0 points."""

from dataclasses import dataclass

import numpy as np

from metrix.cleaning import LINE_KEY, RETURN
from metrix.forecast import Forecast
from metrix.history import History
from metrix.methods.signal import median_by_class
from metrix.pairs import KEY
from metrix.shops import shop_class


@dataclass(frozen=True)
class Starter:
    name: str = "starter"
    about: str = "базовое решение: медиана по типу точки, без неудачных постановок"

    def forecast(self, history: History) -> Forecast:
        lines = history.shipments.drop_duplicates(LINE_KEY)
        sales = lines[(lines["doc_type"] != RETURN) & (lines["units"] > 0)]
        pairs = sales.groupby(KEY).agg(first=("date", "min"), lines=("date", "size"))
        units = lines.groupby(KEY)["units"].sum().reindex(pairs.index).clip(lower=0)
        months = (history.end.year - pairs["first"].dt.year) * 12 + history.end.month - pairs["first"].dt.month + 1
        rate = (units / months)[pairs["lines"] >= 2]
        grid = np.full(history.shape, np.nan)
        grid[history.locate(rate.reset_index())] = rate.to_numpy()
        return Forecast.without_spread(median_by_class(grid, shop_class(history.dataset.outlets)))
