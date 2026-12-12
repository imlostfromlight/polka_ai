"""Where the forecast works, where it fails, and what the first orders of a new shop are worth."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from metrix.correction import honest_forecast
from metrix.forecast import Forecast
from metrix.hypotheses.base import Finding, Lab, Verdict, log_error, range_by_shops, verdict_of_gain
from metrix.metrics import error_ratio

EVEN = 1.15
NOTICEABLE_OVERESTIMATE = 1.2


def answered(lab: Lab) -> pd.DataFrame:
    outlets = lab.dataset.outlets.assign(
        history=np.where(lab.dataset.outlets["opened_at"].isna(), "старая точка", "новая точка")
    )
    return (
        lab.dataset.answers.merge(outlets[["outlet_id", "type", "history"]], on="outlet_id")
        .merge(lab.dataset.skus[["sku_id", "name", "group"]], on="sku_id")
        .assign(starter=lab.raw("starter"), ours=lab.honest("votes"))
    )


@dataclass(frozen=True)
class EvenAccuracy:
    key: str = "even_accuracy"
    claim: str = "Прогноз одинаково точен для всех групп товаров"

    def check(self, lab: Lab) -> Finding:
        cells = answered(lab)
        rows = [
            (
                slice_name,
                value,
                len(part),
                *(round(error_ratio(part[m], part["units_per_month"]), 2) for m in ("starter", "ours")),
            )
            for slice_name in ("group", "type", "history")
            for value, part in cells.groupby(slice_name)
        ]
        table = pd.DataFrame(rows, columns=["срез", "значение", "пар", "базовое", "наше"])
        groups = table[table["срез"] == "group"].sort_values("наше")
        best, worst = groups.iloc[0], groups.iloc[-1]
        evidence = (
            f"лучше всего {best['значение']} ({best['наше']:.2f} раза), "
            f"хуже всего {worst['значение']} ({worst['наше']:.2f} раза)"
        )
        return Finding(Verdict.YES if worst["наше"] < EVEN * best["наше"] else Verdict.NO, evidence, table)


@dataclass(frozen=True)
class Overestimate:
    key: str = "overestimate"
    claim: str = "Если судить по точкам, где товар уже стоит, ожидания по новинкам завышены"

    def check(self, lab: Lab) -> Finding:
        cells = answered(lab)
        times = cells["starter"] / cells["units_per_month"].clip(lower=0.5)
        by_group = times.groupby(cells["group"]).median().round(1).sort_values()
        table = by_group.rename("завышено, раз").reset_index()
        evidence = (
            f"обычная пара завышена в {times.median():.1f} раза, сильнее всего {by_group.index[-1]} "
            f"(в {by_group.iloc[-1]:.1f}); наш прогноз это уже учитывает: сумма прогноза к факту "
            f"{cells['ours'].sum() / cells['units_per_month'].sum():.2f}"
        )
        return Finding(Verdict.YES if times.median() > NOTICEABLE_OVERESTIMATE else Verdict.NO, evidence, table)


@dataclass(frozen=True)
class BiggestMisses:
    key: str = "biggest_misses"
    claim: str = "Самые большие промахи случаются в одной группе товаров"

    def check(self, lab: Lab) -> Finding:
        cells = answered(lab)
        misses = cells.assign(miss=log_error(cells["ours"], cells["units_per_month"])).nlargest(10, "miss")
        leader = misses["group"].value_counts()
        table = misses[["outlet_id", "type", "name", "ours", "units_per_month"]].round(1)
        evidence = f"{leader.iloc[0]} из 10 самых больших промахов в группе «{leader.index[0]}»"
        return Finding(Verdict.YES if leader.iloc[0] >= 8 else Verdict.NO, evidence, table)


@dataclass(frozen=True)
class FirstOrders:
    key: str = "new_shops"
    claim: str = "Первые заказы новой точки помогают прогнозу"

    def check(self, lab: Lab) -> Finding:
        cells = answered(lab)
        new = (cells["history"] == "новая точка").to_numpy()
        if not new.any():
            return Finding(Verdict.UNCLEAR, "новых точек с ответами 0")
        model = lab.solution.model
        passport = Forecast(np.expm1(np.maximum(model.expected, 0)), np.sqrt(model.variance))
        before = honest_forecast(passport, lab.history, lab.dataset.answers)
        gain = log_error(before, lab.facts) - log_error(cells["ours"].to_numpy(), lab.facts)
        verdict = verdict_of_gain(*range_by_shops(gain[new], cells["outlet_id"].to_numpy()[new]))
        evidence = (
            f"только тип, площадь и район: {error_ratio(before[new], lab.facts[new]):.2f} раза, "
            f"с первыми заказами: {error_ratio(cells['ours'][new], lab.facts[new]):.2f}; "
            f"у старых точек {error_ratio(cells['ours'][~new], lab.facts[~new]):.2f} ({new.sum()} пар в новых точках)"
        )
        return Finding(verdict, evidence)
