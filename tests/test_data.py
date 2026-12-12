import pytest

from metrix.data import DataError, load_dataset
from tests.world import save_world


def test_should_load_every_table(dataset, world):
    assert len(dataset.outlets) == len(world["outlets"])
    assert len(dataset.shipments) == len(world["shipments"])
    assert list(dataset.answers.columns) == ["outlet_id", "sku_id", "units_per_month"]


def test_should_name_the_missing_file(world, tmp_path):
    folder = save_world({k: v for k, v in world.items() if k != "skus"}, tmp_path)
    with pytest.raises(DataError, match="skus.csv"):
        load_dataset(folder)


def test_should_name_the_missing_column(world, tmp_path):
    folder = save_world({**world, "skus": world["skus"].drop(columns="min_pack")}, tmp_path)
    with pytest.raises(DataError, match="min_pack"):
        load_dataset(folder)


def test_should_reject_pairs_with_an_unknown_outlet(world, tmp_path):
    broken = world["test_pairs"].assign(outlet_id="O9999")
    with pytest.raises(DataError, match="O9999"):
        load_dataset(save_world({**world, "test_pairs": broken}, tmp_path))
