"""The organisers' metrics and honest splits."""

from collections.abc import Iterator

import numpy as np
from numpy.typing import ArrayLike
from sklearn.model_selection import GroupKFold

FOLDS = 5
REPEATS = 5


def error_ratio(forecast: ArrayLike, fact: ArrayLike) -> float:
    """How many times the forecast is off on average; 1.0 is perfect."""
    gap = np.log1p(np.asarray(forecast, float)) - np.log1p(np.asarray(fact, float))
    return float(np.exp(np.abs(gap).mean()))


def wape(forecast: ArrayLike, fact: ArrayLike) -> float:
    fact = np.asarray(fact, float)
    return float(np.abs(np.asarray(forecast, float) - fact).sum() / fact.sum())


def within_30(forecast: ArrayLike, fact: ArrayLike) -> float:
    fact = np.asarray(fact, float)
    sold = fact > 0
    return float((np.abs(np.asarray(forecast, float) - fact)[sold] <= 0.3 * fact[sold]).mean())


def shop_folds(shops: np.ndarray) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """Scored shops never appear in val_pairs, so a shop must not be in training and check at once."""
    for seed in range(REPEATS):
        yield from GroupKFold(FOLDS, shuffle=True, random_state=seed).split(shops, groups=shops)
