"""Fifteen biggest forecasts, or fewer placements with a high chance to sell a pack?"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from metrix.config import MAX_NEW_PER_REP
from metrix.hypotheses.base import Finding, Lab, Verdict, range_by_shops
from metrix.money import chance_to_sell_a_pack, placement_money

HIGH_CHANCE = 0.7
CHANCES = (0.5, 0.6, HIGH_CHANCE, 0.8, 0.9)


@dataclass(frozen=True)
class SurerPlan:
    key: str = "surer_plan"
    claim: str = "Меньше постановок, но с высоким шансом: денег не меньше, а заморозки меньше"

    def check(self, lab: Lab) -> Finding:
        rows, cols = lab.history.locate(lab.dataset.answers)
        skus = lab.dataset.skus.iloc[cols]
        price, pack = skus["price_kzt"].to_numpy(), skus["min_pack"].to_numpy()
        units = lab.honest("votes")
        cells = pd.DataFrame(
            {
                "rep": lab.dataset.outlets["rep_id"].to_numpy()[rows],
                "score": units * price,
                "chance": chance_to_sell_a_pack(units, lab.solution.forecast.spread[rows, cols], pack),
                "money": placement_money(lab.facts, price, pack),
            }
        )
        plans = {"15 самых больших прогнозов": 0.0} | {f"шанс от {100 * c:.0f}%": c for c in CHANCES}
        chosen = {name: _choose(cells[cells["chance"] >= chance]) for name, chance in plans.items()}
        table = pd.DataFrame([_describe(name, plan) for name, plan in chosen.items()])
        biggest, surer = chosen["15 самых больших прогнозов"], chosen[f"шанс от {100 * HIGH_CHANCE:.0f}%"]
        money = _gain_by_rep(surer["money"], biggest["money"], cells["rep"])
        frozen = _gain_by_rep(surer["money"].clip(upper=0), biggest["money"].clip(upper=0), cells["rep"])
        evidence = (
            f"постановок {len(surer)} вместо {len(biggest)}; денег {surer['money'].sum() / 1e6:.1f} млн ₸ против "
            f"{biggest['money'].sum() / 1e6:.1f} (разница от {money[0]:+.1f} до {money[1]:+.1f}); "
            f"заморожено {-surer['money'].clip(upper=0).sum() / 1e6:.2f} против "
            f"{-biggest['money'].clip(upper=0).sum() / 1e6:.2f} (меньше на {frozen[0]:.2f}-{frozen[1]:.2f})"
        )
        return Finding(Verdict.YES if frozen[0] > 0 and money[1] >= 0 else Verdict.NO, evidence, table)


def _choose(cells: pd.DataFrame) -> pd.DataFrame:
    return cells.sort_values("score", ascending=False, kind="stable").groupby("rep").head(MAX_NEW_PER_REP)


def _gain_by_rep(new: pd.Series, old: pd.Series, rep: pd.Series) -> tuple[float, float]:
    """95% range of the total gain in millions when reps are redrawn."""
    reps = rep.unique()
    total = [money.groupby(rep.loc[money.index]).sum().reindex(reps, fill_value=0) for money in (new, old)]
    low, high = range_by_shops(((total[0] - total[1]) / 1e6).to_numpy(), reps)
    return low * len(reps), high * len(reps)


def _describe(name: str, plan: pd.DataFrame) -> dict:
    money = plan["money"]
    return {
        "план": name,
        "постановок": len(money),
        "млн ₸": round(money.sum() / 1e6, 2),
        "неудачных, %": round(100 * (money < 0).mean(), 1) if len(money) else np.nan,
        "заморожено, млн ₸": round(-money[money < 0].sum() / 1e6, 2),
    }
