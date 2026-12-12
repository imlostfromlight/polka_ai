"""What a hypothesis is and the lab where it is checked."""

from dataclasses import dataclass, field
from enum import Enum
from functools import lru_cache
from typing import Protocol

import numpy as np
import pandas as pd

from metrix.config import SEED
from metrix.correction import honest_forecast
from metrix.data import Dataset
from metrix.history import History
from metrix.methods.base import Method
from metrix.methods.registry import method
from metrix.pipeline import Solution, solve

DRAWS = 2000


class Verdict(Enum):
    YES = "подтвердилась"
    NO = "не подтвердилась"
    UNCLEAR = "данных мало"


@dataclass(frozen=True, eq=False)
class Finding:
    verdict: Verdict
    evidence: str
    table: pd.DataFrame = field(default_factory=pd.DataFrame)


@lru_cache(maxsize=32)
def _honest(chosen: Method, history: History) -> np.ndarray:
    return honest_forecast(chosen.forecast(history), history, history.dataset.answers)


@dataclass(frozen=True, eq=False)
class Lab:
    """The solved case plus honest forecasts for the pairs with answers."""

    dataset: Dataset
    solution: Solution

    @classmethod
    def open(cls, dataset: Dataset) -> "Lab":
        return cls(dataset, solve(dataset))

    @property
    def history(self) -> History:
        return self.solution.history

    @property
    def facts(self) -> np.ndarray:
        return self.dataset.answers["units_per_month"].to_numpy(float)

    def raw(self, name: str) -> np.ndarray:
        return method(name).forecast(self.history).at(self.history, self.dataset.answers)

    def honest(self, name: str) -> np.ndarray:
        return _honest(method(name), self.history)


class Hypothesis(Protocol):
    key: str
    claim: str

    def check(self, lab: Lab) -> Finding: ...


def log_error(forecast: np.ndarray, facts: np.ndarray) -> np.ndarray:
    return np.abs(np.log1p(forecast) - np.log1p(facts))


def range_by_shops(values: np.ndarray, shops: np.ndarray) -> tuple[float, float]:
    """95% range of the mean when whole shops are redrawn: pairs of one shop are not independent."""
    _, shop = np.unique(shops, return_inverse=True)
    total, size = np.bincount(shop, values), np.bincount(shop)
    draws = np.random.default_rng(SEED).multinomial(len(size), np.full(len(size), 1 / len(size)), DRAWS)
    low, high = np.quantile((draws @ total) / (draws @ size), [0.025, 0.975])
    return float(low), float(high)


def verdict_of_gain(low: float, high: float) -> Verdict:
    if low > 0:
        return Verdict.YES
    return Verdict.NO if high < 0 else Verdict.UNCLEAR
