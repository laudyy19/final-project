import joblib
import pandas as pd

from src.modeling.train import NUMERIC, time_split
from src.utils import read_json


def test_time_split_has_no_overlap():
    df = pd.DataFrame({"purchase_ts": pd.date_range("2017-01-01", periods=100, freq="D"), "x": range(100)})
    tr, te, cutoff = time_split(df)
    assert tr["purchase_ts"].max() < te["purchase_ts"].min()
    assert len(tr) + len(te) == 100 and cutoff is not None


def test_leakage_features_excluded():
    assert "delivery_days" not in NUMERIC


def test_training_artifacts_created(built_paths):
    metrics = read_json(built_paths.reports / "model_metrics.json")
    assert metrics["best_model"] in metrics["models"]
    assert metrics["models"][metrics["best_model"]]["roc_auc"] is not None
    bundle = joblib.load(built_paths.models / "model.joblib")
    assert "pipeline" in bundle
    assert (built_paths.reports / "pipeline_run_summary.md").exists()
    assert list(built_paths.figures.glob("*.png"))
