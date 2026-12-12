"""Every setting of the solution in one place."""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT / "submission"
REPORT = ROOT / "report"

HISTORY_END = pd.Timestamp("2026-11-29")
TARGET_MONTHS = (1, 2)
PLAN_MONTHS = (12,)
DAYS_PER_MONTH = 30.4

FAILED_AFTER_DAYS = 45
DEAD_AFTER_DAYS = 56
MAX_NEW_PER_REP = 15
MAX_NEW_PER_SHOP = 3
MAX_WARNINGS_PER_REP = 15
TIERS = 5
SEED = 0
