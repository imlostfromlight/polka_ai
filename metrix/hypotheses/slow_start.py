"""Do sales of a surviving new product grow after the first months?"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from metrix.correction import placed_later
from metrix.hypotheses.base import Finding, Lab, range_by_shops, verdict_of_gain
from metrix.pairs import KEY

PERIOD_DAYS = 30
PERIODS = 7
EARLY, LATE = [1, 2, 3], [4, 5, 6]  # period 0 is the first delivery that fills the shelf


def sales_by_age(lab: Lab) -> pd.DataFrame:
    """Units without the seasonal wave in each 30 days of life, for products still ordered after 7 months."""
    history = lab.history
    placed = history.pairs[placed_later(history)]
    survived = placed[placed["last"] >= placed["first"] + pd.DateOffset(days=PERIOD_DAYS * PERIODS)]
    sales = history.clean[~history.clean["is_return"]].merge(survived[[*KEY, "first"]], on=KEY)
    level = history.season.per_day.stack()
    usual = level.reindex(pd.MultiIndex.from_arrays([sales["group"], sales["date"].dt.month])).to_numpy()
    age = (sales["date"] - sales["first"]).dt.days // PERIOD_DAYS
    return (
        sales.assign(age=age, units=sales["units"] / usual)
        .pivot_table(index=KEY, columns="age", values="units", aggfunc="sum", fill_value=0)
        .reindex(columns=range(PERIODS), fill_value=0)
    )


@dataclass(frozen=True)
class SlowStart:
    key: str = "slow_start"
    claim: str = "Продажи новинки сначала маленькие, а потом растут"

    def check(self, lab: Lab) -> Finding:
        ages = sales_by_age(lab)
        growth = (np.log1p(ages[LATE].mean(axis=1)) - np.log1p(ages[EARLY].mean(axis=1))).to_numpy()
        low, high = range_by_shops(growth, ages.index.get_level_values("outlet_id").to_numpy())
        table = ages.mean().round(1).rename("штук за 30 дней").rename_axis("период жизни").reset_index()
        early, late = ages[EARLY].to_numpy().mean(), ages[LATE].to_numpy().mean()
        evidence = (
            f"у {len(ages)} постановок, которые прожили больше 7 месяцев, в среднем {early:.0f} шт. "
            f"в месяцы 2-4 и {late:.0f} шт. в месяцы 5-7"
        )
        return Finding(verdict_of_gain(low, high), evidence, table)
