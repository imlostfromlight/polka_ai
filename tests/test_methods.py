import numpy as np
import pytest

from metrix.correction import correct, honest_forecast
from metrix.forecast import Forecast
from metrix.methods.registry import METHODS
from metrix.methods.votes import fit_votes
from metrix.metrics import error_ratio


@pytest.mark.parametrize("method", METHODS, ids=lambda m: m.name)
def test_should_forecast_every_cell(method, history):
    units = method.forecast(history).units
    assert units.shape == history.shape
    assert np.isfinite(units).all()
    assert (units >= 0).all()


def test_should_give_methods_unique_names():
    assert len({m.name for m in METHODS}) == len(METHODS)


def test_should_repeat_the_starter_median(history):
    starter = next(m for m in METHODS if m.name == "starter").forecast(history)
    outlets, skus = history.dataset.outlets, history.dataset.skus
    row = outlets.index[outlets["type"] == "АЗС"]
    col = skus.index[skus["sku_id"] == "S19"][0]
    assert len(set(starter.units[row, col])) == 1


def test_should_beat_the_starter_when_products_share_buyers(history, dataset):
    by_name = {m.name: m.forecast(history) for m in METHODS}
    facts = dataset.answers["units_per_month"]
    error = {k: error_ratio(f.at(history, dataset.answers), facts) for k, f in by_name.items()}
    assert error["votes"] < error["starter"]


def test_should_link_products_with_the_same_buyers(history):
    links = fit_votes(history).links
    position = {sku: n for n, sku in enumerate(history.dataset.skus["sku_id"])}
    assert links[position["S10"], position["S24"]] > links[position["S10"], position["S19"]]


def test_should_explain_a_forecast_with_products_the_shop_already_has(history):
    model = fit_votes(history)
    known = ~np.isnan(model.signal)
    row, col = np.argwhere(~known & (known.sum(1) > 1)[:, None])[0]
    votes = model.votes(row, col)
    assert (votes[~known[row]] == 0).all()
    assert model.expected[row, col] + votes.sum() == pytest.approx(model.mean[row, col])


def test_should_remove_a_constant_overestimate(history, dataset):
    facts = dataset.answers["units_per_month"].to_numpy()
    rows, cols = history.locate(dataset.answers)
    units = np.full(history.shape, 10.0)
    units[rows, cols] = facts * 3 + 2
    too_high = Forecast(units=units, spread=np.full(history.shape, 0.5))
    fixed = honest_forecast(too_high, history, dataset.answers)
    assert error_ratio(fixed, facts) < error_ratio(too_high.at(history, dataset.answers), facts)


def test_should_not_correct_products_that_already_stand(history, dataset):
    raw = fit_votes(history).forecast
    fixed = correct(raw, history, dataset.answers)
    standing = history.grid(history.pairs["deliveries"], fill=0) >= 2
    np.testing.assert_allclose(fixed.units[standing], raw.units[standing])
    assert not np.allclose(fixed.units[~standing], raw.units[~standing])
