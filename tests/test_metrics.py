import numpy as np
import pytest

from metrix.metrics import error_ratio, shop_folds, wape, within_30


def test_should_give_one_for_a_perfect_forecast():
    assert error_ratio([3, 0, 8], [3, 0, 8]) == 1


def test_should_measure_how_many_times_off():
    assert error_ratio([1, 7], [3, 3]) == pytest.approx(2)


def test_should_share_the_absolute_error():
    assert wape([5, 10], [10, 10]) == pytest.approx(0.25)


def test_should_count_only_close_forecasts():
    assert within_30([13, 14, 5], [10, 10, 0]) == 0.5


def test_should_never_split_one_shop_between_training_and_check():
    shops = np.repeat(np.arange(20), 5)
    for train, check in shop_folds(shops):
        assert not set(shops[train]) & set(shops[check])
