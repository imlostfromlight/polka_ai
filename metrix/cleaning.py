"""Remove repeated lines and restore wrong quantities."""

import numpy as np
import pandas as pd

from metrix.data import DataError

RETURN = "возврат"
LINE_KEY = ["doc_id", "sku_id", "units", "doc_type"]
TRUSTED_PAID_SHARE = (0.9, 1.0)


def clean_shipments(shipments: pd.DataFrame, skus: pd.DataFrame) -> pd.DataFrame:
    """Units that disagree with the paid amount are recalculated from it and rounded to whole packs."""
    lines = shipments.drop_duplicates(LINE_KEY).merge(
        skus[["sku_id", "group", "price_kzt", "min_pack"]], on="sku_id", how="left"
    )
    full_price_units = lines["amount_kzt"].abs() / lines["price_kzt"]
    paid_share = full_price_units / lines["units"].abs().replace(0, np.nan)
    trusted = paid_share.between(*TRUSTED_PAID_SHARE)
    if not trusted.any():
        raise DataError("Суммы отгрузок не сходятся с ценами товаров: проверьте shipments.csv и skus.csv.")
    usual_share = paid_share[trusted].median()
    packs = (full_price_units / usual_share / lines["min_pack"]).round().clip(lower=1)
    restored = packs * lines["min_pack"] * np.sign(lines["amount_kzt"])
    return lines.assign(
        units=lines["units"].where(trusted, restored).astype(int), is_return=lines["doc_type"] == RETURN
    ).drop(columns=["price_kzt", "min_pack"])
