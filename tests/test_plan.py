import numpy as np
import pandas as pd
import pytest

from metrix.config import MAX_NEW_PER_REP, MAX_NEW_PER_SHOP
from metrix.forecast import Forecast
from metrix.money import SCENARIOS, chance_to_sell_a_pack, expected_money, placement_money
from metrix.plan import empty_shelves, is_dead, new_placements, supervisor_summary
from metrix.shops import is_chain


def new_rows(solution):
    return solution.plan[solution.plan["action"] == "new"]


def test_should_lose_one_pack_when_it_does_not_sell_in_two_months():
    assert placement_money(units=5, price=100, pack=12) == -1200


def test_should_earn_one_month_of_sales_otherwise():
    assert placement_money(units=6, price=100, pack=12) == 600


def test_should_value_a_risky_placement_below_a_safe_one():
    safe = expected_money(np.array([7.0]), np.array([0.01]), price=100, pack=12)
    risky = expected_money(np.array([7.0]), np.array([0.9]), price=100, pack=12)
    assert safe[0] == pytest.approx(700, rel=0.05)
    assert risky[0] < safe[0]


def test_should_spread_outcomes_as_wide_as_the_forecast_error():
    assert SCENARIOS.mean() == pytest.approx(0, abs=1e-9)
    assert SCENARIOS.std() == pytest.approx(1)


def test_should_know_the_chance_to_sell_a_pack():
    chance = chance_to_sell_a_pack(np.array([1.0, 6.0, 60.0]), np.full(3, 0.5), pack=12)
    assert chance[0] < 0.05
    assert chance[1] == pytest.approx(0.5, abs=0.05)
    assert chance[2] > 0.95


def test_should_list_as_current_only_products_that_sell(solution):
    assert (solution.plan.loc[solution.plan["action"] == "current", "units"] > 0).all()


def test_should_respect_the_limits_per_rep_and_shop(solution, dataset):
    chains = dataset.outlets.loc[is_chain(dataset.outlets), "outlet_id"]
    ordinary = new_rows(solution)[~new_rows(solution)["outlet_id"].isin(chains)]
    assert new_rows(solution).groupby("rep_id").size().max() <= MAX_NEW_PER_REP
    assert ordinary.groupby("outlet_id").size().max() <= MAX_NEW_PER_SHOP


def test_should_limit_new_products_in_ordinary_shops_but_not_in_chains(solution, history, dataset):
    shelves = empty_shelves(history, dataset.answers.iloc[:0])
    roomy = shelves["row"].mode()[0]
    units = np.where(np.arange(history.shape[0])[:, None] == roomy, 9000.0, 100.0) * np.ones(history.shape)
    great = Forecast(units=units, spread=np.full(history.shape, 0.1))

    def offered(chain):
        chosen = new_placements(shelves.assign(chain=chain), great, solution.model, history)
        return (chosen["row"] == roomy).sum()

    assert offered(chain=False) == MAX_NEW_PER_SHOP
    assert offered(chain=True) > MAX_NEW_PER_SHOP


def test_should_mark_shelves_of_chains(history, dataset):
    shelves = empty_shelves(history, dataset.answers.iloc[:0])
    chains = set(dataset.outlets.loc[is_chain(dataset.outlets), "outlet_id"])
    assert shelves["chain"].any()
    assert (shelves["chain"] == shelves["outlet_id"].isin(chains)).all()


def test_should_offer_only_own_shops(solution, dataset):
    owner = dataset.outlets.set_index("outlet_id")["rep_id"]
    assert (solution.plan["outlet_id"].map(owner) == solution.plan["rep_id"]).all()


def test_should_offer_only_products_never_shipped_and_not_in_answers(solution, dataset):
    taken = set(zip(dataset.shipments["outlet_id"], dataset.shipments["sku_id"], strict=True))
    taken |= set(zip(dataset.answers["outlet_id"], dataset.answers["sku_id"], strict=True))
    offered = set(zip(new_rows(solution)["outlet_id"], new_rows(solution)["sku_id"], strict=True))
    assert offered
    assert not offered & taken


def test_should_give_each_pair_one_action(solution):
    assert not solution.plan.duplicated(["outlet_id", "sku_id"]).any()
    assert set(solution.plan["action"]) == {"current", "new", "do_not_sell"}


def test_should_stop_selling_products_that_were_delivered_once_and_forgotten(solution, history):
    pairs = history.pairs
    dead = pairs[(pairs["deliveries"] == 1) & (pairs["silence"] > 56)]
    action = solution.plan.set_index(["outlet_id", "sku_id"])["action"]
    assert len(dead)
    assert (action.loc[list(zip(dead["outlet_id"], dead["sku_id"], strict=True))] == "do_not_sell").all()


def test_should_keep_products_that_were_reordered_even_after_a_long_silence(solution, history):
    pairs = history.pairs
    repeated = pairs[pairs["deliveries"] > 1]
    action = solution.plan.set_index(["outlet_id", "sku_id"])["action"]
    assert repeated["silence"].max() > 56
    assert (action.loc[list(zip(repeated["outlet_id"], repeated["sku_id"], strict=True))] == "current").all()


def test_should_call_dead_only_a_product_that_was_never_reordered():
    pairs = pd.DataFrame({"deliveries": [1, 1, 5], "silence": [57, 20, 200]})
    assert is_dead(pairs).tolist() == [True, False, False]


def test_should_never_offer_a_product_that_will_not_sell_half_a_pack(solution, history, dataset):
    lottery = Forecast(units=np.full(history.shape, 1.0), spread=np.full(history.shape, 3.0))
    shelves = empty_shelves(history, dataset.answers)
    assert new_placements(shelves, lottery, solution.model, history).empty


def test_should_summarise_a_plan_without_new_placements(solution, dataset):
    summary = supervisor_summary(solution.plan[solution.plan["action"] != "new"], dataset.reps)
    assert (summary["new_placements"] == 0).all()
    assert (summary["current_kzt"] > 0).all()


def test_should_count_money_and_weight_from_units(solution, dataset):
    row = new_rows(solution).iloc[0]
    sku = dataset.skus.set_index("sku_id").loc[row["sku_id"]]
    assert row["amount_kzt"] == pytest.approx(row["units"] * sku["price_kzt"], abs=1)
    assert row["kg"] == pytest.approx(row["units"] * sku["weight_kg"], abs=0.01)


def test_should_explain_every_row(solution):
    assert solution.plan["reason"].str.len().gt(10).all()
