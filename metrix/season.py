"""How much stronger or weaker each month is for each product group."""

from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np
import pandas as pd

MONTHS = range(1, 13)


@dataclass(frozen=True, eq=False)
class Season:
    per_day: pd.DataFrame  # product group x calendar month, 1.0 is a usual day of the year

    def level(self, group: str, months: Iterable[int]) -> float:
        return float(self.per_day.loc[group, list(months)].mean())

    def usual_days(self, groups: pd.Series, starts: pd.Series, end: pd.Timestamp) -> np.ndarray:
        """Days from each start to the end, where a strong day counts for more than one."""
        calendar = pd.date_range(starts.min(), end)
        total = self.per_day[calendar.month].cumsum(axis=1).to_numpy()
        before = np.column_stack([np.zeros(len(total)), total])
        rows = self.per_day.index.get_indexer(groups)
        return total[rows, -1] - before[rows, (starts - calendar[0]).dt.days]


def flat_season(groups: Iterable[str]) -> Season:
    return Season(pd.DataFrame(1.0, index=sorted(set(groups)), columns=MONTHS))


def measure_season(clean: pd.DataFrame, end: pd.Timestamp) -> Season:
    """Only pairs sold all year are used, otherwise new placements would look like growth."""
    sales = clean[~clean["is_return"]]
    start = sales["date"].min().replace(day=1)
    days = pd.date_range(start, end)
    span = sales.groupby(["outlet_id", "sku_id"])["date"].agg(["min", "max"])
    all_year = span[(span["min"] < start + pd.DateOffset(months=2)) & (span["max"] >= end - pd.DateOffset(months=2))]
    steady = sales.merge(all_year.reset_index()[["outlet_id", "sku_id"]], on=["outlet_id", "sku_id"])
    monthly = steady.pivot_table(index="group", columns=steady["date"].dt.month, values="units", aggfunc="sum")
    per_day = monthly / pd.Series(days.month).value_counts()
    relative = per_day.div(monthly.sum(axis=1) / len(days), axis=0)
    return Season(relative.reindex(index=sorted(clean["group"].unique()), columns=MONTHS).fillna(1.0))
