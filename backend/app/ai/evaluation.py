from __future__ import annotations

from dataclasses import dataclass

from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support

from app.ai.enums import TowerAction

_LABELS_ORDER = [TowerAction.ON, TowerAction.SLEEP, TowerAction.OFF]


@dataclass(frozen=True)
class ModelMetrics:
    model_name: str
    accuracy: float
    precision_macro: float
    recall_macro: float
    f1_macro: float
    confusion_matrix: list[list[int]]
    labels_order: list[str]


def evaluate(model_name: str, y_true: list[TowerAction], y_pred: list[TowerAction]) -> ModelMetrics:
    """Accuracy is the headline number requested, but a 3-class problem
    with real class imbalance (OFF is rare by construction) can hide a
    model that just always predicts the majority class behind a
    deceptively high accuracy — so precision/recall/F1 are macro-averaged
    (each class weighted equally, not by its frequency) to surface that
    failure mode if present, and the full confusion matrix is kept for
    per-class inspection.
    """
    y_true_str = [label.value for label in y_true]
    y_pred_str = [label.value for label in y_pred]
    label_values = [label.value for label in _LABELS_ORDER]

    accuracy = accuracy_score(y_true_str, y_pred_str)
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true_str, y_pred_str, labels=label_values, average="macro", zero_division=0
    )
    cm = confusion_matrix(y_true_str, y_pred_str, labels=label_values)

    return ModelMetrics(
        model_name=model_name,
        accuracy=round(float(accuracy), 4),
        precision_macro=round(float(precision), 4),
        recall_macro=round(float(recall), 4),
        f1_macro=round(float(f1), 4),
        confusion_matrix=cm.tolist(),
        labels_order=label_values,
    )
