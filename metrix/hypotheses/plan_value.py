"""How much money does our choice of placements bring compared with the starter's choice?"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from metrix.hypotheses.base import Finding, Lab, Verdict
from metrix.money import expected_money, placement_money

PER_REP = 10


@dataclass(frozen=True)
class PlanValue:
    key: str = "plan_value"
    claim: str = "Наш выбор постановок приносит больше денег, чем базовый"

    def check(self, lab: Lab) -> Finding:
        rows, cols = lab.history.locate(lab.dataset.answers)
        skus = lab.dataset.skus.iloc[cols]
        price, pack = skus["price_kzt"].to_numpy(), skus["min_pack"].to_numpy()
        cells = pd.DataFrame(
            {"rep": lab.dataset.outlets["rep_id"].to_numpy()[rows], "money": placement_money(lab.facts, price, pack)}
        )
        ranking = {
            "базовое": lab.raw("starter") * price,
            "наше": expected_money(lab.honest("votes"), lab.solution.forecast.spread[rows, cols], price, pack),
            "идеальное": cells["money"].to_numpy(),
        }
        table = pd.DataFrame([self._result(name, cells, score) for name, score in ranking.items()])
        starter, ours = table.iloc[0], table.iloc[1]
        evidence = (
            f"по {PER_REP} постановок на ТП из пар с ответом: {ours['млн ₸']:.1f} млн ₸ по правилу кейса против "
            f"{starter['млн ₸']:.1f}, неудачных {ours['неудачных, %']:.0f}% против {starter['неудачных, %']:.0f}%"
        )
        return Finding(Verdict.YES if ours["млн ₸"] > starter["млн ₸"] else Verdict.NO, evidence, table)

    @staticmethod
    def _result(name: str, cells: pd.DataFrame, score: np.ndarray) -> dict:
        chosen = (
            cells.assign(score=score).sort_values("score", ascending=False, kind="stable").groupby("rep").head(PER_REP)
        )
        return {
            "выбор": name,
            "постановок": len(chosen),
            "млн ₸": round(chosen["money"].sum() / 1e6, 2),
            "неудачных, %": round(100 * (chosen["money"] < 0).mean(), 1),
        }
