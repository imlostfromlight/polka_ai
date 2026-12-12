"""Which rule finds dead products without burying the living ones?"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from metrix.history import build_history
from metrix.hypotheses.base import Finding, Lab, Verdict
from metrix.money import packs_in_two_months
from metrix.pairs import KEY
from metrix.plan import is_dead, is_hopeless

CUT = pd.Timestamp("2026-08-31")
STARTER_SILENCE = 70
RHYTHMS = 4


def is_silent_for_long(pairs: pd.DataFrame) -> pd.Series:
    """A candidate rule for products that were reordered before; the check shows it buries living ones."""
    return (pairs["deliveries"] > 1) & (pairs["silence"] > (pairs["rhythm"] * RHYTHMS).clip(lower=STARTER_SILENCE))


@dataclass(frozen=True)
class DeadStock:
    key: str = "dead_stock"
    claim: str = "Наше правило «сюда не продавать» реже ошибается, чем 10 недель тишины"

    def check(self, lab: Lab) -> Finding:
        past = build_history(lab.dataset, end=CUT, season=lab.history.season).pairs
        sales = lab.history.clean[~lab.history.clean["is_return"]]
        later = sales.loc[sales["date"] > CUT, KEY].drop_duplicates().assign(back=True)
        came_back = past.merge(later, on=KEY, how="left")["back"].notna().to_numpy()
        rules = {
            "10 недель тишины (базовое)": past["silence"] > STARTER_SILENCE,
            "один завоз и больше 8 недель тишины (наше)": is_dead(past),
            "были повторы, тишина дольше 4 ритмов (отвергнуто)": is_silent_for_long(past),
        }
        table = pd.DataFrame(
            {
                "правило": list(rules),
                "найдено": [int(flag.sum()) for flag in rules.values()],
                "ошибок, %": [
                    round(100 * came_back[flag].mean(), 1) if flag.any() else np.nan for flag in rules.values()
                ],
            }
        )
        starter, ours = table["ошибок, %"].iloc[0], table["ошибок, %"].iloc[1]
        evidence = f"потом заказали снова {ours:.0f}% найденных нами пар против {starter:.0f}% у базового правила"
        return Finding(Verdict.YES if ours < starter else Verdict.NO, evidence, table)


@dataclass(frozen=True)
class HopelessPlacements:
    key: str = "hopeless"
    claim: str = "Если ждём меньше половины партии за 2 месяца, товар действительно не пойдёт"

    def check(self, lab: Lab) -> Finding:
        _, cols = lab.history.locate(lab.dataset.answers)
        skus = lab.dataset.skus.iloc[cols]
        pack, money = skus["min_pack"].to_numpy(), lab.facts * skus["price_kzt"].to_numpy()
        stop = is_hopeless(lab.honest("votes"), pack)
        if not stop.any():
            return Finding(Verdict.UNCLEAR, "таких пар 0")
        right = (packs_in_two_months(lab.facts, pack) < 1)[stop].mean()
        evidence = (
            f"под запрет попало {100 * stop.mean():.0f}% пар, из них {100 * right:.0f}% не продали бы и одной партии; "
            f"теряем {100 * money[stop].sum() / money.sum():.0f}% продаж в тенге"
        )
        return Finding(Verdict.YES if right > 0.8 else Verdict.NO, evidence)
