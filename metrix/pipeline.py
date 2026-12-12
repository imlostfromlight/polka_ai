"""From raw files to every answer, in one call."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from metrix.buyer_types import buyer_types_of
from metrix.categories import build_categories
from metrix.correction import correct
from metrix.data import Dataset
from metrix.forecast import Forecast
from metrix.history import History, build_history
from metrix.methods.votes import VotesModel, fit_votes
from metrix.plan import build_plan


@dataclass(frozen=True, eq=False)
class Solution:
    history: History
    model: VotesModel
    forecast: Forecast
    buyer_types: np.ndarray
    categories: pd.DataFrame
    forecast_table: pd.DataFrame
    plan: pd.DataFrame


def solve(dataset: Dataset) -> Solution:
    history = build_history(dataset)
    model = fit_votes(history)
    forecast = correct(model.forecast, history, dataset.answers)
    buyer_types = buyer_types_of(history)
    return Solution(
        history=history,
        model=model,
        forecast=forecast,
        buyer_types=buyer_types,
        categories=build_categories(forecast, history, buyer_types),
        forecast_table=dataset.questions.assign(units_per_month=forecast.at(history, dataset.questions).round(2)),
        plan=build_plan(forecast, model, history),
    )
