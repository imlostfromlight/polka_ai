import pytest

from metrix.__main__ import main
from metrix.hypotheses.base import Lab, Verdict
from metrix.hypotheses.better_method import BetterMethod
from metrix.hypotheses.registry import HYPOTHESES
from metrix.metrics import error_ratio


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
