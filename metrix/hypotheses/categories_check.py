"""Are our categories more uniform than the usual ones, and do they survive a month?"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from metrix.categories import LEVELS, build_categories
from metrix.config import TIERS
from metrix.correction import correct
from metrix.forecast import Forecast
from metrix.history import build_history
from metrix.hypotheses.base import Finding, Lab, Verdict
from metrix.methods.shop_level import shop_levels, typical_and_gap
from metrix.methods.votes import fit_votes
from metrix.metrics import error_ratio
from metrix.shops import area_class, shop_class


def honest_grid(lab: Lab) -> Forecast:
    """The final forecast, where answered pairs were predicted without their own answers."""
    units = lab.solution.forecast.units.copy()
    units[lab.history.locate(lab.dataset.answers)] = lab.honest("votes")
    return Forecast(units, lab.solution.forecast.spread)


def category_error(lab: Lab, names: np.ndarray, units: np.ndarray) -> float:
    """Every answered pair is predicted by the median of its category."""
    rows, cols = lab.history.locate(lab.dataset.answers)
    cells = pd.DataFrame(
        {"category": names.ravel(), "col": np.tile(np.arange(units.shape[1]), len(units)), "units": units.ravel()}
    )
    typical = cells.groupby(["col", "category"])["units"].transform("median").to_numpy().reshape(units.shape)
    return error_ratio(typical[rows, cols], lab.facts)


@dataclass(frozen=True)
class DemandLevels:
    key: str = "demand_levels"
    claim: str = "Уровни спроса точнее, чем категории по типу или площади"

    def check(self, lab: Lab) -> Finding:
        forecast, outlets = honest_grid(lab), lab.dataset.outlets
        whole_shop = {"по типу точки (базовое)": shop_class(outlets), "по площади": area_class(outlets)}
        errors = {
            name: category_error(lab, np.repeat(np.asarray(label)[:, None], lab.history.shape[1], 1), forecast.units)
            for name, label in whole_shop.items()
        }
        for count in LEVELS:
            names = build_categories(forecast, lab.history, lab.solution.buyer_types, count)["category"].to_numpy()
            errors[f"{count} уровней спроса"] = category_error(lab, names.reshape(lab.history.shape), forecast.units)
        table = pd.DataFrame({"категории": list(errors), "ошибка, раз": [round(e, 2) for e in errors.values()]})
        ours, starter = errors[f"{TIERS} уровней спроса"], errors["по типу точки (базовое)"]
        evidence = f"ошибка {ours:.2f} раза при {TIERS} уровнях против {starter:.2f} по типу точки"
        return Finding(Verdict.YES if ours < starter else Verdict.NO, evidence, table)


@dataclass(frozen=True)
class BuyerLabels:
    key: str = "buyer_labels"
    claim: str = "Один ярлык «кто сюда ходит» на всю точку лучше, чем деление по площади"

    def check(self, lab: Lab) -> Finding:
        forecast, outlets = honest_grid(lab), lab.dataset.outlets
        types = lab.solution.buyer_types
        _, gap = typical_and_gap(lab.history)
        main_buyer = np.unique(types)[shop_levels(gap, types).argmax(1)]
        chain = outlets["is_key_account"].to_numpy() == 1
        labels = {"по площади": area_class(outlets), "по главному покупателю": np.where(chain, "KA", main_buyer)}
        errors = {
            name: category_error(lab, np.repeat(label.astype(str)[:, None], len(types), 1), forecast.units)
            for name, label in labels.items()
        }
        ours = category_error(
            lab, lab.solution.categories["category"].to_numpy().reshape(lab.history.shape), forecast.units
        )
        evidence = (
            f"ошибка с одним ярлыком {errors['по главному покупателю']:.2f} раза, "
            f"по площади {errors['по площади']:.2f}; "
            f"если к покупателю добавить силу спроса на каждый товар, {ours:.2f}"
        )
        better = errors["по главному покупателю"] < errors["по площади"]
        return Finding(Verdict.YES if better else Verdict.NO, evidence)


@dataclass(frozen=True)
class StableCategories:
    key: str = "stable_categories"
    claim: str = "Категории не прыгают, если убрать последний месяц"
    end: pd.Timestamp = pd.Timestamp("2026-10-31")

    def check(self, lab: Lab) -> Finding:
        past = build_history(lab.dataset, end=self.end, season=lab.history.season)
        forecast = correct(fit_votes(past).forecast, past, lab.dataset.answers)
        before = build_categories(forecast, past, lab.solution.buyer_types)["category"]
        changed = before.to_numpy() != lab.solution.categories["category"].to_numpy()
        evidence = f"без ноября категорию сменили {100 * changed.mean():.0f}% пар"
        return Finding(Verdict.YES if changed.mean() < 0.25 else Verdict.NO, evidence)
