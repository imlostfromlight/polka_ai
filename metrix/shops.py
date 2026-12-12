"""What is known about a shop before its first order."""

import numpy as np
import pandas as pd


def relative_area(outlets: pd.DataFrame) -> np.ndarray:
    """Log area compared with shops of the same type; a missing area counts as typical."""
    typical = outlets.groupby("type")["area_m2"].transform("median").fillna(outlets["area_m2"].median())
    log_area = np.log(outlets["area_m2"].fillna(typical))
    return (log_area - log_area.groupby(outlets["type"]).transform("mean")).to_numpy()


def shop_class(outlets: pd.DataFrame) -> np.ndarray:
    """The organisers' categories: shop type, with key accounts apart."""
    return np.where(outlets["is_key_account"] == 1, "KA", outlets["type"])


def is_chain(outlets: pd.DataFrame) -> np.ndarray:
    """Key accounts: they already carry almost the whole range."""
    return outlets["is_key_account"].to_numpy() == 1


def area_class(outlets: pd.DataFrame) -> np.ndarray:
    """The usual 50 / 100 / 200 m2 split, with key accounts apart."""
    area = outlets["area_m2"].fillna(outlets.groupby("type")["area_m2"].transform("median")).fillna(0)
    size = pd.cut(area, [-1, 50, 100, 200, np.inf], labels=["до 50", "50-100", "100-200", "больше 200"])
    return np.where(outlets["is_key_account"] == 1, "KA", size.astype(str))


def passport(outlets: pd.DataFrame) -> np.ndarray:
    """Intercept, type, locality, district and relative area as numbers."""
    flags = pd.get_dummies(outlets[["type", "locality", "district"]]).to_numpy(float)
    return np.column_stack([np.ones(len(outlets)), relative_area(outlets), flags])
