import numpy as np
import pytest

from metrix.categories import CHAIN, build_categories, demand_tiers


def test_should_put_every_shop_in_a_category_for_every_product(solution, dataset):
    assert len(solution.categories) == len(dataset.outlets) * len(dataset.skus)
    assert not solution.categories.duplicated(["outlet_id", "sku_id"]).any()
    assert solution.categories["category"].notna().all()


def test_should_keep_chains_apart(solution, dataset):
    chains = set(dataset.outlets.loc[dataset.outlets["is_key_account"] == 1, "outlet_id"])
    is_chain = solution.categories["outlet_id"].isin(chains)
    assert (solution.categories.loc[is_chain, "category"] == CHAIN).all()
    assert (solution.categories.loc[~is_chain, "category"] != CHAIN).all()


def test_should_use_three_to_six_categories_and_one_for_chains(solution):
    counts = solution.categories[solution.categories["category"] != CHAIN].groupby("sku_id")["category"].nunique()
    assert counts.between(3, 6).all()


def test_should_order_tiers_from_weak_to_strong():
    demand = np.array([1.0, 100, 10, 1.1, 101, 11])
    assert demand_tiers(demand, 3).tolist() == [0, 2, 1, 0, 2, 1]


def test_should_reject_a_forbidden_number_of_tiers(solution, history):
    with pytest.raises(ValueError, match="3"):
        build_categories(solution.forecast, history, solution.buyer_types, tiers=7)
