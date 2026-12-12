"""Check the answer against the rules of the case and write the files."""

import shutil
from pathlib import Path

import pandas as pd

from metrix.categories import CHAIN
from metrix.config import MAX_NEW_PER_REP, ROOT
from metrix.data import Dataset
from metrix.pairs import KEY
from metrix.pipeline import Solution
from metrix.plan import ACTIONS

METHOD_PAGE = ROOT / "method.md"
MAX_CATEGORIES = 6


class SubmissionError(Exception):
    """The answer breaks a rule of the case."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise SubmissionError(message)


def _common_pairs(left: pd.DataFrame, right: pd.DataFrame) -> int:
    return len(left[KEY].merge(right[KEY].drop_duplicates(), on=KEY))


def check_submission(categories: pd.DataFrame, forecast: pd.DataFrame, plan: pd.DataFrame, dataset: Dataset) -> None:
    unknown = set(plan["action"]) - set(ACTIONS)
    _require(not unknown, f"неизвестное действие в плане: {', '.join(sorted(unknown))}")
    new = plan[plan["action"] == "new"]
    _require(
        not (new.groupby("rep_id").size() > MAX_NEW_PER_REP).any(), f"у ТП больше {MAX_NEW_PER_REP} новых постановок"
    )
    _require(not plan.duplicated(["outlet_id", "sku_id"]).any(), "пара встречается в плане дважды")
    _require(_common_pairs(new, dataset.shipments) == 0, "в новых постановках есть товар, который уже отгружали")
    _require(_common_pairs(new, dataset.answers) == 0, "в новых постановках есть пара из val_pairs")
    owner = dataset.outlets.set_index("outlet_id")["rep_id"]
    _require((plan["outlet_id"].map(owner) == plan["rep_id"]).all(), "в плане есть точка чужого ТП")
    _require(len(forecast) == len(dataset.questions), "прогноз есть не для всех пар")
    _require(forecast["units_per_month"].ge(0).all(), "в прогнозе есть пустые или отрицательные значения")
    _require(
        len(categories) == len(dataset.outlets) * len(dataset.skus) and categories["category"].notna().all(),
        "категория есть не у всех пар",
    )
    counts = categories[categories["category"] != CHAIN].groupby("sku_id")["category"].nunique()
    _require(not (counts > MAX_CATEGORIES).any(), f"у товара больше {MAX_CATEGORIES} категорий")


def write_submission(solution: Solution, folder: Path) -> None:
    check_submission(solution.categories, solution.forecast_table, solution.plan, solution.history.dataset)
    folder.mkdir(parents=True, exist_ok=True)
    solution.categories.to_csv(folder / "categories.csv", index=False)
    solution.forecast_table.to_csv(folder / "forecast.csv", index=False)
    solution.plan.to_csv(folder / "plan.csv", index=False)
    shutil.copyfile(METHOD_PAGE, folder / "method.md")
