import pytest

from metrix.data import load_dataset
from metrix.history import build_history
from metrix.pipeline import solve
from tests.world import make_world, save_world


@pytest.fixture(scope="session")
def world():
    return make_world()


@pytest.fixture(scope="session")
def data_folder(world, tmp_path_factory):
    return save_world(world, tmp_path_factory.mktemp("data"))


@pytest.fixture(scope="session")
def dataset(data_folder):
    return load_dataset(data_folder)


@pytest.fixture(scope="session")
def history(dataset):
    return build_history(dataset)


@pytest.fixture(scope="session")
def solution(dataset):
    return solve(dataset)
