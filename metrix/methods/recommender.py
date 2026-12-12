"""Matrix factorisation, the way film services guess ratings: shops are viewers, products are films."""

from dataclasses import dataclass

import numpy as np

from metrix.config import SEED
from metrix.forecast import Forecast
from metrix.history import History
from metrix.methods.shop_level import typical_and_gap

PENALTY = 3.0
ROUNDS = 15


def _solve(known: np.ndarray, values: np.ndarray, factors: np.ndarray) -> np.ndarray:
    penalty = PENALTY * np.eye(factors.shape[1])
    return np.array(
        [
            np.linalg.solve(factors[k].T @ factors[k] + penalty, factors[k].T @ v[k])
            for k, v in zip(known, values, strict=True)
        ]
    )


@dataclass(frozen=True)
class Recommender:
    name: str = "recommender"
    about: str = "рекомендательная система (разложение таблицы «точка × товар»)"
    factors: int = 3

    def forecast(self, history: History) -> Forecast:
        typical, gap = typical_and_gap(history)
        known = ~np.isnan(gap)
        products = np.random.default_rng(SEED).normal(0, 0.1, (gap.shape[1], self.factors))
        for _ in range(ROUNDS):
            shops = _solve(known, gap, products)
            products = _solve(known.T, gap.T, shops)
        return Forecast.without_spread(np.expm1(np.maximum(typical + shops @ products.T, 0)))
