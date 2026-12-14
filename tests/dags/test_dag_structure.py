"""Uji struktur DAG lewat analisis AST (tanpa perlu Airflow terpasang) + import test bila ada Airflow."""
import ast
from pathlib import Path

import pytest

DAG_FILE = Path(__file__).resolve().parents[2] / "dags" / "data_pipeline_dag.py"
EXPECTED_TASKS = ["ingest", "validate", "transform", "load_warehouse", "data_quality_check",
                  "commit_watermark", "train_model", "analytics_report"]


def _tree():
    return ast.parse(DAG_FILE.read_text(encoding="utf-8"))


def _task_functions(tree):
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            for d in node.decorator_list:
                target = d.func if isinstance(d, ast.Call) else d
                if getattr(target, "id", None) == "task":
                    names.append(node.name)
    return names


def test_dag_file_parses_and_has_expected_tasks():
    assert _task_functions(_tree()) == EXPECTED_TASKS


def test_dag_settings_in_source():
    src = DAG_FILE.read_text(encoding="utf-8")
    for needle in ('dag_id="pipeline_olist"', "catchup=False", '"retries": 2',
                   "on_failure_callback", "on_retry_callback", 'schedule="0 7 * * *"', "Asia/Jakarta"):
        assert needle in src, needle


def test_dependencies_follow_data_flow():
    """Dependensi dibentuk lewat aliran output: tiap task dipanggil dengan output task sebelumnya."""
    src = DAG_FILE.read_text(encoding="utf-8")
    chain = ["ingest()", "validate(", "transform(", "load_warehouse(", "data_quality_check(",
             "commit_watermark(", "train_model(", "analytics_report("]
    positions = [src.rindex(c) for c in chain]
    assert positions == sorted(positions)


def test_dag_imports_with_airflow():
    pytest.importorskip("airflow")
    import importlib.util
    import sys
    sys.path.insert(0, str(DAG_FILE.parent))
    spec = importlib.util.spec_from_file_location("data_pipeline_dag", DAG_FILE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
