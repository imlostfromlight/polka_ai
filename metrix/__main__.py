"""Commands: submit (default), compare, hypotheses, report."""

import argparse
import sys
from pathlib import Path

import pandas as pd

from metrix.categories import category_guide
from metrix.config import DATA, OUT, REPORT
from metrix.data import DataError, Dataset, load_dataset
from metrix.hypotheses.base import Finding, Hypothesis, Lab
from metrix.hypotheses.registry import HYPOTHESES
from metrix.methods.registry import METHODS
from metrix.metrics import error_ratio, wape, within_30
from metrix.pipeline import solve
from metrix.plan import supervisor_summary
from metrix.submission import SubmissionError, write_submission


def compare_methods(lab: Lab) -> pd.DataFrame:
    rows = [
        {
            "метод": m.name,
            "что делает": m.about,
            "ошибка без поправки": round(error_ratio(lab.raw(m.name), lab.facts), 3),
            "ошибка с поправкой": round(error_ratio(lab.honest(m.name), lab.facts), 3),
            "WAPE": round(wape(lab.honest(m.name), lab.facts), 3),
            "в пределах 30%": round(within_30(lab.honest(m.name), lab.facts), 3),
        }
        for m in METHODS
    ]
    return pd.DataFrame(rows).sort_values("ошибка с поправкой", ascending=False)


def describe(hypothesis: Hypothesis, finding: Finding) -> str:
    table = "" if finding.table.empty else f"\n\n```\n{finding.table.to_string(index=False)}\n```"
    return f"## {hypothesis.claim}\n\n`{hypothesis.key}` **{finding.verdict.value}**: {finding.evidence}.{table}\n"


def submit(dataset: Dataset, args: argparse.Namespace) -> None:
    write_submission(solve(dataset), args.out)
    print(f"Готово, файлы в {args.out}")


def compare(dataset: Dataset, args: argparse.Namespace) -> None:
    print(compare_methods(Lab.open(dataset)).to_string(index=False))


def check_hypotheses(dataset: Dataset, args: argparse.Namespace) -> None:
    known = {h.key: h for h in HYPOTHESES}
    unknown = set(args.keys) - set(known)
    if unknown:
        raise DataError(f"Нет гипотезы {', '.join(sorted(unknown))}. Есть: {', '.join(known)}.")
    lab = Lab.open(dataset)
    for key in args.keys or known:
        print(describe(known[key], known[key].check(lab)))


def report(dataset: Dataset, args: argparse.Namespace) -> None:
    lab = Lab.open(dataset)
    solution = lab.solution
    args.out.mkdir(parents=True, exist_ok=True)
    compare_methods(lab).to_csv(args.out / "methods.csv", index=False)
    supervisor_summary(solution.plan, dataset.reps).to_csv(args.out / "supervisors.csv", index=False)
    category_guide(solution.categories, solution.forecast, lab.history).to_csv(
        args.out / "category_guide.csv", index=False
    )
    text = "\n".join(describe(h, h.check(lab)) for h in HYPOTHESES)
    (args.out / "hypotheses.md").write_text(f"# Гипотезы\n\n{text}", encoding="utf-8")
    print(f"Готово, отчёт в {args.out}")


def _arguments(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m metrix", description=__doc__)
    commands = parser.add_subparsers(required=True)
    for name, run, out in (
        ("submit", submit, OUT),
        ("compare", compare, None),
        ("hypotheses", check_hypotheses, None),
        ("report", report, REPORT),
    ):
        command = commands.add_parser(name)
        command.set_defaults(run=run)
        command.add_argument("--data", type=Path, default=DATA, help="папка с файлами кейса")
        if out:
            command.add_argument("--out", type=Path, default=out, help="куда записать результат")
        if name == "hypotheses":
            command.add_argument("keys", nargs="*", help="ключи гипотез, по умолчанию все")
    return parser.parse_args(argv if argv and not argv[0].startswith("--") else ["submit", *argv])


def main(argv: list[str] | None = None) -> int:
    args = _arguments(sys.argv[1:] if argv is None else argv)
    try:
        args.run(load_dataset(args.data), args)
    except (DataError, SubmissionError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
