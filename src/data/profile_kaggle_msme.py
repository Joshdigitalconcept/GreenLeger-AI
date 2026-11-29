"""Privacy-conscious aggregate profiling for the Kaggle MSME candidate."""

import json
from pathlib import Path

import pandas as pd


DEFAULT_SOURCE = Path(
    "data/raw/kaggle/entp_profile_with_schemes.csv"
)
DEFAULT_REPORT = Path("reports/kaggle_msme_aggregate_profile.json")
MIN_GROUP_SIZE = 25

TARGET_COLUMNS = [
    "is_eligible_NSFDC-MFS",
    "is_eligible_NSFDC-TL",
    "is_eligible_NSFDC-AMY",
    "is_eligible_NSFDC-UNY",
    "is_eligible_NSFDC-ELS",
    "is_eligible_MUDRA-PMMY",
    "is_eligible_PMEGP",
    "is_eligible_PMEGP-UPG",
    "is_eligible_SCLCSS",
    "is_eligible_NSSH-PF",
]

CATEGORICAL_FEATURES = [
    "Primary_Income_Source",
    "Existing_Loans_Liabilities",
    "Bank_Account_Status",
    "Savings_Habit",
    "Highest_Education_Level",
    "Vocational_Training_Completed",
    "Digital_Literacy_Level",
    "Project_Type_Category",
    "Business_Stage",
    "Business_Location_Type",
    "Market_Demand_Self_Assessment",
    "Access_to_Electricity",
    "Access_to_Clean_Water",
    "Self_Help_Group_Membership",
    "Access_to_Community_Support_Network",
    "Previous_Govt_Scheme_Beneficiary",
    "Family_Business_Background",
    "Smartphone_Ownership",
    "Internet_Access_Quality",
    "Collateral_Availability",
]

NUMERIC_FEATURES = [
    "Annual_Family_Income",
    "Existing_Loan_Amount_INR",
    "Estimated_Project_Cost",
    "Years_of_Experience",
    "Number_of_Employees_Planned",
    "Distance_to_Nearest_Bank_km",
]

ALLOWED_COLUMNS = CATEGORICAL_FEATURES + NUMERIC_FEATURES + TARGET_COLUMNS


def _target_profile(frame: pd.DataFrame, column: str) -> dict:
    target = pd.to_numeric(frame[column], errors="coerce")
    invalid = target.notna() & ~target.isin([0, 1])
    if invalid.any():
        raise ValueError(f"{column} contains values outside binary 0/1")
    valid = target.dropna()
    positives = int((valid == 1).sum())
    return {
        "valid_rows": int(len(valid)),
        "missing_rows": int(target.isna().sum()),
        "positive_rows": positives,
        "positive_rate": float(positives / len(valid)) if len(valid) else None,
    }


def _group_rates(frame: pd.DataFrame, target_column: str, feature: str) -> list[dict]:
    grouped = frame[[feature, target_column]].copy()
    grouped[target_column] = pd.to_numeric(grouped[target_column], errors="coerce")
    grouped = grouped.dropna(subset=[feature, target_column])
    results = []
    for value, group in grouped.groupby(feature, dropna=False, sort=True):
        size = len(group)
        if size < MIN_GROUP_SIZE:
            continue
        results.append({
            "group": str(value),
            "rows": int(size),
            "eligibility_flag_rate": float(group[target_column].mean()),
        })
    return results


def profile_kaggle_msme(
    source_path: str | Path = DEFAULT_SOURCE,
    report_path: str | Path = DEFAULT_REPORT,
) -> dict:
    """Create an aggregate-only report without loading direct identifiers.

    The source is not modified. No applicant-level rows are persisted or returned.
    Scheme labels are publisher-provided eligibility flags, not verified lending outcomes.
    """
    source = Path(source_path)
    if not source.is_file():
        raise FileNotFoundError(f"Kaggle MSME CSV not found: {source}")

    header = pd.read_csv(source, nrows=0).columns
    missing = sorted(set(ALLOWED_COLUMNS).difference(header))
    if missing:
        raise KeyError(f"Kaggle MSME file missing expected fields: {missing}")

    frame = pd.read_csv(source, usecols=ALLOWED_COLUMNS, low_memory=False)
    if frame.empty:
        raise ValueError("Kaggle MSME file contains no records")

    target_summary = {
        target: _target_profile(frame, target)
        for target in TARGET_COLUMNS
    }
    feature_missingness = {
        feature: int(frame[feature].isna().sum())
        for feature in CATEGORICAL_FEATURES + NUMERIC_FEATURES
    }
    numeric_summary = {}
    for feature in NUMERIC_FEATURES:
        values = pd.to_numeric(frame[feature], errors="coerce")
        observed = values.dropna()
        numeric_summary[feature] = {
            "valid_rows": int(len(observed)),
            "missing_rows": int(values.isna().sum()),
            "minimum": float(observed.min()) if len(observed) else None,
            "median": float(observed.median()) if len(observed) else None,
            "maximum": float(observed.max()) if len(observed) else None,
        }

    association_summaries = {}
    target_column = "is_eligible_MUDRA-PMMY"
    target = pd.to_numeric(frame[target_column], errors="coerce")
    for feature in CATEGORICAL_FEATURES:
        summary = _group_rates(
            frame.assign(**{target_column: target}),
            target_column,
            feature,
        )
        if summary:
            association_summaries[feature] = summary

    report = {
        "source_file": str(source),
        "source_bytes": source.stat().st_size,
        "source_modified": False,
        "rows": int(len(frame)),
        "source_columns": int(len(header)),
        "analysis_level": "aggregate-only; one row per reported group/summary",
        "direct_identifiers_loaded": False,
        "excluded_columns": [
            "Applicant_ID",
            "Full_Name",
            "Date_of_Birth",
            "Mobile_Number",
            "Gender",
            "Scheduled_Caste_Self_Declaration",
            "State",
            "District",
            "Language_Proficiency",
            "all recommendation, routing, and loan-decision output fields",
        ],
        "group_suppression_minimum_rows": MIN_GROUP_SIZE,
        "feature_missing_counts": feature_missingness,
        "numeric_feature_summary": numeric_summary,
        "publisher_eligibility_flag_summary": target_summary,
        "mudra_eligibility_flag_rates_by_non_sensitive_feature": association_summaries,
        "limitations": [
            "Kaggle publisher describes eligibility and scheme outputs as rule-based.",
            "No traceable source, data-generation method, observation period, consent basis, or verified disbursement outcome was found.",
            "Rows may be synthetic; this has not been confirmed.",
            "Eligibility flags are not evidence of actual application, qualification, approval, or finance access.",
            "The grouped values are descriptive of this downloaded file and are not population estimates.",
            "Do not interpret the flag as a real-world eligibility prediction or loan recommendation.",
            "The file contains direct identifiers and sensitive socioeconomic data; none are included in this report.",
        ],
    }

    output = Path(report_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
