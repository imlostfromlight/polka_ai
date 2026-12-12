"""Median of similar shops, with failed placements counted."""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd

from metrix.forecast import Forecast
from metrix.history import History
from metrix.methods.signal import log_sales, median_by_class


@dataclass(frozen=True)
class ShopMedian:
    name: str
    about: str
    classify: Callable[[pd.DataFrame], np.ndarray]

    def forecast(self, history: History) -> Forecast:
        return Forecast.without_spread(
            np.expm1(median_by_class(log_sales(history), self.classify(history.dataset.outlets)))
        )
