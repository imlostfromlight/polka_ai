"""Look for shops with a similar profile and copy how they sell the product."""

from dataclasses import dataclass

import numpy as np
from sklearn.cluster import KMeans
from sklearn.neighbors import NearestNeighbors

from metrix.buyer_types import buyer_types_of
from metrix.config import SEED
from metrix.forecast import Forecast
from metrix.history import History
from metrix.methods.shop_level import shop_levels, typical_and_gap

CAUTION = 3


@dataclass(frozen=True)
class Neighbours:
    name: str = "neighbours"
    about: str = "ближайшие похожие точки (kNN по профилю)"
    count: int = 100

    def forecast(self, history: History) -> Forecast:
        groups = buyer_types_of(history)
        typical, gap = typical_and_gap(history)
        profile = shop_levels(gap, groups)
        count = min(self.count, len(gap) - 1)
        nearest = NearestNeighbors(n_neighbors=count).fit(profile).kneighbors(return_distance=False)
        own_level = profile[:, np.searchsorted(np.unique(groups), groups)]
        known = ~np.isnan(gap)
        total = np.where(known, gap, 0)[nearest].sum(1) + CAUTION * own_level
        return Forecast.without_spread(np.expm1(np.maximum(typical + total / (known[nearest].sum(1) + CAUTION), 0)))


@dataclass(frozen=True)
class Clusters:
    name: str = "clusters"
    about: str = "кластеры похожих точек (k-means по профилю)"
    count: int = 20

    def forecast(self, history: History) -> Forecast:
        typical, gap = typical_and_gap(history)
        profile = shop_levels(gap, buyer_types_of(history))
        count = min(self.count, len(gap) // 5)
        label = KMeans(count, n_init=5, random_state=SEED).fit_predict(profile)
        member = label[:, None] == np.arange(count)
        known = ~np.isnan(gap)
        average = (member.T @ np.where(known, gap, 0)) / np.maximum(member.T.astype(int) @ known.astype(int), 1)
        return Forecast.without_spread(np.expm1(np.maximum(typical + average[label], 0)))
