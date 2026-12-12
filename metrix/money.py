"""What a placement is worth, by the organisers' rule."""

from statistics import NormalDist

import numpy as np
from numpy.typing import ArrayLike

MONTHS_TO_SELL_A_PACK = 2
_QUANTILES = np.array([NormalDist().inv_cdf((k + 0.5) / 20) for k in range(20)])
SCENARIOS = _QUANTILES / _QUANTILES.std()  # equally likely outcomes, in units of the expected mistake


def packs_in_two_months(units: ArrayLike, pack: ArrayLike) -> np.ndarray:
    return MONTHS_TO_SELL_A_PACK * np.asarray(units, float) / pack


def placement_money(units: ArrayLike, price: ArrayLike, pack: ArrayLike) -> np.ndarray:
    """Two months of sales, or minus one pack when not even that pack sells."""
    sells = packs_in_two_months(units, pack) >= 1
    return np.where(sells, MONTHS_TO_SELL_A_PACK * np.asarray(units, float) * price, -np.asarray(pack * price, float))


def expected_money(units: np.ndarray, spread: np.ndarray, price: ArrayLike, pack: ArrayLike) -> np.ndarray:
    """Average over weak and strong outcomes, so an uncertain placement is worth less than a safe one."""
    log = np.log1p(units)
    outcomes = [np.expm1(np.maximum(log + step * spread, 0)) for step in SCENARIOS]
    return np.mean([placement_money(outcome, price, pack) for outcome in outcomes], axis=0)
