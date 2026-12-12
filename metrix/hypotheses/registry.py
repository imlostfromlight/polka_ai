"""All hypotheses. To test a new one, write a class with `key`, `claim` and `check`, then add it here."""

from metrix.hypotheses.accuracy import BiggestMisses, EvenAccuracy, FirstOrders, Overestimate
from metrix.hypotheses.base import Hypothesis
from metrix.hypotheses.better_method import BetterMethod
from metrix.hypotheses.cannibalisation import Cannibalisation
from metrix.hypotheses.categories_check import BuyerLabels, DemandLevels, StableCategories
from metrix.hypotheses.combo import Combo
from metrix.hypotheses.dead_stock import DeadStock, HopelessPlacements, OwnRhythm
from metrix.hypotheses.five_types import FiveTypes
from metrix.hypotheses.formats import BigFormats
from metrix.hypotheses.plan_value import PlanValue
from metrix.hypotheses.replay import Replay
from metrix.hypotheses.rich_districts import RichDistricts
from metrix.hypotheses.slow_start import SlowStart
from metrix.hypotheses.surer_plan import SurerPlan

HYPOTHESES: tuple[Hypothesis, ...] = (
    BetterMethod("beats_starter", "Наш метод точнее базового решения", "votes", "starter", ("starter",)),
    BetterMethod(
        "failures_matter",
        "Неудачные постановки нужно считать, а не выбрасывать",
        "type",
        "starter",
        ("type", "starter"),
    ),
    BetterMethod("area_beats_type", "Площадь важнее типа точки", "area", "type"),
    BetterMethod(
        "buyers_beat_groups", "Тип покупателя важнее официальной группы товара", "level_buyers", "level_official"
    ),
    BetterMethod("complex_beats_simple", "Сложный метод лучше простого правила", "votes", "level_buyers"),
    BetterMethod("votes_beat_recommender", "Голоса товаров точнее рекомендательной системы", "votes", "recommender"),
    Combo("combo_kids", "Детский шоколад лучше живёт там, где берут детский сок", "S24", "S15"),
    Combo("combo_energy_kids", "Детский шоколад лучше живёт там, где берут энергетик", "S19", "S15"),
    Combo("combo_energy_bar", "Шоколадный батончик лучше живёт там, где берут энергетик", "S19", "S01"),
    Combo("combo_premium", "Премиальный шоколад лучше живёт там, где берут тёмный", "S13", "S14"),
    Replay(),
    DeadStock(),
    HopelessPlacements(),
    Cannibalisation(),
    EvenAccuracy(),
    BiggestMisses(),
    FirstOrders(),
    DemandLevels(),
    StableCategories(),
    PlanValue(),
    FiveTypes(),
    SurerPlan(),
    BuyerLabels(),
    Overestimate(),
    SlowStart(),
    BigFormats(),
    OwnRhythm(),
    RichDistricts(),
)
