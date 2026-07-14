from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from sklearn.model_selection import train_test_split

from app.ai.config import ControllerConfig, DataGenerationConfig
from app.ai.data_generator import generate_dataset
from app.ai.evaluation import ModelMetrics, evaluate
from app.ai.features import to_feature_matrix
from app.ai.rule_based_controller import RuleBasedController
from app.ai.sklearn_controller import SklearnTowerController, build_decision_tree, build_random_forest


@dataclass
class ComparisonResult:
    metrics: list[ModelMetrics]
    feature_importances: dict[str, dict[str, float]]
    trained_models: dict[str, SklearnTowerController]
    dataset_size: int
    train_size: int
    test_size: int
    class_distribution: dict[str, int]


def run_comparison(
    data_config: DataGenerationConfig | None = None,
    rule_config: ControllerConfig | None = None,
) -> ComparisonResult:
    """Generates the synthetic dataset, splits it, trains the learned
    controllers, and evaluates all three (Rule-Based, Decision Tree,
    Random Forest) on the *same* held-out test set — the Rule-Based
    controller needs no fitting, but is scored on exactly the same test
    samples the learned models never saw during training, so the
    comparison is fair.
    """
    data_config = data_config or DataGenerationConfig()
    rule_config = rule_config or ControllerConfig()

    samples, labels = generate_dataset(data_config, rule_config)
    X = to_feature_matrix(samples)

    X_train, X_test, y_train, y_test, samples_train, samples_test = train_test_split(
        X,
        labels,
        samples,
        test_size=data_config.test_size,
        random_state=data_config.random_seed,
        stratify=[label.value for label in labels],
    )
    del samples_train  # only the test-set samples are needed, for the rule-based pass below

    metrics: list[ModelMetrics] = []

    rule_controller = RuleBasedController(rule_config)
    rule_preds = [
        rule_controller.decide(s.current_users, s.traffic_load_pct, s.hour_of_day, s.weather)
        for s in samples_test
    ]
    metrics.append(evaluate("Rule-Based AI", y_test, rule_preds))

    feature_importances: dict[str, dict[str, float]] = {}
    trained_models: dict[str, SklearnTowerController] = {}

    for build_fn in (build_decision_tree, build_random_forest):
        model = build_fn(random_state=data_config.random_seed)
        model.fit(X_train, y_train)
        preds = model.predict(X_test)
        metrics.append(evaluate(model.name, y_test, preds))
        feature_importances[model.name] = model.feature_importances
        trained_models[model.name] = model

    return ComparisonResult(
        metrics=metrics,
        feature_importances=feature_importances,
        trained_models=trained_models,
        dataset_size=len(samples),
        train_size=len(X_train),
        test_size=len(X_test),
        class_distribution=dict(Counter(label.value for label in labels)),
    )
