"""Everything known on a given day. Cutting it earlier lets us replay the past honestly."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from metrix.cleaning import clean_shipments
from metrix.config import HISTORY_END
from metrix.data import Dataset
from metrix.pairs import summarise_pairs
from metrix.season import Season, measure_season


@dataclass(frozen=True, eq=False)
class History:
    dataset: Dataset
    end: pd.Timestamp
    season: Season
    shipments: pd.DataFrame
    clean: pd.DataFrame
    pairs: pd.DataFrame

    @property
    def shape(self) -> tuple[int, int]:
        return len(self.dataset.outlets), len(self.dataset.skus)

    def locate(self, pairs: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
        """Row and column of each pair on the "shops x products" grid."""
        rows = pd.Index(self.dataset.outlets["outlet_id"]).get_indexer(pairs["outlet_id"])
        cols = pd.Index(self.dataset.skus["sku_id"]).get_indexer(pairs["sku_id"])
        if (rows < 0).any() or (cols < 0).any():
            raise KeyError("pairs contain an unknown outlet_id or sku_id")
        return rows, cols

    def grid(self, values: pd.Series, fill: float) -> np.ndarray:
        """Spread values of `self.pairs` over the grid."""
        result = np.full(self.shape, fill, dtype=float)
        result[self.locate(self.pairs.loc[values.index])] = values.to_numpy()
        return result


def build_history(dataset: Dataset, end: pd.Timestamp = HISTORY_END, season: Season | None = None) -> History:
    shipments = dataset.shipments[dataset.shipments["date"] <= end]
    clean = clean_shipments(shipments, dataset.skus)
    season = season or measure_season(clean, end)
    return History(dataset, end, season, shipments, clean, summarise_pairs(clean, season, end))
