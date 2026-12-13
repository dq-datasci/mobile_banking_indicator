"""AutoML baseline with scikit-learn and MLflow (replaces PyCaret, see ADR in docs/ADRs).

Compares several classifiers with stratified cross-validation on a training split, reports the
same metrics PyCaret's compare_models() did, refits the best model and checks it on a holdout.
Each candidate is logged as an MLflow run (parameters, CV metrics); the best one also logs the
holdout metrics and the serialized pipeline.
"""

from __future__ import annotations

import tempfile
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.ensemble import (
    AdaBoostClassifier,
    ExtraTreesClassifier,
    GradientBoostingClassifier,
    HistGradientBoostingClassifier,
    RandomForestClassifier,
)
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    cohen_kappa_score,
    f1_score,
    make_scorer,
    matthews_corrcoef,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

from src.core.interfaces.automl_interface import IAutoML
from src.core.security.audit_logger import AuditLogger

SEED = 42
LOCAL_TRACKING_URI = "sqlite:///mlflow.db"  # ADR 019: local tracking for the MVP

# Same columns PyCaret's compare_models() produced, so reports and dashboard keep working.
SCORING = {
    "Accuracy": "accuracy",
    "AUC": "roc_auc",
    "Recall": "recall",
    "Prec.": make_scorer(precision_score, zero_division=0),
    "F1": "f1",
    "Kappa": make_scorer(cohen_kappa_score),
    "MCC": make_scorer(matthews_corrcoef),
}


def candidate_models() -> dict:
    """Classifiers with predict_proba (the dashboard simulator needs a probability)."""
    return {
        "Logistic Regression": LogisticRegression(max_iter=1000, random_state=SEED),
        "Linear Discriminant Analysis": LinearDiscriminantAnalysis(),
        "Naive Bayes": GaussianNB(),
        "K Neighbors Classifier": KNeighborsClassifier(),
        "Decision Tree Classifier": DecisionTreeClassifier(random_state=SEED),
        "Random Forest Classifier": RandomForestClassifier(
            n_estimators=200, random_state=SEED, n_jobs=-1
        ),
        "Extra Trees Classifier": ExtraTreesClassifier(
            n_estimators=200, random_state=SEED, n_jobs=-1
        ),
        "Ada Boost Classifier": AdaBoostClassifier(random_state=SEED),
        "Gradient Boosting Classifier": GradientBoostingClassifier(random_state=SEED),
        "Histogram Gradient Boosting": HistGradientBoostingClassifier(
            random_state=SEED
        ),
    }


def holdout_metrics(model, x: pd.DataFrame, y: pd.Series) -> dict:
    pred = model.predict(x)
    proba = model.predict_proba(x)[:, 1]
    return {
        "Accuracy": accuracy_score(y, pred),
        "AUC": roc_auc_score(y, proba),
        "Recall": recall_score(y, pred, zero_division=0),
        "Prec.": precision_score(y, pred, zero_division=0),
        "F1": f1_score(y, pred, zero_division=0),
        "Kappa": cohen_kappa_score(y, pred),
        "MCC": matthews_corrcoef(y, pred),
    }


def _mlflow_key(name: str) -> str:
    return name.replace(".", "").replace(" ", "_")


class AutoMLFacade(IAutoML):
    """
    Facade over scikit-learn model comparison with MLflow tracking (Facade Pattern).
    Returns the refitted best pipeline and the comparison table, sorted by `sort_by`.
    """

    def __init__(
        self,
        experiment_name: str = "churn_baseline_experiment",
        folds: int = 10,
        train_size: float = 0.7,
        sort_by: str = "AUC",
        log_to_mlflow: bool = True,
    ):
        self.experiment_name = experiment_name
        self.folds = folds
        self.train_size = train_size
        self.sort_by = sort_by
        self.log_to_mlflow = log_to_mlflow
        self.logger = AuditLogger()
        self.holdout: dict = {}

    def train_and_compare_baselines(self, data: pd.DataFrame, target: str):
        self.logger.info(
            "AutoMLFacade",
            f"Starting AutoML comparison for experiment: {self.experiment_name}",
        )
        try:
            if target not in data.columns:
                raise ValueError(f"Target column '{target}' not found")
            x = data.drop(columns=[target])
            y = data[target].astype(int)
            if x.empty or y.nunique() < 2:
                raise ValueError("Need at least one feature and two target classes")

            x_train, x_test, y_train, y_test = train_test_split(
                x, y, train_size=self.train_size, stratify=y, random_state=SEED
            )
            cv = StratifiedKFold(n_splits=self.folds, shuffle=True, random_state=SEED)
            rows, pipelines = [], {}
            for name, estimator in candidate_models().items():
                pipe = Pipeline([("scaler", StandardScaler()), ("model", estimator)])
                start = time.perf_counter()
                scores = cross_validate(
                    pipe, x_train, y_train, cv=cv, scoring=SCORING, n_jobs=1
                )
                elapsed = (time.perf_counter() - start) / self.folds
                row = {"Model": name}
                row.update(
                    {m: round(float(np.mean(scores[f"test_{m}"])), 4) for m in SCORING}
                )
                row["TT (Sec)"] = round(elapsed, 3)
                rows.append(row)
                pipelines[name] = pipe

            metrics_df = pd.DataFrame(rows).sort_values(
                self.sort_by, ascending=False, ignore_index=True
            )
            best_name = metrics_df.loc[0, "Model"]
            best_model = clone(pipelines[best_name]).fit(x_train, y_train)
            self.holdout = {
                "model": best_name,
                **{
                    k: round(float(v), 4)
                    for k, v in holdout_metrics(best_model, x_test, y_test).items()
                },
            }
            if self.log_to_mlflow:
                self._log(
                    metrics_df,
                    best_name,
                    best_model,
                    x.columns.tolist(),
                    len(x_train),
                    len(x_test),
                )

            self.logger.info(
                "AutoMLFacade",
                f"Best model: {best_name} (CV {self.sort_by} {metrics_df.loc[0, self.sort_by]}, "
                f"holdout AUC {self.holdout['AUC']})",
            )
            return best_model, metrics_df
        except Exception as e:
            self.logger.error(
                "AutoMLFacade", f"Error during AutoML execution: {str(e)}"
            )
            # Elevar excepción para que el orquestador lo maneje como INCIDENTE (Swarming)
            raise

    def _log(
        self, metrics_df, best_name, best_model, features, n_train, n_test
    ) -> None:
        import mlflow

        # MLflow 3 rejects the old ./mlruns file store by default. Without an explicit tracking URI
        # (MLFLOW_TRACKING_URI or mlflow.set_tracking_uri), log to a local SQLite database instead.
        if mlflow.get_tracking_uri().startswith("file:"):
            mlflow.set_tracking_uri(LOCAL_TRACKING_URI)
        mlflow.set_experiment(self.experiment_name)
        common = {
            "folds": self.folds,
            "train_rows": n_train,
            "test_rows": n_test,
            "features": ",".join(features),
        }
        for _, row in metrics_df.iterrows():
            with mlflow.start_run(run_name=row["Model"]):
                mlflow.log_params({**common, "model": row["Model"]})
                mlflow.log_metrics(
                    {f"cv_{_mlflow_key(k)}": float(row[k]) for k in SCORING}
                )
                if row["Model"] == best_name:
                    mlflow.set_tag("best_model", "true")
                    mlflow.log_metrics(
                        {
                            f"holdout_{_mlflow_key(k)}": float(v)
                            for k, v in self.holdout.items()
                            if k != "model"
                        }
                    )
                    with tempfile.TemporaryDirectory() as tmp:
                        path = Path(tmp) / "best_churn_model.joblib"
                        joblib.dump(best_model, path)
                        mlflow.log_artifact(str(path))
