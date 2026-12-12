"""How many buyer types are there? Let the computer group products by itself and compare."""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering

from metrix.correction import honest_forecast
from metrix.hypotheses.base import Finding, Lab, Verdict
from metrix.methods.shop_level import ShopLevel
from metrix.metrics import error_ratio

COUNTS = (1, 3, 4, 5, 6, 7, 8, 10)
NOTICEABLE = 0.01


@dataclass(frozen=True)
class FiveTypes:
    key: str = "five_types"
    claim: str = "Пять типов покупателей не хуже любого автоматического деления товаров"

    def check(self, lab: Lab) -> Finding:
        distance = np.clip(1 - lab.solution.model.links, 0, None)
        errors = {f"компьютер, групп: {n}": self._error(lab, _group(distance, n)) for n in COUNTS if n < len(distance)}
        ours = self._error(lab, lab.solution.buyer_types)
        table = pd.DataFrame({"деление": [*errors, "наши 5 типов"], "ошибка, раз": [*errors.values(), ours]}).round(3)
        best = min(errors, key=errors.get)
        evidence = (
            f"ошибка с нашими типами {ours:.2f} раза, лучшее автоматическое деление ({best}) даёт {errors[best]:.2f}"
        )
        return Finding(Verdict.YES if ours < errors[best] + NOTICEABLE else Verdict.NO, evidence, table)

    @staticmethod
    def _error(lab: Lab, groups: np.ndarray) -> float:
        forecast = ShopLevel("", "", lambda _: groups).forecast(lab.history)
        return error_ratio(honest_forecast(forecast, lab.history, lab.dataset.answers), lab.facts)


def _group(distance: np.ndarray, count: int) -> np.ndarray:
    if count == 1:
        return np.zeros(len(distance), int)
    return AgglomerativeClustering(count, metric="precomputed", linkage="average").fit_predict(distance)
