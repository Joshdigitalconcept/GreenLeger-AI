"""Model evaluation utilities."""

import math

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)


def evaluate_binary_model(model, features, target, sample_weight=None) -> dict:
    """Calculate binary metrics, with survey-weighted metrics when supplied."""
    predictions = model.predict(features)
    probability = None
    if hasattr(model, "predict_proba"):
        probability = _positive_class_probability(model, features)

    result = {
        "accuracy": float(accuracy_score(target, predictions)),
        "precision": float(precision_score(target, predictions, zero_division=0)),
        "recall": float(recall_score(target, predictions, zero_division=0)),
        "f1": float(f1_score(target, predictions, zero_division=0)),
        "confusion_matrix": confusion_matrix(target, predictions).tolist(),
    }
    if probability is not None and len(set(target)) == 2:
        result["roc_auc"] = float(roc_auc_score(target, probability))
    if sample_weight is not None:
        result["survey_weighted"] = {
            "accuracy": float(accuracy_score(target, predictions, sample_weight=sample_weight)),
            "precision": float(
                precision_score(target, predictions, sample_weight=sample_weight, zero_division=0)
            ),
            "recall": float(
                recall_score(target, predictions, sample_weight=sample_weight, zero_division=0)
            ),
            "f1": float(
                f1_score(target, predictions, sample_weight=sample_weight, zero_division=0)
            ),
            "confusion_matrix": confusion_matrix(
                target, predictions, sample_weight=sample_weight
            ).tolist(),
        }
        if probability is not None and len(set(target)) == 2:
            result["survey_weighted"]["roc_auc"] = float(
                roc_auc_score(target, probability, sample_weight=sample_weight)
            )
    return result


def evaluate_subgroups(
    model,
    features,
    target,
    sample_weight,
    group_columns: list[str],
    minimum_group_rows: int = 100,
    decision_threshold: float = 0.5,
) -> dict:
    """Report weighted access and error rates for sufficiently sized test subgroups."""
    if minimum_group_rows < 1:
        raise ValueError("minimum_group_rows must be at least one")
    if not 0 <= decision_threshold <= 1:
        raise ValueError("decision_threshold must be between zero and one")
    missing_columns = set(group_columns).difference(features.columns)
    if missing_columns:
        raise ValueError(f"Unknown subgroup columns: {sorted(missing_columns)}")

    labels = pd.Series(target).reset_index(drop=True).astype(int)
    groups = features[group_columns].reset_index(drop=True)
    if not hasattr(model, "predict_proba"):
        raise ValueError("Subgroup evaluation requires a model with predict_proba")
    probabilities = _positive_class_probability(model, features)
    predictions = (probabilities >= decision_threshold).astype(int)
    weights = (
        np.ones(len(labels), dtype=float)
        if sample_weight is None
        else np.asarray(sample_weight, dtype=float)
    )
    if len(predictions) != len(labels) or len(weights) != len(labels):
        raise ValueError("Features, target, and sample weights must have equal lengths")
    if not np.isfinite(weights).all() or (weights < 0).any():
        raise ValueError("Sample weights must be finite and non-negative")

    report = {}
    for column in group_columns:
        group_report = []
        excluded_small_groups = 0
        values = groups[column].astype("string").fillna("Missing")
        for value in sorted(values.unique().tolist()):
            mask = values.eq(value).to_numpy()
            count = int(mask.sum())
            if count < minimum_group_rows:
                excluded_small_groups += 1
                continue
            actual = labels.to_numpy()[mask]
            predicted = predictions[mask]
            group_weights = weights[mask]
            positive = actual == 1
            negative = actual == 0
            predicted_positive = predicted == 1
            predicted_negative = predicted == 0
            positive_weight = float(group_weights[positive].sum())
            negative_weight = float(group_weights[negative].sum())
            total_weight = float(group_weights.sum())
            true_positive = positive & predicted_positive
            false_negative = positive & predicted_negative
            false_positive = negative & predicted_positive
            true_negative = negative & predicted_negative

            def weighted_rate(numerator_mask, denominator):
                if denominator <= 0:
                    return None
                return float(group_weights[numerator_mask].sum() / denominator)

            def wilson_interval(successes, trials):
                if trials == 0:
                    return None
                z = 1.959963984540054
                proportion = successes / trials
                denominator = 1 + z**2 / trials
                center = (proportion + z**2 / (2 * trials)) / denominator
                margin = (
                    z
                    * math.sqrt(
                        proportion * (1 - proportion) / trials
                        + z**2 / (4 * trials**2)
                    )
                    / denominator
                )
                return [max(0.0, center - margin), min(1.0, center + margin)]

            group_report.append({
                "group": value,
                "rows": count,
                "positive_rows": int(positive.sum()),
                "negative_rows": int(negative.sum()),
                "survey_weight_sum": total_weight,
                "positive_survey_weight_sum": positive_weight,
                "negative_survey_weight_sum": negative_weight,
                "observed_access_rate": weighted_rate(positive, total_weight),
                "predicted_access_rate": weighted_rate(predicted_positive, total_weight),
                "true_positive_count": int(true_positive.sum()),
                "false_negative_count": int(false_negative.sum()),
                "false_positive_count": int(false_positive.sum()),
                "true_negative_count": int(true_negative.sum()),
                "true_positive_weight": float(group_weights[true_positive].sum()),
                "false_negative_weight": float(group_weights[false_negative].sum()),
                "false_positive_weight": float(group_weights[false_positive].sum()),
                "true_negative_weight": float(group_weights[true_negative].sum()),
                "true_positive_rate": weighted_rate(true_positive, positive_weight),
                "false_positive_rate": weighted_rate(false_positive, negative_weight),
                "false_negative_rate": weighted_rate(false_negative, positive_weight),
                "false_positive_rate_unweighted": (
                    float(false_positive.sum() / negative.sum())
                    if negative.any()
                    else None
                ),
                "false_positive_rate_unweighted_wilson_95": wilson_interval(
                    int(false_positive.sum()),
                    int(negative.sum()),
                ),
            })
        report[column] = {
            "minimum_group_rows": minimum_group_rows,
            "excluded_small_group_count": excluded_small_groups,
            "decision_threshold": decision_threshold,
            "groups": group_report,
        }
    return report


def _positive_class_probability(model, features) -> np.ndarray:
    classes = list(model.classes_)
    if 1 not in classes:
        raise ValueError("Model must expose positive target class 1")
    return np.asarray(model.predict_proba(features))[:, classes.index(1)]


def evaluate_calibration(model, features, target, sample_weight, bins: int = 10) -> dict:
    """Summarize weighted probability calibration using fixed-width bins."""
    if bins < 1:
        raise ValueError("bins must be at least one")
    labels = np.asarray(target, dtype=int)
    weights = np.asarray(sample_weight, dtype=float)
    probabilities = _positive_class_probability(model, features)
    if len(labels) != len(probabilities) or len(weights) != len(labels):
        raise ValueError("Features, target, and sample weights must have equal lengths")
    if not np.isfinite(weights).all() or (weights < 0).any():
        raise ValueError("Sample weights must be finite and non-negative")
    if not np.isfinite(probabilities).all() or ((probabilities < 0) | (probabilities > 1)).any():
        raise ValueError("Predicted probabilities must be finite and between zero and one")

    total_weight = float(weights.sum())
    if total_weight <= 0:
        raise ValueError("Sample weights must sum to a positive value")
    brier_score = float(np.average((probabilities - labels) ** 2, weights=weights))
    bin_indices = np.minimum((probabilities * bins).astype(int), bins - 1)
    calibration_bins = []
    weighted_calibration_error = 0.0
    for bin_index in range(bins):
        mask = bin_indices == bin_index
        bin_weight = float(weights[mask].sum())
        if not mask.any() or bin_weight <= 0:
            continue
        mean_predicted = float(np.average(probabilities[mask], weights=weights[mask]))
        observed_rate = float(np.average(labels[mask], weights=weights[mask]))
        weighted_calibration_error += (
            bin_weight / total_weight * abs(mean_predicted - observed_rate)
        )
        calibration_bins.append({
            "lower_bound": bin_index / bins,
            "upper_bound": (bin_index + 1) / bins,
            "rows": int(mask.sum()),
            "survey_weight_sum": bin_weight,
            "mean_predicted_probability": mean_predicted,
            "observed_access_rate": observed_rate,
        })
    return {
        "survey_weighted_brier_score": brier_score,
        "survey_weighted_expected_calibration_error": float(weighted_calibration_error),
        "binning": f"{bins} equal-width probability bins",
        "bins": calibration_bins,
        "limitation": (
            "Descriptive calibration summary on the evaluation sample; survey-design "
            "variance and confidence intervals are not estimated."
        ),
    }


def evaluate_threshold_sensitivity(
    model,
    features,
    target,
    sample_weight,
    group_column: str,
    thresholds: list[float],
) -> dict:
    """Compare weighted classification rates across thresholds, overall and by group."""
    if group_column not in features:
        raise ValueError(f"Unknown subgroup column: {group_column}")
    if any(not 0 <= threshold <= 1 for threshold in thresholds):
        raise ValueError("Thresholds must be between zero and one")
    labels = np.asarray(target, dtype=int)
    weights = np.asarray(sample_weight, dtype=float)
    probabilities = _positive_class_probability(model, features)
    groups = features[group_column].astype("string").fillna("Missing").to_numpy()
    if len(labels) != len(probabilities) or len(weights) != len(labels):
        raise ValueError("Features, target, and sample weights must have equal lengths")
    if not np.isfinite(weights).all() or (weights < 0).any():
        raise ValueError("Sample weights must be finite and non-negative")

    results = []
    for threshold in thresholds:
        predictions = probabilities >= threshold
        positive = labels == 1
        negative = labels == 0

        def weighted_rate(numerator, denominator):
            denominator_weight = float(weights[denominator].sum())
            if denominator_weight <= 0:
                return None
            return float(weights[numerator].sum() / denominator_weight)

        overall = {
            "true_positive_rate": weighted_rate(positive & predictions, positive),
            "false_positive_rate": weighted_rate(negative & predictions, negative),
        }
        by_group = []
        for value in sorted(pd.unique(groups).tolist()):
            mask = groups == value
            group_positive = mask & positive
            group_negative = mask & negative
            group_predictions = mask & predictions
            by_group.append({
                "group": value,
                "rows": int(mask.sum()),
                "false_positive_count": int((group_negative & group_predictions).sum()),
                "false_negative_count": int((group_positive & ~predictions).sum()),
                "true_positive_rate": weighted_rate(
                    group_positive & predictions,
                    group_positive,
                ),
                "false_positive_rate": weighted_rate(
                    group_negative & predictions,
                    group_negative,
                ),
            })
        results.append({
            "threshold": float(threshold),
            "overall_survey_weighted": overall,
            "by_group": by_group,
        })
    return {
        "group_feature": group_column,
        "survey_weighted_rates": True,
        "thresholds": results,
        "limitation": (
            "Threshold comparisons do not resolve underlying data or subgroup disparities "
            "and are not threshold-selection recommendations."
        ),
    }
