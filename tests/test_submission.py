import pandas as pd
import pytest

from metrix.__main__ import main
from metrix.submission import SubmissionError, check_submission

FILES = ["categories.csv", "forecast.csv", "plan.csv", "method.md"]


@pytest.fixture(scope="module")
def submission(data_folder, tmp_path_factory):
    out = tmp_path_factory.mktemp("submission")
    assert main(["submit", "--data", str(data_folder), "--out", str(out)]) == 0
    return out


def test_should_write_the_four_files(submission):
    assert all((submission / name).stat().st_size > 0 for name in FILES)


def test_should_answer_every_question_in_order(submission, dataset):
    forecast = pd.read_csv(submission / "forecast.csv")
    assert list(forecast.columns) == ["outlet_id", "sku_id", "units_per_month"]
    pd.testing.assert_frame_equal(forecast[["outlet_id", "sku_id"]], dataset.questions)


def test_should_give_the_same_answer_twice(submission, data_folder, tmp_path):
    main(["submit", "--data", str(data_folder), "--out", str(tmp_path)])
    for name in FILES:
        assert (tmp_path / name).read_bytes() == (submission / name).read_bytes()


def test_should_fail_clearly_without_data(tmp_path, capsys):
    assert main(["submit", "--data", str(tmp_path / "nothing"), "--out", str(tmp_path)]) == 1
    assert "outlets.csv" in capsys.readouterr().err


def refused_with(solution, dataset, new_row):
    """The message for a plan that has this single new placement."""
    others = solution.plan[solution.plan["action"] != "new"]
    same = (others["outlet_id"] == new_row["outlet_id"]) & (others["sku_id"] == new_row["sku_id"])
    plan = pd.concat([others[~same], pd.DataFrame([{**new_row, "action": "new"}])])
    with pytest.raises(SubmissionError) as error:
        check_submission(solution.categories, solution.forecast_table, plan, dataset)
    return str(error.value)


def test_should_refuse_a_new_placement_of_a_product_shipped_before(solution, dataset):
    shipped = solution.plan[solution.plan["action"] == "current"].iloc[0]
    assert "уже отгружали" in refused_with(solution, dataset, shipped)


def test_should_refuse_a_new_placement_with_a_published_answer(solution, dataset):
    answer = dataset.answers.iloc[0]
    owner = dataset.outlets.set_index("outlet_id")["rep_id"][answer["outlet_id"]]
    row = {**solution.plan.iloc[0], "rep_id": owner, "outlet_id": answer["outlet_id"], "sku_id": answer["sku_id"]}
    assert "val_pairs" in refused_with(solution, dataset, row)


def test_should_accept_a_plan_without_new_placements(solution, dataset):
    plan = solution.plan[solution.plan["action"] != "new"]
    check_submission(solution.categories, solution.forecast_table, plan, dataset)


def test_should_refuse_an_unknown_action(solution, dataset):
    broken = solution.plan.assign(action=solution.plan["action"].replace("current", "maybe"))
    with pytest.raises(SubmissionError, match="maybe"):
        check_submission(solution.categories, solution.forecast_table, broken, dataset)


def test_should_refuse_too_many_new_placements(solution, dataset):
    extra = solution.plan[solution.plan["action"] == "new"].iloc[[0] * 16]
    broken = pd.concat([solution.plan, extra])
    with pytest.raises(SubmissionError, match="15"):
        check_submission(solution.categories, solution.forecast_table, broken, dataset)
