import numpy as np
import pandas as pd
import pytest

from src.use_cases.automl_facade import SCORING, AutoMLFacade


def _data(n=400, seed=0):
    rng = np.random.default_rng(seed)
    x1 = rng.normal(size=n)
    x2 = rng.integers(0, 24, size=n)
    x3 = rng.integers(0, 2, size=n)
    logit = 1.5 * x1 - 0.8 * x3
    y = (rng.random(n) < 1 / (1 + np.exp(-logit))).astype(int)
    return pd.DataFrame(
        {
            "content_length": x1,
            "hour_of_day": x2,
            "has_bank_reply": x3,
            "is_churn_risk": y,
        }
    )


def test_automl_facade_initialization():
    facade = AutoMLFacade(experiment_name="test_experiment")
    assert facade.experiment_name == "test_experiment"
    assert facade.logger is not None


def test_automl_facade_error_handling():
    facade = AutoMLFacade(log_to_mlflow=False)
    with pytest.raises(Exception):
        facade.train_and_compare_baselines(data=pd.DataFrame(), target="non_existent")
    with pytest.raises(ValueError):
        one_class = _data().assign(is_churn_risk=0)
        facade.train_and_compare_baselines(data=one_class, target="is_churn_risk")


def test_compare_models_returns_fitted_best_and_pycaret_columns():
    facade = AutoMLFacade(folds=3, log_to_mlflow=False)
    model, metrics = facade.train_and_compare_baselines(_data(), target="is_churn_risk")
    assert list(metrics.columns) == ["Model", *SCORING, "TT (Sec)"]
    assert len(metrics) == 10
    assert metrics["AUC"].is_monotonic_decreasing
    assert metrics["AUC"].iloc[0] > 0.7  # the signal in x1 is learnable
    proba = model.predict_proba(_data(5, seed=1).drop(columns="is_churn_risk"))
    assert proba.shape == (5, 2)
    assert facade.holdout["model"] == metrics.loc[0, "Model"]
    assert 0 <= facade.holdout["AUC"] <= 1


def test_results_are_reproducible():
    a = AutoMLFacade(folds=3, log_to_mlflow=False).train_and_compare_baselines(
        _data(), "is_churn_risk"
    )[1]
    b = AutoMLFacade(folds=3, log_to_mlflow=False).train_and_compare_baselines(
        _data(), "is_churn_risk"
    )[1]
    cols = list(SCORING)
    pd.testing.assert_frame_equal(a[["Model", *cols]], b[["Model", *cols]])


def test_mlflow_logging(tmp_path, monkeypatch):
    mlflow = pytest.importorskip("mlflow")
    mlflow.set_tracking_uri(f"sqlite:///{tmp_path / 'mlflow.db'}")
    monkeypatch.chdir(tmp_path)
    try:
        facade = AutoMLFacade(experiment_name="test_automl", folds=3)
        facade.train_and_compare_baselines(_data(), target="is_churn_risk")
        runs = mlflow.search_runs(experiment_names=["test_automl"])
        assert len(runs) == 10
        best = runs[runs["tags.best_model"] == "true"]
        assert len(best) == 1 and "metrics.holdout_AUC" in runs.columns
    finally:
        mlflow.set_tracking_uri(None)


def test_default_tracking_uses_sqlite_not_file_store(tmp_path, monkeypatch):
    mlflow = pytest.importorskip("mlflow")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("MLFLOW_TRACKING_URI", raising=False)
    mlflow.set_tracking_uri(None)
    try:
        AutoMLFacade(
            experiment_name="default_store", folds=3
        ).train_and_compare_baselines(_data(), target="is_churn_risk")
        assert mlflow.get_tracking_uri().startswith("sqlite:")
        assert (tmp_path / "mlflow.db").exists()
    finally:
        mlflow.set_tracking_uri(None)
