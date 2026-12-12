"""Learn from the pairs with answers how forecasts for empty shelves differ from reality."""

import numpy as np
import pandas as pd
from sklearn.linear_model import RidgeCV
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler

from metrix.config import FAILED_AFTER_DAYS
from metrix.forecast import Forecast
from metrix.history import History
from metrix.metrics import shop_folds

STANDING_DELIVERIES = 2
MEAN_ABS_OF_NORMAL = np.sqrt(2 / np.pi)


def is_failed(pairs: pd.DataFrame) -> pd.Series:
    return (pairs["deliveries"] == 1) & (pairs["age"] > FAILED_AFTER_DAYS)


def placed_later(history: History) -> pd.Series:
    """Placements made during the year in shops that already worked with us."""
    start = history.clean["date"].min().replace(day=1) + pd.DateOffset(months=2)
    outlets = history.dataset.outlets
    old = history.pairs["outlet_id"].isin(outlets.loc[outlets["opened_at"].isna(), "outlet_id"])
    return old & (history.pairs["first"] >= start) & (history.pairs["age"] > FAILED_AFTER_DAYS)


def _failure_rate_by_product(history: History) -> np.ndarray:
    placed = history.pairs[placed_later(history)]
    rate = is_failed(placed).groupby(placed["sku_id"]).mean()
    return rate.reindex(history.dataset.skus["sku_id"]).fillna(rate.mean() if len(rate) else 0.0).to_numpy()


def _features(forecast: Forecast, history: History, rows: np.ndarray, cols: np.ndarray) -> np.ndarray:
    outlets, skus = history.dataset.outlets, history.dataset.skus
    products = (history.grid(history.pairs["deliveries"], fill=0) > 0).sum(1)
    failed = history.grid(is_failed(history.pairs).astype(float), fill=0).sum(1)
    log = forecast.log[rows, cols]
    return np.column_stack(
        [
            log,
            log**2,
            forecast.spread[rows, cols],
            np.log1p(products)[rows],
            (failed / np.maximum(products, 1))[rows],
            _failure_rate_by_product(history)[cols],
            outlets["opened_at"].notna().to_numpy(float)[rows],
            np.log(skus["min_pack"].to_numpy(float))[cols],
            np.log(skus["price_kzt"].to_numpy(float))[cols],
            pd.get_dummies(skus["group"]).to_numpy(float)[cols],
        ]
    )


def _model() -> Pipeline:
    return make_pipeline(StandardScaler(), RidgeCV(np.logspace(-1, 3, 9)))


def honest_forecast(forecast: Forecast, history: History, answers: pd.DataFrame) -> np.ndarray:
    """Corrected forecast for the answered pairs, each made without seeing answers from the same shop."""
    rows, cols = history.locate(answers)
    features = _features(forecast, history, rows, cols)
    target = np.log1p(answers["units_per_month"].to_numpy(float))
    total, times = np.zeros(len(target)), np.zeros(len(target))
    for train, check in shop_folds(rows):
        total[check] += _model().fit(features[train], target[train]).predict(features[check])
        times[check] += 1
    return np.expm1(np.maximum(total / times, 0))


def correct(forecast: Forecast, history: History, answers: pd.DataFrame) -> Forecast:
    """Products that already sell keep their forecast: the answers describe empty shelves only."""
    rows, cols = history.locate(answers)
    target = np.log1p(answers["units_per_month"].to_numpy(float))
    model = _model().fit(_features(forecast, history, rows, cols), target)
    every_row, every_col = (index.ravel() for index in np.indices(history.shape))
    corrected = model.predict(_features(forecast, history, every_row, every_col)).reshape(history.shape)
    standing = history.grid(history.pairs["deliveries"], fill=0) >= STANDING_DELIVERIES
    mistakes = np.abs(np.log1p(honest_forecast(forecast, history, answers)) - target).mean()
    scale = mistakes / (MEAN_ABS_OF_NORMAL * forecast.spread[rows, cols].mean())
    return Forecast(
        units=np.where(standing, forecast.units, np.expm1(np.maximum(corrected, 0))), spread=forecast.spread * scale
    )
