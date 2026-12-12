"""New products go to big shops first; kiosks and cafes get only the hits."""

from dataclasses import dataclass

import pandas as pd

from metrix.correction import is_failed, placed_later
from metrix.hypotheses.base import Finding, Lab, Verdict

SMALL = ("киоск", "кафе")
HITS = 10


def placements(lab: Lab) -> pd.DataFrame:
    """Placements of the year in old shops, with their outcome and money."""
    placed = lab.history.pairs[placed_later(lab.history)]
    table = placed.merge(lab.dataset.outlets[["outlet_id", "type", "district"]], on="outlet_id").merge(
        lab.dataset.skus[["sku_id", "price_kzt", "min_pack"]], on="sku_id"
    )
    failed = is_failed(table)
    return table.assign(
        failed=failed,
        frozen=(table["price_kzt"] * table["min_pack"]).where(failed, 0),
        monthly=(table["price_kzt"] * table["target_rate"]).where(~failed, 0),
    )


def early_hits(lab: Lab) -> pd.Index:
    """Products that stood in most shops before the placements we judge."""
    pairs = lab.history.pairs
    start = pairs["first"].min().replace(day=1) + pd.DateOffset(months=2)
    return pairs.loc[pairs["first"] < start, "sku_id"].value_counts().index[:HITS]


def small_shop_failures(placed: pd.DataFrame, hit: pd.Series) -> tuple[float, float]:
    """Failure share of hits and of other products inside kiosks and cafes."""
    small = placed["type"].isin(SMALL)
    return placed.loc[small & hit, "failed"].mean(), placed.loc[small & ~hit, "failed"].mean()


@dataclass(frozen=True)
class BigFormats:
    key: str = "big_formats"
    claim: str = "Если в киоски и кафе ставить только хиты, провалов станет меньше"

    def check(self, lab: Lab) -> Finding:
        placed = placements(lab)
        hit = placed["sku_id"].isin(early_hits(lab))
        hits, others = small_shop_failures(placed, hit)
        if pd.isna(hits) or pd.isna(others):
            return Finding(Verdict.UNCLEAR, "хитов или остальных товаров в киосках и кафе 0")
        stop = placed["type"].isin(SMALL) & ~hit
        table = (100 * placed.groupby("type")["failed"].mean()).round(0).sort_values().rename("без второго заказа, %")
        evidence = (
            f"в киосках и кафе проваливается {100 * hits:.0f}% хитов и {100 * others:.0f}% остальных; "
            f"с правилом провалов было бы {100 * placed.loc[~stop, 'failed'].mean():.0f}% "
            f"вместо {100 * placed['failed'].mean():.0f}%; "
            f"не заморозили бы {placed.loc[stop, 'frozen'].sum() / 1e6:.1f} "
            f"из {placed['frozen'].sum() / 1e6:.1f} млн ₸, но теряли бы {placed.loc[stop, 'monthly'].sum() / 1e6:.1f} "
            f"из {placed['monthly'].sum() / 1e6:.0f} млн ₸ продаж каждый месяц"
        )
        return Finding(Verdict.YES if hits < others else Verdict.NO, evidence, table.reset_index())
