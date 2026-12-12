"""All methods to compare. To test a new one, write it in this folder and add it here."""

import numpy as np

from metrix.buyer_types import buyer_types_of
from metrix.history import History
from metrix.methods.base import Method
from metrix.methods.recommender import Recommender
from metrix.methods.shop_level import ShopLevel
from metrix.methods.shop_median import ShopMedian
from metrix.methods.similar_shops import Clusters, Neighbours
from metrix.methods.starter import Starter
from metrix.methods.votes import Votes
from metrix.shops import area_class, shop_class


def _official_groups(history: History) -> np.ndarray:
    return history.dataset.skus["group"].to_numpy()


METHODS: tuple[Method, ...] = (
    Starter(),
    ShopMedian("area", "медиана по площади, с неудачами", area_class),
    ShopMedian("type", "медиана по типу точки, с неудачами", shop_class),
    ShopLevel("level_official", "уровень точки по официальной группе товара", _official_groups),
    ShopLevel("level_buyers", "уровень точки по типу покупателя", buyer_types_of),
    Clusters(),
    Recommender(),
    Neighbours(),
    Votes(),
)


def method(name: str) -> Method:
    return next(m for m in METHODS if m.name == name)
