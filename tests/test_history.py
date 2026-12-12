import numpy as np
import pandas as pd
import pytest

from metrix.history import build_history
from metrix.pairs import summarise_pairs
from metrix.season import flat_season, measure_season

END = pd.Timestamp("2026-11-29")


def lines(*rows):
    table = pd.DataFrame(rows, columns=["date", "units"])
    return table.assign(
        date=pd.to_datetime(table["date"]), outlet_id="O1", sku_id="S19", group="Напитки", is_return=table["units"] < 0
    )


def pair(*rows):
    return summarise_pairs(lines(*rows), flat_season(["Напитки"]), END).iloc[0]


def test_should_measure_sales_from_the_first_delivery():
    row = pair(("2026-08-31", 60), ("2026-10-01", 31))
    assert row["age"] == 91
    assert row["rate"] == pytest.approx(91 / 91 * 30.4)


def test_should_subtract_returns():
    assert pair(("2026-08-31", 91), ("2026-09-30", -91))["rate"] == 0


def test_should_count_delivery_days_and_silence():
    row = pair(("2026-08-31", 12), ("2026-08-31", 12), ("2026-11-20", 12))
    assert row["deliveries"] == 2
    assert row["silence"] == 9


def test_should_find_the_strong_months():
    months = pd.date_range("2025-12-01", "2026-11-01", freq="MS")
    table = pd.DataFrame({"date": months, "units": [100 if m.month in (6, 7) else 50 for m in months]})
    clean = table.assign(outlet_id="O1", sku_id="S19", group="Напитки", is_return=False)
    season = measure_season(clean, END)
    assert season.level("Напитки", [6, 7]) > 1.5 > 1 > season.level("Напитки", [1, 2])


def test_should_hide_everything_after_the_cut(dataset):
    past = build_history(dataset, end=pd.Timestamp("2026-06-30"), season=flat_season(dataset.skus["group"]))
    assert past.clean["date"].max() <= pd.Timestamp("2026-06-30")
    assert past.shipments["date"].max() <= pd.Timestamp("2026-06-30")


def test_should_place_pairs_on_the_grid(history, dataset):
    rows, cols = history.locate(dataset.answers)
    assert (dataset.outlets["outlet_id"].to_numpy()[rows] == dataset.answers["outlet_id"]).all()
    assert (dataset.skus["sku_id"].to_numpy()[cols] == dataset.answers["sku_id"]).all()


def test_should_fill_unknown_cells(history):
    grid = history.grid(history.pairs["rate"], fill=np.nan)
    assert grid.shape == history.shape
    assert np.isnan(grid).sum() == grid.size - len(history.pairs)
