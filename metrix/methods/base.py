"""The contract every forecasting method follows."""

from typing import Protocol

from metrix.forecast import Forecast
from metrix.history import History


class Method(Protocol):
    name: str
    about: str

    def forecast(self, history: History) -> Forecast: ...
