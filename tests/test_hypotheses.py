import re
from dataclasses import replace

import pandas as pd
import pytest

from metrix.__main__ import main
from metrix.config import ROOT
from metrix.hypotheses.base import Lab, Verdict
from metrix.hypotheses.better_method import BetterMethod
from metrix.hypotheses.formats import small_shop_failures
from metrix.hypotheses.registry import HYPOTHESES
from metrix.hypotheses.rich_districts import district_strength
from metrix.metrics import error_ratio

TEAM_KEYS = {
    "five_types",
    "surer_plan",
    "buyer_labels",
    "overestimate",
    "slow_start",
    "big_formats",
    "own_rhythm",
    "cannibalisation",
    "rich_districts",
}


@pytest.fixture(scope="module")
def lab(dataset):
    return Lab.open(dataset)


@pytest.mark.parametrize("hypothesis", HYPOTHESES, ids=lambda h: h.key)
def test_should_end_with_a_verdict_and_numbers(hypothesis, lab):
    finding = hypothesis.check(lab)
    assert isinstance(finding.verdict, Verdict)
    assert any(char.isdigit() for char in finding.evidence)


def test_should_compare_methods_as_they_are_when_asked(lab):
    plain = BetterMethod("k", "c", "type", "starter", without_correction=("type", "starter")).check(lab)
    starter = error_ratio(lab.raw("starter"), lab.facts)
    assert f"{starter:.2f} у starter" in plain.evidence


def test_should_document_every_hypothesis_of_the_team():
    page = (ROOT / "HYPOTHESES.md").read_text(encoding="utf-8")
    mentioned = set(re.findall(r"`([a-z_]+)`", page))
    known = {h.key for h in HYPOTHESES}
    assert known >= TEAM_KEYS
    assert TEAM_KEYS <= mentioned <= known


def test_should_not_praise_hits_when_only_the_shop_format_matters():
    placed = pd.DataFrame(
        {
            "type": ["киоск"] * 4 + ["супермаркет"] * 4,
            "hit": [True, True, False, False] * 2,
            "failed": [True, False, True, False] + [False] * 4,
        }
    )
    hits, others = small_shop_failures(placed, placed["hit"])
    assert hits == others == 0.5


def test_should_measure_district_strength_only_before_the_judged_placements(dataset):
    early = replace(dataset, shipments=dataset.shipments[dataset.shipments["date"] < "2026-02-01"])
    pd.testing.assert_series_equal(district_strength(dataset, ("S24", "S19")), district_strength(early, ("S24", "S19")))


def test_should_give_hypotheses_unique_keys():
    assert len({h.key for h in HYPOTHESES}) == len(HYPOTHESES)


def test_should_run_one_hypothesis_by_key(data_folder, capsys):
    key = HYPOTHESES[0].key
    assert main(["hypotheses", key, "--data", str(data_folder)]) == 0
    assert key in capsys.readouterr().out


def test_should_list_known_keys_for_an_unknown_one(data_folder, capsys):
    assert main(["hypotheses", "nonsense", "--data", str(data_folder)]) == 1
    assert HYPOTHESES[0].key in capsys.readouterr().err


def test_should_compare_every_method(data_folder, capsys):
    assert main(["compare", "--data", str(data_folder)]) == 0
    assert "votes" in capsys.readouterr().out
