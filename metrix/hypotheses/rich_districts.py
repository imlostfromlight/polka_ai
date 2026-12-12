"""Districts where premium sold better in the first two months: do later premium placements survive there?"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from metrix.data import Dataset
from metrix.history import build_history
from metrix.hypotheses.base import Finding, Lab, Verdict
from metrix.hypotheses.formats import placements
from metrix.season import flat_season

PREMIUM = ("S13", "S14", "S18", "S21")
JUDGED_FROM = pd.Timestamp("2026-02-01")
THIRD = 3


def district_strength(dataset: Dataset, products: tuple[str, ...] = PREMIUM) -> pd.Series:
    """Sales against the usual for shop type, seen only before the placements we judge."""
    end = JUDGED_FROM - pd.Timedelta("1D")
    pairs = build_history(dataset, end=end, season=flat_season(dataset.skus["group"])).pairs
    known = pairs[pairs["sku_id"].isin(products)].merge(
        dataset.outlets[["outlet_id", "type", "district"]], on="outlet_id"
    )
    log = np.log1p(known["target_rate"])
    gap = log - log.groupby([known["type"], known["sku_id"]]).transform("mean")
    return gap.groupby(known["district"]).mean().sort_values()


@dataclass(frozen=True)
class RichDistricts:
    key: str = "rich_districts"
    claim: str = "Премиальные товары реже проваливаются в «премиум-районах»"

    def check(self, lab: Lab) -> Finding:
        strength, placed = district_strength(lab.dataset), placements(lab)
        third = len(strength) // THIRD
        premium = placed["sku_id"].isin(PREMIUM)
        strong = placed["district"].isin(strength.index[len(strength) - third :])
        weak = placed["district"].isin(strength.index[:third])
        table = pd.DataFrame(
            {
                "товары": ["премиум", "остальные"],
                "сильные районы, провалов %": [
                    100 * placed.loc[k & strong, "failed"].mean() for k in (premium, ~premium)
                ],
                "слабые районы, провалов %": [100 * placed.loc[k & weak, "failed"].mean() for k in (premium, ~premium)],
            }
        ).round(1)
        if table.isna().any(axis=None):
            return Finding(Verdict.UNCLEAR, f"сравнить нечего: премиальных постановок {int(premium.sum())}")
        gaps = table.iloc[:, 2] - table.iloc[:, 1]
        closed = premium & ~strong
        evidence = (
            f"без второго заказа {table.iloc[0, 1]:.0f}% премиальных постановок в сильных районах "
            f"({', '.join(strength.index[::-1][:third])}) и {table.iloc[0, 2]:.0f}% в слабых, "
            f"у остальных товаров {table.iloc[1, 1]:.0f}% и {table.iloc[1, 2]:.0f}%; "
            f"полный запрет вне сильных районов спас бы {placed.loc[closed, 'frozen'].sum() / 1e6:.1f} млн ₸ разово, "
            f"но отнял бы {placed.loc[closed, 'monthly'].sum() / 1e6:.1f} млн ₸ продаж каждый месяц"
        )
        return Finding(Verdict.YES if gaps.iloc[0] > max(gaps.iloc[1], 0) else Verdict.NO, evidence, table)
