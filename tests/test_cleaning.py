import pandas as pd
import pytest

from metrix.cleaning import clean_shipments
from metrix.data import DataError
from tests.world import SKUS


def shipments(*rows):
    table = pd.DataFrame(rows, columns=["doc_id", "outlet_id", "sku_id", "doc_type", "units", "amount_kzt"])
    return table.assign(date=pd.Timestamp("2026-03-02"))


# a batch of normal lines, so the usual discount can be measured
NORMAL = [(f"N{n}", "O1", "S19", "отгрузка", 12, 7527) for n in range(20)]


def cleaned_units(row):
    result = clean_shipments(shipments(*NORMAL, row), SKUS)
    return result.loc[result["doc_id"] == row[0], "units"].tolist()


def test_should_drop_repeated_document_lines():
    line = ("D1", "O1", "S19", "отгрузка", 24, 15054)
    assert len(clean_shipments(shipments(*NORMAL, line, line), SKUS)) == len(NORMAL) + 1


@pytest.mark.parametrize("wrong_units", [242, 0, 2])
def test_should_restore_wrong_units_from_the_money_column(wrong_units):
    assert cleaned_units(("D1", "O1", "S19", "отгрузка", wrong_units, 15054)) == [24]


def test_should_keep_correct_units():
    assert cleaned_units(("D1", "O1", "S19", "отгрузка", 36, 22581)) == [36]


def test_should_keep_returns_negative():
    assert cleaned_units(("D1", "O1", "S19", "возврат", -12, -7527)) == [-12]


def test_should_fail_clearly_when_money_never_matches_prices():
    with pytest.raises(DataError, match="цен"):
        clean_shipments(shipments(("D1", "O1", "S19", "отгрузка", 12, 1)), SKUS)


def test_should_not_change_the_input_table():
    source = shipments(*NORMAL, ("D1", "O1", "S19", "отгрузка", 0, 15054))
    before = source.copy()
    clean_shipments(source, SKUS)
    pd.testing.assert_frame_equal(source, before)
