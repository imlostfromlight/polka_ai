"""Every product a shop already sells votes for the new one.

Products that usually rise and fall together across shops get a strong vote.
Technically it is a multivariate normal model fitted with EM on an incomplete table.
"""

from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from metrix.forecast import Forecast
from metrix.history import History
from metrix.methods.signal import log_sales, usable_pairs
from metrix.shops import passport

ROUNDS = 20
NOISE, NOISE_PER_DELIVERY = 0.05, 0.6
PASSPORT_PENALTY = 10.0
PRIOR_SHOPS, PRIOR_VARIANCE = 10, 0.5


@dataclass(frozen=True, eq=False)
class VotesModel:
    signal: np.ndarray  # ln(1 + units), NaN where the product was never delivered
    noise: np.ndarray
    expected: np.ndarray  # forecast from the shop's passport only
    covariance: np.ndarray
    mean: np.ndarray
    variance: np.ndarray

    @property
    def links(self) -> np.ndarray:
        scale = np.sqrt(np.diag(self.covariance))
        return self.covariance / np.outer(scale, scale)

    @property
    def forecast(self) -> Forecast:
        return Forecast(units=np.expm1(np.maximum(self.mean, 0)), spread=np.sqrt(self.variance))

    def votes(self, row: int, col: int) -> np.ndarray:
        """How much each product of the shop moves the forecast away from the passport one."""
        known = np.flatnonzero(~np.isnan(self.signal[row]))
        block = self.covariance[np.ix_(known, known)] + np.diag(self.noise[row, known])
        weight = np.linalg.solve(block, self.covariance[known, col])
        result = np.zeros(len(self.covariance))
        result[known] = weight * (self.signal[row, known] - self.expected[row, known])
        return result


def _fill_gaps(
    signal: np.ndarray, noise: np.ndarray, expected: np.ndarray, covariance: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Most likely sales of every product in every shop, their variance, and the new covariance sum."""
    mean, variance = expected.copy(), np.tile(np.diag(covariance), (len(signal), 1))
    scatter = np.zeros_like(covariance)
    for row, known in enumerate(~np.isnan(signal)):
        cross = covariance[:, known]
        gain = cross @ np.linalg.inv(covariance[np.ix_(known, known)] + np.diag(noise[row, known]))
        shift = gain @ (signal[row, known] - expected[row, known])
        left = covariance - gain @ cross.T
        mean[row] = expected[row] + shift
        variance[row] = np.diag(left)
        scatter += left + np.outer(shift, shift)
    return mean, np.maximum(variance, 0), scatter


def _passport_weights(features: np.ndarray, target: np.ndarray) -> np.ndarray:
    penalty = PASSPORT_PENALTY * np.eye(features.shape[1])
    penalty[0, 0] *= 0.01
    return np.linalg.solve(features.T @ features + penalty, features.T @ target)


def _first_weights(features: np.ndarray, signal: np.ndarray) -> np.ndarray:
    columns = [
        _passport_weights(features[known], values[known])
        for known, values in zip(~np.isnan(signal.T), signal.T, strict=True)
    ]
    return np.column_stack(columns)


@lru_cache(maxsize=8)
def fit_votes(history: History) -> VotesModel:
    signal = log_sales(history)
    deliveries = usable_pairs(history)["deliveries"]
    noise = history.grid(NOISE + NOISE_PER_DELIVERY / deliveries, np.nan)
    features = passport(history.dataset.outlets)
    weights = _first_weights(features, signal)
    products = signal.shape[1]
    covariance = np.eye(products) * 0.3 + 0.4
    for _ in range(ROUNDS):
        expected = features @ weights
        mean, _, scatter = _fill_gaps(signal, noise, expected, covariance)
        covariance = (scatter + np.eye(products) * PRIOR_SHOPS * PRIOR_VARIANCE) / (len(signal) + PRIOR_SHOPS)
        weights = _passport_weights(features, mean)
    expected = features @ weights
    mean, variance, _ = _fill_gaps(signal, noise, expected, covariance)
    return VotesModel(signal, noise, expected, covariance, mean, variance)


@dataclass(frozen=True)
class Votes:
    name: str = "votes"
    about: str = "каждый товар точки голосует за новый"

    def forecast(self, history: History) -> Forecast:
        return fit_votes(history).forecast
