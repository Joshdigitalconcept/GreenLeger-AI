import numpy as np
import json
import pandas as pd
import pytest

from src.analytics.opportunity_analysis import join_country_opportunities
from src.data.load_data import discover_datasets, profile_dataset
from src.data.profile_findex import profile_findex_files
from src.features.feature_engineering import build_preprocessor
from src.models.sustainability import normalize_indicators
from src.models.evaluation import evaluate_binary_model
from src.models.evaluation import (
    evaluate_calibration,
    evaluate_subgroups,
    evaluate_threshold_sensitivity,
)
from src.data.profile_imf import profile_imf_files
from src.data.world_bank_environment import (
    INDICATORS,
    prepare_environment_country_year,
)
from src.analytics.opportunity_analysis import rank_observed_indicators
from src.analytics.opportunity_analysis import build_country_opportunity_table
from src.data.profile_kaggle_msme import (
    ALLOWED_COLUMNS,
    profile_kaggle_msme,
)
from src.analytics.finance_track_report import generate_finance_track_report


def test_discovery_handles_empty_directory(tmp_path):
    assert discover_datasets(tmp_path) == []


def test_profile_dataset_reports_duplicates_and_missing_values():
    frame = pd.DataFrame({
        "country_code": ["GHA", "GHA"],
        "value": [1.0, None],
    })
    profile = profile_dataset(frame)
    assert profile["rows"] == 2
    assert profile["missing_values"]["value"] == 1


def test_normalization_only_uses_available_numeric_values():
    frame = pd.DataFrame({"renewable_share": [10, 20, 30]})
    result = normalize_indicators(frame, ["renewable_share"])
    assert result["renewable_share_normalized"].tolist() == [0.0, 0.5, 1.0]


def test_preprocessor_accepts_mixed_column_groups():
    preprocessor = build_preprocessor(["age"], ["sector"])
    assert preprocessor is not None


def test_country_join_requires_matching_keys():
    financial = pd.DataFrame({"country_code": ["GHA"], "year": [2021], "a": [1]})
    sustainability = pd.DataFrame({"country_code": ["KEN"], "year": [2021], "b": [2]})
    result = join_country_opportunities(financial, sustainability)
    assert result.empty


def test_findex_profile_uses_survey_weights_and_reports_groups(tmp_path):
    microdata = tmp_path / "findex_microdata_2025_labelled_update112425.csv"
    microdata.write_text(
        "year,economycode,wpid_random,wgt,account_fin,educ,inc_q,emp_in,urbanicity\n"
        "2024,GHA,1,1.0,1,2,3,1,1\n"
        "2024,GHA,2,3.0,0,,2,2,2\n",
        encoding="utf-8",
    )
    country = tmp_path / "GlobalFindexDatabase2025.csv"
    country.write_text(
        "codewb,year,group,group2\nGHA,2024,all,all\nGHA,2024,gender,women\n",
        encoding="utf-8",
    )

    profile = profile_findex_files(tmp_path)

    assert profile["individual_microdata"]["rows"] == 2
    assert profile["individual_microdata"]["target_weighted_positive_rate"] == 0.25
    assert profile["individual_microdata"]["selected_predictor_missing_counts"]["educ"] == 1
    assert profile["country_database"]["group_counts"] == {"all": 1, "gender": 1}
    assert profile["raw_files_modified"] is False


def test_evaluator_reports_survey_weighted_metrics():
    class FixedModel:
        classes_ = np.array([0, 1])

        def predict(self, features):
            return [0, 1]

        def predict_proba(self, features):
            return np.array([[0.8, 0.2], [0.1, 0.9]])

    metrics = evaluate_binary_model(
        FixedModel(),
        pd.DataFrame({"x": [1, 2]}),
        pd.Series([0, 1]),
        sample_weight=pd.Series([1.0, 3.0]),
    )

    assert metrics["accuracy"] == 1.0
    assert metrics["survey_weighted"]["accuracy"] == 1.0
    assert metrics["survey_weighted"]["roc_auc"] == 1.0


def test_subgroup_evaluation_reports_weighted_rates_and_hides_small_groups():
    class FixedModel:
        classes_ = np.array([0, 1])

        def predict_proba(self, features):
            return np.array([[0.8, 0.2], [0.2, 0.8], [0.2, 0.8], [0.8, 0.2]])

    features = pd.DataFrame({
        "female": [0, 0, 1, 1],
        "inc_q": [1, 1, 2, 2],
    })
    report = evaluate_subgroups(
        FixedModel(),
        features,
        pd.Series([0, 1, 1, 0]),
        pd.Series([1.0, 3.0, 2.0, 2.0]),
        group_columns=["female", "inc_q"],
        minimum_group_rows=2,
    )

    female_groups = report["female"]["groups"]
    assert len(female_groups) == 2
    assert female_groups[0]["observed_access_rate"] == pytest.approx(0.75)
    assert female_groups[0]["predicted_access_rate"] == pytest.approx(0.75)
    assert female_groups[0]["true_positive_rate"] == pytest.approx(1.0)
    assert female_groups[0]["positive_rows"] == 1
    assert female_groups[0]["negative_rows"] == 1
    assert female_groups[0]["false_positive_count"] == 0
    assert female_groups[0]["false_negative_count"] == 0
    interval = female_groups[0]["false_positive_rate_unweighted_wilson_95"]
    assert interval[0] == 0.0
    assert interval[1] > 0.0
    assert report["female"]["excluded_small_group_count"] == 0


def test_calibration_and_threshold_sensitivity_report_weighted_metrics():
    class FixedModel:
        classes_ = np.array([0, 1])

        def predict_proba(self, features):
            return np.array([[0.1, 0.2], [0.2, 0.7], [0.3, 0.9]])

    model = FixedModel()
    features = pd.DataFrame({"regionwb": ["A", "A", "B"]})
    target = pd.Series([0, 1, 1])
    weights = pd.Series([1.0, 2.0, 3.0])

    calibration = evaluate_calibration(model, features, target, weights, bins=2)
    sensitivity = evaluate_threshold_sensitivity(
        model,
        features,
        target,
        weights,
        group_column="regionwb",
        thresholds=[0.5],
    )

    assert calibration["survey_weighted_brier_score"] >= 0
    assert calibration["survey_weighted_expected_calibration_error"] >= 0
    assert len(calibration["bins"]) == 2
    assert sensitivity["thresholds"][0]["overall_survey_weighted"] == {
        "true_positive_rate": 1.0,
        "false_positive_rate": 0.0,
    }


def test_subgroup_evaluation_rejects_missing_columns_and_bad_weights():
    class FixedModel:
        classes_ = np.array([0, 1])

        def predict_proba(self, features):
            return np.array([[0.8, 0.2], [0.2, 0.8]])

    features = pd.DataFrame({"group": [0, 1]})
    target = pd.Series([0, 1])
    with pytest.raises(ValueError, match="Unknown subgroup columns"):
        evaluate_subgroups(FixedModel(), features, target, None, ["missing"])
    with pytest.raises(ValueError, match="finite and non-negative"):
        evaluate_subgroups(
            FixedModel(),
            features,
            target,
            pd.Series([1.0, float("nan")]),
            ["group"],
            minimum_group_rows=1,
        )


def test_imf_profile_handles_missing_files(tmp_path):
    profile = profile_imf_files(tmp_path)
    assert profile["raw_files_modified"] is False
    assert "fas" not in profile
    assert "weo" not in profile


def test_environment_preparation_keeps_values_and_excludes_missing_country_codes(tmp_path):
    observations = {
        "country": {"id": "GHA", "value": "Ghana"},
        "countryiso3code": "GHA",
        "date": "2021",
        "value": 20.0,
    }
    aggregate = {
        "country": {"id": "ZH", "value": "Africa Eastern and Southern"},
        "countryiso3code": "",
        "date": "2021",
        "value": 40.0,
    }
    for indicator in INDICATORS:
        (tmp_path / f"{indicator}_20260101T000000Z.json").write_text(
            json.dumps([{"lastupdated": "2026-01-01"}, [observations, aggregate]]),
            encoding="utf-8",
        )

    frame, report = prepare_environment_country_year(
        tmp_path,
        tmp_path / "processed.csv",
    )

    assert len(frame) == 1
    assert frame.loc[0, "country_code"] == "GHA"
    assert frame.loc[0, "renewable_energy_pct"] == 20.0
    assert report["excluded_aggregates_without_iso3"] == 3


def test_indicator_percentiles_respect_favorable_direction():
    frame = pd.DataFrame({
        "year": [2022, 2022],
        "renewable_energy_pct": [10.0, 40.0],
        "energy_intensity_mj_per_2021_ppp_gdp": [5.0, 2.0],
        "co2_emissions_tco2e_per_capita": [8.0, 1.0],
        "formal_account_ownership_rate": [0.8, 0.3],
    })

    ranked = rank_observed_indicators(frame)

    assert ranked.loc[1, "renewable_energy_pct_favorable_percentile"] > ranked.loc[
        0, "renewable_energy_pct_favorable_percentile"
    ]
    assert ranked.loc[1, "energy_intensity_mj_per_2021_ppp_gdp_favorable_percentile"] > ranked.loc[
        0, "energy_intensity_mj_per_2021_ppp_gdp_favorable_percentile"
    ]
    assert ranked.loc[1, "co2_emissions_tco2e_per_capita_favorable_percentile"] > ranked.loc[
        0, "co2_emissions_tco2e_per_capita_favorable_percentile"
    ]


def test_opportunity_table_uses_exact_country_year_joins(tmp_path):
    findex_path = tmp_path / "findex.csv"
    pd.DataFrame({
        "codewb": ["GHA", "KEN"],
        "countrynewwb": ["Ghana", "Kenya"],
        "year": [2021, 2021],
        "group": ["all", "all"],
        "group2": ["all", "all"],
        "fiaccount_t_d": [0.6, 0.4],
    }).to_csv(findex_path, index=False)
    imf_path = tmp_path / "imf.csv"
    pd.DataFrame({
        "country_code": ["GHA"],
        "country_name": ["Ghana"],
        "year": [2021],
        "fas_branches": [10],
    }).to_csv(imf_path, index=False)
    environment_path = tmp_path / "environment.csv"
    pd.DataFrame({
        "country_code": ["GHA"],
        "country_name": ["Ghana"],
        "year": [2021],
        "renewable_energy_pct": [30.0],
        "energy_intensity_mj_per_2021_ppp_gdp": [4.0],
        "co2_emissions_tco2e_per_capita": [1.2],
    }).to_csv(environment_path, index=False)

    table, report = build_country_opportunity_table(
        findex_path=findex_path,
        imf_path=imf_path,
        environment_path=environment_path,
        output_path=tmp_path / "joined.csv",
        report_path=tmp_path / "coverage.json",
    )

    assert len(table) == 2
    assert table.loc[table.country_code == "GHA", "fas_branches"].iloc[0] == 10
    assert pd.isna(
        table.loc[table.country_code == "KEN", "renewable_energy_pct"].iloc[0]
    )
    assert report["environment_indicator_coverage"]["renewable_energy_pct"][
        "matched_country_year_rows"
    ] == 1


def test_kaggle_profile_excludes_identifiers_and_suppresses_small_groups(tmp_path):
    source = tmp_path / "msme.csv"
    frame = pd.DataFrame({column: [0, 1, 0, 1] for column in ALLOWED_COLUMNS})
    frame["is_eligible_MUDRA-PMMY"] = [0, 1, 1, 0]
    frame["Project_Type_Category"] = ["A", "A", "B", "B"]
    frame["Annual_Family_Income"] = [100, 200, 300, 400]
    frame["Full_Name"] = ["Name Sentinel"] * 4
    frame["Mobile_Number"] = ["Phone Sentinel"] * 4
    frame.to_csv(source, index=False)
    report_path = tmp_path / "aggregate.json"

    report = profile_kaggle_msme(source, report_path)
    saved_report = report_path.read_text(encoding="utf-8")

    assert report["rows"] == 4
    assert report["direct_identifiers_loaded"] is False
    assert report["source_modified"] is False
    assert "Full_Name" in report["excluded_columns"]
    assert "Name Sentinel" not in saved_report
    assert "Phone Sentinel" not in saved_report
    assert "Mobile_Number" not in ALLOWED_COLUMNS
    assert report["mudra_eligibility_flag_rates_by_non_sensitive_feature"] == {}


def test_finance_track_report_creates_caveated_aggregate_outputs(tmp_path):
    rows = []
    for year in [2021, 2024]:
        for index in range(8):
            rows.append({
                "country_code": f"C{index:02}",
                "country_name": f"Country {index}",
                "year": year,
                "formal_account_ownership_rate": index / 10,
                "renewable_energy_pct": float(index * 5),
                "energy_intensity_mj_per_2021_ppp_gdp": float(10 - index),
                "co2_emissions_tco2e_per_capita": float(20 - index),
                "renewable_energy_pct_favorable_percentile": (index + 1) / 8,
                "energy_intensity_mj_per_2021_ppp_gdp_favorable_percentile": (index + 1) / 8,
                "co2_emissions_tco2e_per_capita_favorable_percentile": (index + 1) / 8,
            })
    source = tmp_path / "country_context.csv"
    pd.DataFrame(rows).to_csv(source, index=False)
    output_dir = tmp_path / "report"

    report = generate_finance_track_report(
        input_path=source,
        output_dir=output_dir,
        candidate_path=tmp_path / "candidates.csv",
    )

    assert report["analysis_unit"] == "country/economy-year"
    assert report["environment_comparison_year"] == 2021
    assert report["opportunity_screen"]["is_investment_recommendation"] is False
    assert (output_dir / "finance_track_insights.html").is_file()
    assert (output_dir / "inclusion_trend.svg").is_file()
    assert (tmp_path / "candidates.csv").is_file()
