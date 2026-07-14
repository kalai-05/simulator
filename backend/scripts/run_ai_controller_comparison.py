"""Trains and compares Rule-Based, Decision Tree, and Random Forest tower
controllers on a synthetic dataset, prints an accuracy/precision/recall/F1
comparison table plus confusion matrices and feature importances, and
persists the trained models + a JSON report.

Usage (from backend/, inside a venv with scikit-learn installed):

    python3 scripts/run_ai_controller_comparison.py
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ai import ComparisonResult, run_comparison  # noqa: E402


def print_table(result: ComparisonResult) -> None:
    header = f"{'Model':<15} {'Accuracy':>10} {'Precision':>10} {'Recall':>10} {'F1':>10}"
    print(header)
    print("-" * len(header))
    for m in result.metrics:
        print(
            f"{m.model_name:<15} {m.accuracy:>10.2%} {m.precision_macro:>10.2%} "
            f"{m.recall_macro:>10.2%} {m.f1_macro:>10.2%}"
        )


def print_confusion_matrices(result: ComparisonResult) -> None:
    for m in result.metrics:
        print(f"\nConfusion matrix -- {m.model_name} (rows=true, cols=pred, order={m.labels_order})")
        header = " " * 8 + " ".join(f"{label:>8}" for label in m.labels_order)
        print(header)
        for true_label, row in zip(m.labels_order, m.confusion_matrix):
            print(f"{true_label:>8} " + " ".join(f"{v:>8d}" for v in row))


def print_feature_importances(result: ComparisonResult) -> None:
    for name, importances in result.feature_importances.items():
        print(f"\nFeature importances -- {name}")
        for feature, value in sorted(importances.items(), key=lambda kv: -kv[1]):
            bar = "#" * int(value * 40)
            print(f"  {feature:<18} {value:.4f} {bar}")


if __name__ == "__main__":
    result = run_comparison()

    print(
        f"Dataset: {result.dataset_size} samples "
        f"({result.train_size} train / {result.test_size} test)"
    )
    print(f"Class distribution: {result.class_distribution}\n")

    print_table(result)
    print_confusion_matrices(result)
    print_feature_importances(result)

    output_dir = Path("ai_artifacts")
    output_dir.mkdir(exist_ok=True)
    for name, model in result.trained_models.items():
        filename = name.lower().replace(" ", "_") + ".joblib"
        model.save(output_dir / filename)
        print(f"\nSaved {name} -> {output_dir / filename}")

    report = {
        "dataset_size": result.dataset_size,
        "train_size": result.train_size,
        "test_size": result.test_size,
        "class_distribution": result.class_distribution,
        "metrics": [asdict(m) for m in result.metrics],
        "feature_importances": result.feature_importances,
    }
    with open(output_dir / "comparison_report.json", "w") as f:
        json.dump(report, f, indent=2)
    print(f"\nFull report -> {output_dir / 'comparison_report.json'}")
