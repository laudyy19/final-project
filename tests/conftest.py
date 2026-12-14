import pytest

from src.config import Paths
from src.pipeline import run_all
from tests.fake_data import write_fake_olist


@pytest.fixture()
def fresh_paths(tmp_path) -> Paths:
    """Folder proyek kosong + data mentah tiruan (function scope)."""
    paths = Paths(tmp_path)
    write_fake_olist(paths.raw)
    return paths


@pytest.fixture(scope="session")
def built_paths(tmp_path_factory) -> Paths:
    """Pipeline lengkap (termasuk model & EDA) dijalankan sekali untuk seluruh sesi test."""
    paths = Paths(tmp_path_factory.mktemp("project"))
    write_fake_olist(paths.raw)
    run_all(paths)
    return paths
