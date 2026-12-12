"""Is one forecasting method really better than another?"""

from dataclasses import dataclass

import numpy as np

from metrix.hypotheses.base import Finding, Lab, Verdict, log_error, range_by_shops, verdict_of_gain
from metrix.metrics import error_ratio


@dataclass(frozen=True)
class BetterMethod:
    key: str
    claim: str
    challenger: str
    champion: str
    without_correction: tuple[str, ...] = ()

    def check(self, lab: Lab) -> Finding:
        new, old = self._forecast(lab, self.challenger), self._forecast(lab, self.champion)
        gain = log_error(old, lab.facts) - log_error(new, lab.facts)
        low, high = range_by_shops(gain, lab.dataset.answers["outlet_id"].to_numpy())
        verdict = verdict_of_gain(low, high)
        evidence = (
            f"ошибка {self.challenger} {error_ratio(new, lab.facts):.2f} раза против "
            f"{error_ratio(old, lab.facts):.2f} у {self.champion}; выигрыш {100 * np.expm1(gain.mean()):.1f}% "
            f"(от {100 * np.expm1(low):.1f}% до {100 * np.expm1(high):.1f}%)"
        )
        if verdict is Verdict.UNCLEAR:
            evidence += ", разница в пределах случайности"
        return Finding(verdict, evidence)

    def _forecast(self, lab: Lab, name: str) -> np.ndarray:
        return lab.raw(name) if name in self.without_correction else lab.honest(name)
