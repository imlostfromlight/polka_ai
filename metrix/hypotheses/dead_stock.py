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
USABLE_ERROR = 50


def is_silent_for_long(pairs: pd.DataFrame) -> pd.Series:
    """A candidate rule for products that were reordered before; the check shows it buries living ones."""
    return (pairs["deliveries"] > 1) & (pairs["silence"] > (pairs["rhythm"] * RHYTHMS).clip(lower=STARTER_SILENCE))


def past_and_returned(lab: Lab) -> tuple[pd.DataFrame, np.ndarray]:
    """Pairs as they looked on the cut day, and whether each was ordered again later."""
    past = build_history(lab.dataset, end=CUT, season=lab.history.season).pairs
    sales = lab.history.clean[~lab.history.clean["is_return"]]
    later = sales.loc[sales["date"] > CUT, KEY].drop_duplicates().assign(back=True)
    return past, past.merge(later, on=KEY, how="left")["back"].notna().to_numpy()


@dataclass(frozen=True)
class DeadStock:
    key: str = "dead_stock"
    claim: str = "Наше правило «сюда не продавать» реже ошибается, чем 10 недель тишины"

    def check(self, lab: Lab) -> Finding:
        past, came_back = past_and_returned(lab)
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
class OwnRhythm:
    key: str = "own_rhythm"
    claim: str = "По личному ритму заказов можно найти мёртвые товары"

    def check(self, lab: Lab) -> Finding:
        past, came_back = past_and_returned(lab)
        repeated = past["deliveries"] > 1
        common = "10 недель тишины"
        rules = {common: repeated & (past["silence"] > STARTER_SILENCE)} | {
            f"тишина дольше {n} своих ритмов": repeated & (past["silence"] > n * past["rhythm"]) for n in (2, 3, 4, 6)
        }
        if not all(flag.any() for flag in rules.values()):
            return Finding(Verdict.UNCLEAR, f"товаров с повторными заказами {int(repeated.sum())}, замолчавших мало")
        wrong = {name: 100 * came_back[flag].mean() for name, flag in rules.items()}
        table = pd.DataFrame(
            {"правило": list(rules), "найдено": [int(f.sum()) for f in rules.values()], "ошибок, %": wrong.values()}
        ).round(1)
        best = min((name for name in rules if name != common), key=wrong.get)
        evidence = (
            f"среди товаров с повторными заказами даже лучшее правило ({best}) ошибается в {wrong[best]:.0f}% случаев, "
            f"10 недель в {wrong[common]:.0f}%"
        )
        return Finding(Verdict.YES if wrong[best] < USABLE_ERROR else Verdict.NO, evidence, table)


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
