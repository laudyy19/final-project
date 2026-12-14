import duckdb
import pytest

from src.transformation import load_warehouse
from src.utils import DataQualityError
from src.validation.quality_checks import CHECKS, assert_quality


@pytest.mark.parametrize("name", list(CHECKS))
def test_each_quality_check_passes(built_paths, name):
    con = duckdb.connect(str(built_paths.db_path), read_only=True)
    try:
        assert con.execute(CHECKS[name]).fetchone()[0] == 0, name
    finally:
        con.close()


def test_assert_quality_all_green(built_paths):
    assert all(r["passed"] for r in assert_quality(built_paths))


def test_reloading_same_months_does_not_duplicate(built_paths):
    before = load_warehouse.table_counts(built_paths)
    from src.ingestion.ingest import read_manifest_months
    months = read_manifest_months(built_paths)
    assert months
    after = load_warehouse.run(months, built_paths)
    assert before == after


def test_quality_check_detects_orphan_fk(built_paths, tmp_path):
    # salin DB lalu rusak: hapus satu pelanggan yang dipakai fakta
    import shutil

    from src.config import Paths
    broken = Paths(tmp_path)
    broken.warehouse_dir.mkdir(parents=True)
    shutil.copy(built_paths.db_path, broken.db_path)
    con = duckdb.connect(str(broken.db_path))
    con.execute(
        "DELETE FROM dim_customer WHERE customer_id = (SELECT min(customer_id) FROM fact_order_items)"
    )
    con.close()
    with pytest.raises(DataQualityError, match="no_orphan_customer"):
        assert_quality(broken)
