from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.tree import DecisionTreeClassifier

from app.ai.enums import TowerAction
from app.ai.features import FEATURE_NAMES

_LABEL_TO_INT = {TowerAction.ON: 0, TowerAction.SLEEP: 1, TowerAction.OFF: 2}
_INT_TO_LABEL = {v: k for k, v in _LABEL_TO_INT.items()}


class SklearnTowerController:
    """Thin, consistent wrapper around a scikit-learn classifier, so
    DecisionTreeClassifier and RandomForestClassifier can be trained,
    evaluated, and persisted through one shared interface — and so any
    other scikit-learn-compatible estimator can be dropped in later without
    touching calling code.
    """

    def __init__(self, name: str, estimator: Any):
        self.name = name
        self.estimator = estimator

    def fit(self, X: np.ndarray, y: list[TowerAction]) -> None:
        y_int = np.array([_LABEL_TO_INT[label] for label in y])
        self.estimator.fit(X, y_int)

    def predict(self, X: np.ndarray) -> list[TowerAction]:
        y_int = self.estimator.predict(X)
        return [_INT_TO_LABEL[int(i)] for i in y_int]

    @property
    def feature_importances(self) -> dict[str, float]:
        importances = getattr(self.estimator, "feature_importances_", None)
        if importances is None:
            return {}
        return dict(zip(FEATURE_NAMES, (round(float(v), 4) for v in importances)))

    def save(self, path: str | Path) -> None:
        joblib.dump(self.estimator, path)

    @classmethod
    def load(cls, name: str, path: str | Path) -> "SklearnTowerController":
        return cls(name, joblib.load(path))


def build_decision_tree(random_state: int = 42) -> SklearnTowerController:
    """max_depth=6 and min_samples_leaf=20 deliberately cap how finely the
    tree can carve up the training data. An unconstrained tree can reach
    ~100% *training* accuracy by memorising individual noisy labels
    (including the label noise injected by data_generator.py), which then
    generalises poorly to the test set. Capping depth/leaf size forces the
    tree to keep only splits supported by enough examples to represent real
    signal rather than one-off noise.
    """
    return SklearnTowerController(
        "Decision Tree",
        DecisionTreeClassifier(max_depth=6, min_samples_leaf=20, random_state=random_state),
    )


def build_random_forest(random_state: int = 42) -> SklearnTowerController:
    """200 trees, each trained on a bootstrap resample of the training data
    considering a random subset of features at every split (scikit-learn's
    default), combined by majority vote.

    Averaging over many de-correlated trees cancels out each individual
    tree's tendency to overfit noise — which is why the forest's individual
    trees can be allowed to grow deeper (max_depth=8) than the standalone
    Decision Tree while still generalising at least as well: the classic
    bias-variance argument for ensembling (Breiman, L., 2001, "Random
    Forests", Machine Learning 45(1)).
    """
    return SklearnTowerController(
        "Random Forest",
        RandomForestClassifier(
            n_estimators=200,
            max_depth=8,
            min_samples_leaf=10,
            random_state=random_state,
            n_jobs=-1,
        ),
    )
