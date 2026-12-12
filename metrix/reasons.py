"""One phrase for the sales rep: why this row is in the plan."""

import numpy as np

from metrix.history import History
from metrix.methods.votes import VotesModel

NOTICEABLE_VOTE = 0.05


def number(value: float) -> str:
    return f"{value:,.0f}".replace(",", " ")


def why_new(model: VotesModel, history: History, row: int, col: int, units: float) -> str:
    votes = model.votes(row, col)
    sells_well = model.signal[row] > model.expected[row]
    best = [k for k in np.argsort(-votes, kind="stable")[:2] if votes[k] > NOTICEABLE_VOTE and sells_well[k]]
    names = history.dataset.skus["name"].to_numpy()
    if not best:
        return f"Точки такого типа и района обычно берут этот товар, ждём {number(units)} шт. в месяц."
    proof = " и ".join(f"{names[k]} ({number(np.expm1(model.signal[row, k]))} шт. в месяц)" for k in best)
    return f"Точка уже хорошо берёт {proof}. Покупатели те же, ждём {number(units)} шт. в месяц."


def why_dead(silence: int, frozen: float) -> str:
    return f"Завезли один раз, второго заказа нет уже {silence} дн. Лежит партия на {number(frozen)} ₸."


def why_not(typical: float, units: float, pack: int) -> str:
    return (
        f"Похожие по типу точки берут {number(typical)} шт. в месяц, но здесь мало таких покупателей. "
        f"Ждём {units:.1f} шт., партия {pack} шт. не разойдётся."
    )


def why_current(deliveries: int, silence: int) -> str:
    return f"Товар продаётся. Поставок за год: {deliveries}, последняя {silence} дн. назад."
