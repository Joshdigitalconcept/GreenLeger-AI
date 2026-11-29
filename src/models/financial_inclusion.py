"""Survey-weighted, country-held-out Findex model development."""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier

from src.features.feature_engineering import build_preprocessor
from src.models.evaluation import (
    evaluate_binary_model,
    evaluate_calibration,
    evaluate_subgroups,
    evaluate_threshold_sensitivity,
)


TARGET = "account_fin"
WEIGHT = "wgt"
GROUP = "economycode"
NUMERIC_FEATURES = ["age"]
CATEGORICAL_FEATURES = [
    "female",
    "educ",
    "inc_q",
    "emp_in",
    "urbanicity",
    "regionwb",
]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def _candidate_models() -> dict:
    return {
        "logistic_regression": LogisticRegression(
            max_iter=2000,
            random_state=42,
        ),
        "decision_tree": DecisionTreeClassifier(
            max_depth=8,
            min_samples_leaf=50,
            random_state=42,
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=100,
            max_depth=14,
            min_samples_leaf=30,
            n_jobs=-1,
            random_state=42,
        ),
    }


def _build_pipeline(estimator) -> Pipeline:
    preprocessor = build_preprocessor(NUMERIC_FEATURES, CATEGORICAL_FEATURES)
    return Pipeline([
        ("preprocessor", preprocessor),
        ("model", estimator),
    ])


def _fit(model: Pipeline, features: pd.DataFrame, target: pd.Series, weights: pd.Series) -> None:
    model.fit(features, target, model__sample_weight=weights.to_numpy())


def _jsonable_metrics(model: Pipeline, features, target, weights) -> dict:
    if target.nunique() != 2:
        raise ValueError("Evaluation split must contain both target classes")
    return evaluate_binary_model(model, features, target, sample_weight=weights)


def _permutation_importance(
    model: Pipeline,
    features: pd.DataFrame,
    target: pd.Series,
    weights: pd.Series,
    repeats: int = 3,
) -> list[dict]:
    from sklearn.metrics import roc_auc_score

    baseline = roc_auc_score(
        target,
        model.predict_proba(features)[:, 1],
        sample_weight=weights,
    )
    rng = np.random.default_rng(42)
    results = []
    for column in FEATURES:
        drops = []
        for _ in range(repeats):
            permuted = features.copy()
            permuted[column] = rng.permutation(permuted[column].to_numpy())
            score = roc_auc_score(
                target,
                model.predict_proba(permuted)[:, 1],
                sample_weight=weights,
            )
            drops.append(float(baseline - score))
        results.append({
            "feature": column,
            "mean_roc_auc_drop": float(np.mean(drops)),
            "repeat_std": float(np.std(drops)),
        })
    return sorted(results, key=lambda item: item["mean_roc_auc_drop"], reverse=True)


def train_findex_model(
    data_path: str | Path = "data/raw/findex/findex_microdata_2025_labelled_update112425.csv",
    model_path: str | Path = "models/financial_inclusion.joblib",
    report_path: str | Path = "reports/financial_inclusion_evaluation.json",
) -> dict:
    """Compare models using survey weights and held-out economies.

    Cross-validation and final evaluation operate on disjoint groups of economies.
    The outcome is a research measure of account access, not an individual credit score.
    """
    source = Path(data_path)
    if not source.is_file():
        raise FileNotFoundError(f"Findex microdata not found: {source}")

    needed = FEATURES + [TARGET, WEIGHT, GROUP]
    frame = pd.read_csv(source, usecols=needed, low_memory=False)
    if frame.empty:
        raise ValueError("Findex microdata contains no records")
    if frame[TARGET].isna().any():
        raise ValueError("Target account_fin has missing values; investigate before training")
    if not set(frame[TARGET].unique()).issubset({0, 1}):
        raise ValueError("Target account_fin must be coded as binary 0/1")
    if frame[WEIGHT].isna().any() or (frame[WEIGHT] <= 0).any():
        raise ValueError("Survey weights must be present and positive")
    if frame[GROUP].isna().any():
        raise ValueError("Economy group values are required for leakage-safe splitting")
    if frame[GROUP].nunique() < 4:
        raise ValueError("At least four economies are needed for grouped train/test and CV")

    features = frame[FEATURES].copy()
    target = frame[TARGET].astype(int)
    weights = frame[WEIGHT].astype(float)
    groups = frame[GROUP].astype(str)

    holdout_splitter = StratifiedGroupKFold(
        n_splits=4,
        shuffle=True,
        random_state=42,
    )
    train_idx, test_idx = next(holdout_splitter.split(features, target, groups))
    x_train, x_test = features.iloc[train_idx], features.iloc[test_idx]
    y_train, y_test = target.iloc[train_idx], target.iloc[test_idx]
    w_train, w_test = weights.iloc[train_idx], weights.iloc[test_idx]
    train_groups, test_groups = groups.iloc[train_idx], groups.iloc[test_idx]

    if set(train_groups).intersection(test_groups):
        raise RuntimeError("Country leakage detected between train and test splits")

    cv_splitter = StratifiedGroupKFold(
        n_splits=3,
        shuffle=True,
        random_state=43,
    )
    candidates = _candidate_models()
    cv_results = {}
    for name, estimator in candidates.items():
        folds = []
        for fold_train_idx, fold_valid_idx in cv_splitter.split(
            x_train, y_train, train_groups
        ):
            model = _build_pipeline(estimator.__class__(**estimator.get_params()))
            fold_x_train = x_train.iloc[fold_train_idx]
            fold_y_train = y_train.iloc[fold_train_idx]
            fold_w_train = w_train.iloc[fold_train_idx]
            fold_x_valid = x_train.iloc[fold_valid_idx]
            fold_y_valid = y_train.iloc[fold_valid_idx]
            fold_w_valid = w_train.iloc[fold_valid_idx]
            _fit(model, fold_x_train, fold_y_train, fold_w_train)
            metrics = _jsonable_metrics(
                model, fold_x_valid, fold_y_valid, fold_w_valid
            )
            metrics["regional_subgroups"] = evaluate_subgroups(
                model,
                fold_x_valid,
                fold_y_valid,
                fold_w_valid,
                group_columns=["regionwb"],
            )["regionwb"]
            folds.append(metrics)

        weighted_auc = [
            fold["survey_weighted"]["roc_auc"] for fold in folds
        ]
        cv_results[name] = {
            "folds": folds,
            "mean_survey_weighted_roc_auc": float(np.mean(weighted_auc)),
            "std_survey_weighted_roc_auc": float(np.std(weighted_auc)),
        }

    selected_name = max(
        cv_results,
        key=lambda name: cv_results[name]["mean_survey_weighted_roc_auc"],
    )
    selected_pipeline = _build_pipeline(candidates[selected_name])
    _fit(selected_pipeline, x_train, y_train, w_train)
    test_metrics = _jsonable_metrics(selected_pipeline, x_test, y_test, w_test)
    subgroup_metrics = evaluate_subgroups(
        selected_pipeline,
        x_test,
        y_test,
        w_test,
        group_columns=["female", "inc_q", "regionwb"],
    )
    calibration_metrics = evaluate_calibration(
        selected_pipeline,
        x_test,
        y_test,
        w_test,
    )
    threshold_metrics = evaluate_threshold_sensitivity(
        selected_pipeline,
        x_test,
        y_test,
        w_test,
        group_column="regionwb",
        thresholds=[0.25, 0.35, 0.5, 0.65, 0.75],
    )
    importances = _permutation_importance(
        selected_pipeline, x_test, y_test, w_test
    )

    final_model_path = Path(model_path)
    final_model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(selected_pipeline, final_model_path)

    report = {
        "source_file": str(source),
        "target": TARGET,
        "target_definition": (
            "Global Findex 2025 codebook account_fin indicator; "
            "2024 microdata edition"
        ),
        "target_class_interpretation": {
            "1": "Respondent reported formal financial institution account access.",
            "0": "Respondent did not report formal financial institution account access.",
            "false_positive": (
                "Model estimates account access for a respondent whose observed "
                "account_fin target is 0."
            ),
        },
        "features": FEATURES,
        "excluded_outcome_related_fields": [
            "account", "account_mob", "dig_account", "borrowed", "saved",
            "anydigpayment",
        ],
        "survey_weight": WEIGHT,
        "split_method": "StratifiedGroupKFold: one held-out economy fold",
        "training_rows": int(len(train_idx)),
        "test_rows": int(len(test_idx)),
        "training_economies": sorted(train_groups.unique().tolist()),
        "test_economies": sorted(test_groups.unique().tolist()),
        "cross_validation": cv_results,
        "selected_model": selected_name,
        "selection_metric": "mean survey-weighted ROC-AUC across grouped CV folds",
        "test_metrics": test_metrics,
        "subgroup_metrics": {
            "evaluation_split": "held-out economies only",
            "survey_weighted": True,
            "decision_threshold": 0.5,
            "confidence_interval_method": (
                "Unweighted Wilson 95% intervals are reported alongside weighted point "
                "estimates; they do not account for complex survey design."
            ),
            "regional_cross_validation": (
                "Region-specific weighted error rates are included for each of the "
                "selected model's three economy-grouped validation folds."
            ),
            "interpretation": (
                "Descriptive subgroup comparisons on held-out survey respondents; "
                "not a fairness certification or causal analysis."
            ),
            "by_feature": subgroup_metrics,
        },
        "calibration": calibration_metrics,
        "threshold_sensitivity": threshold_metrics,
        "permutation_importance": importances,
        "model_file": str(final_model_path),
        "limitations": [
            "Associations are not causal effects.",
            "This is an individual survey outcome model, not a credit or loan decision.",
            "Performance is evaluated on economies not seen during model fitting.",
            "Survey weights are applied, but full design-based variance estimation is not implemented.",
            "2024 outcome definitions should not be assumed identical across historical waves.",
            "Subgroup metrics are descriptive and do not establish fairness or absence of bias.",
            "Large regional error-rate differences in subgroup evaluation require investigation; do not use individual estimates to approve or deny services.",
            "Model probabilities are not calibrated for decisions and should not be interpreted as credit-risk probabilities.",
        ],
    }
    final_report_path = Path(report_path)
    final_report_path.parent.mkdir(parents=True, exist_ok=True)
    final_report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
