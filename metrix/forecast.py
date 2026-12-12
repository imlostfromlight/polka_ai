"""What every method returns: units per month for every shop and product."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from metrix.history import History


@dataclass(frozen=True, eq=False)
class Forecast:
    units: np.ndarray
    spread: np.ndarray  # expected size of the mistake, on the ln(1 + units) scale

    @classmethod
    def without_spread(cls, units: np.ndarray) -> "Forecast":
        return cls(units=units, spread=np.ones_like(units))

    @property
    def log(self) -> np.ndarray:
        return np.log1p(self.units)

    def at(self, history: History, pairs: pd.DataFrame) -> np.ndarray:
        return self.units[history.locate(pairs)]
