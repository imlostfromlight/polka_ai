"""Go back to 30 June, score the placements of July-September, then look at what happened."""

from dataclasses import dataclass

import pandas as pd
from sklearn.metrics import roc_auc_score

from metrix.history import build_history
from metrix.hypotheses.base import Finding, Lab, Verdict
from metrix.methods.registry import method
from metrix.money import packs_in_two_months
from metrix.season import flat_season

CUT = pd.Timestamp("2026-06-30")
WINDOW_END = pd.Timestamp("2026-09-30")
PARTS = 5


@dataclass(frozen=True)
class Replay:
    key: str = "replay"
    claim: str = "Провал постановки можно предсказать заранее"

    def check(self, lab: Lab) -> Finding:
        placed = self._placements(lab)
        table = (
            placed.assign(part=pd.qcut(placed["score"].rank(method="first"), PARTS, labels=range(1, PARTS + 1)))
            .groupby("part", observed=True)
            .agg(placements=("failed", "size"), failed=("failed", "mean"), expected_packs=("score", "median"))
            .round(3)
            .reset_index()
        )
        worst, best = table["failed"].iloc[0], table["failed"].iloc[-1]
        frozen = placed["failed"] * placed["pack_price"]
        weakest = placed["score"].rank(method="first") <= 0.4 * len(placed)
        quality = roc_auc_score(placed["failed"], -placed["score"]) if placed["failed"].nunique() > 1 else 0.5
        frozen_share = 100 * frozen[weakest].sum() / max(frozen.sum(), 1)
        evidence = (
            f"из {len(placed)} постановок без второго заказа осталось {100 * worst:.0f}% в худшей пятой части "
            f"и {100 * best:.0f}% в лучшей; на худшие 40% пришлось {frozen_share:.0f}% "
            f"замороженных денег; AUC {quality:.2f}"
        )
        return Finding(Verdict.YES if worst > 2 * best and quality > 0.6 else Verdict.NO, evidence, table)

    def _placements(self, lab: Lab) -> pd.DataFrame:
        # the year's season and the answers were unknown in June, so neither is used here
        past = build_history(lab.dataset, end=CUT, season=flat_season(lab.dataset.skus["group"]))
        outlets = lab.dataset.outlets
        pairs = lab.history.pairs
        old = pairs["outlet_id"].isin(outlets.loc[outlets["opened_at"].isna(), "outlet_id"])
        placed = pairs[old & (pairs["first"] > CUT) & (pairs["first"] <= WINDOW_END)]
        rows, cols = past.locate(placed)
        skus = lab.dataset.skus.iloc[cols]
        units = method("votes").forecast(past).units[rows, cols]
        return placed.assign(
            failed=placed["deliveries"] == 1,
            score=packs_in_two_months(units, skus["min_pack"].to_numpy()),
            pack_price=(skus["min_pack"] * skus["price_kzt"]).to_numpy(),
        )
