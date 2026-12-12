"""Load the organisers' files and stop early when something is wrong with them."""

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

COLUMNS = {
    "outlets": ["outlet_id", "type", "area_m2", "district", "locality", "is_key_account", "opened_at", "rep_id"],
    "skus": ["sku_id", "name", "group", "price_kzt", "weight_kg", "min_pack"],
    "reps": ["rep_id", "rep_name", "supervisor_id"],
    "shipments": ["doc_id", "date", "outlet_id", "sku_id", "doc_type", "units", "amount_kzt"],
    "val_pairs": ["outlet_id", "sku_id", "units_per_month"],
    "test_pairs": ["outlet_id", "sku_id"],
}


class DataError(Exception):
    """The data folder cannot be used; the message says what to fix."""


@dataclass(frozen=True, eq=False)
class Dataset:
    outlets: pd.DataFrame
    skus: pd.DataFrame
    reps: pd.DataFrame
    shipments: pd.DataFrame
    answers: pd.DataFrame
    questions: pd.DataFrame


def _read(folder: Path, name: str) -> pd.DataFrame:
    path = folder / f"{name}.csv"
    if not path.is_file():
        raise DataError(f"Нет файла {path}. Распакуйте папку data/ из архива кейса или укажите путь через --data.")
    table = pd.read_csv(path)
    missing = [column for column in COLUMNS[name] if column not in table.columns]
    if missing:
        raise DataError(f"В файле {name}.csv нет колонок: {', '.join(missing)}.")
    return table


def _check_ids(name: str, table: pd.DataFrame, outlets: pd.DataFrame, skus: pd.DataFrame) -> None:
    for column, known in (("outlet_id", outlets["outlet_id"]), ("sku_id", skus["sku_id"])):
        unknown = table.loc[~table[column].isin(known), column].unique()
        if len(unknown):
            raise DataError(f"В файле {name}.csv есть неизвестные {column}: {', '.join(map(str, unknown[:5]))}.")


def load_dataset(folder: Path) -> Dataset:
    tables = {name: _read(Path(folder), name) for name in COLUMNS}
    for name in ("shipments", "val_pairs", "test_pairs"):
        _check_ids(name, tables[name], tables["outlets"], tables["skus"])
    return Dataset(
        outlets=tables["outlets"],
        skus=tables["skus"],
        reps=tables["reps"],
        shipments=tables["shipments"].assign(date=pd.to_datetime(tables["shipments"]["date"])),
        answers=tables["val_pairs"][COLUMNS["val_pairs"]],
        questions=tables["test_pairs"][COLUMNS["test_pairs"]],
    )
