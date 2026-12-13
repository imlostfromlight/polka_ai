"""Check that a fresh run gives the same answer as the one we submitted (results/)."""

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
FILES = ("categories.csv", "forecast.csv", "plan.csv")


def main() -> int:
    same = True
    for name in FILES:
        new, sent = ROOT / "submission" / name, ROOT / "results" / name
        ok = new.is_file() and sent.is_file() and pd.read_csv(new).equals(pd.read_csv(sent))
        same &= ok
        print(f"{name}: {'совпадает' if ok else 'НЕ совпадает'} с results/")
    print("Ответ тот же, что мы сдали." if same else "Есть расхождения, см. выше.")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
