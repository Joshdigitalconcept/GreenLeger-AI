"""Command-line entry point for the GreenLedger AI data profile."""

import json
import argparse
from pathlib import Path

from src.data.load_data import discover_datasets
from src.data.profile_findex import profile_findex_files
from src.data.profile_imf import profile_imf_files, prepare_imf_country_year
from src.data.world_bank_environment import download_and_prepare_environment
from src.analytics.opportunity_analysis import build_country_opportunity_table
from src.data.profile_kaggle_msme import profile_kaggle_msme
from src.analytics.finance_track_report import generate_finance_track_report


def main() -> None:
    parser = argparse.ArgumentParser(description="GreenLedger AI Findex pipeline")
    parser.add_argument(
        "--train-model",
        action="store_true",
        help="Compare and train survey-weighted models using account_fin",
    )
    parser.add_argument(
        "--prepare-imf",
        action="store_true",
        help="Create a selected IMF FAS/WEO country-year extract",
    )
    parser.add_argument(
        "--prepare-environment",
        action="store_true",
        help="Download and prepare World Bank environment indicators",
    )
    parser.add_argument(
        "--build-opportunities",
        action="store_true",
        help="Join country-level Findex, IMF, and environmental data",
    )
    parser.add_argument(
        "--profile-kaggle-msme",
        action="store_true",
        help="Create an aggregate-only profile without loading applicant identifiers",
    )
    parser.add_argument(
        "--build-insights",
        action="store_true",
        help="Create aggregate Finance Track findings, candidate list, and charts",
    )
    args = parser.parse_args()

    files = discover_datasets()
    print("Available raw datasets:")
    for path in files:
        print(f"- {path}")
    if not files:
        print("\nNo source files found under data/raw.")
        return

    profile = profile_findex_files(Path("data/raw/findex"))
    if profile is not None:
        output = Path("reports/findex_data_profile.json")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(profile, indent=2), encoding="utf-8")
        microdata = profile["individual_microdata"]
        country = profile["country_database"]
        print(f"\nProfile written to {output}")
        print(
            f"Microdata: {microdata['rows']:,} respondents, "
            f"{microdata['economies']} economies, "
            f"{microdata['years']}"
        )
        print(
            f"Country database: {country['rows']:,} records, "
            f"{country['economies']} economies, "
            f"{country['years']}"
        )

    imf_profile = profile_imf_files()
    if "fas" in imf_profile:
        print(
            f"\nIMF FAS: {imf_profile['fas']['rows']:,} records, "
            f"{imf_profile['fas']['economies']} economies"
        )
    if "weo" in imf_profile:
        print(
            f"IMF WEO: {imf_profile['weo']['rows']:,} records, "
            f"{imf_profile['weo']['economies']} economies"
        )

    if profile is not None:
        print(
            "\nRecommended initial Findex target: account_fin. "
            "Training remains a separate, explicit step."
        )
    if args.prepare_imf:
        imf_data, imf_report = prepare_imf_country_year()
        report_path = Path("reports/imf_country_year_profile.json")
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(imf_report, indent=2), encoding="utf-8")
        print(
            f"\nIMF extract: {imf_report['processed_rows']:,} country-year rows, "
            f"{imf_report['processed_economies']} economies"
        )
        print(f"Processed data: {imf_report['output']}")
        print(f"Report: {report_path}")
    if args.prepare_environment:
        _, environment_report = download_and_prepare_environment()
        report_path = Path("reports/world_bank_environment_profile.json")
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(environment_report, indent=2), encoding="utf-8")
        prep = environment_report["preparation"]
        print(
            f"\nWorld Bank environment data: {prep['processed_rows']:,} "
            f"country-year rows, {prep['processed_country_codes']} country codes"
        )
        print(f"Processed data: {prep['output']}")
        print(f"Report: {report_path}")
    if args.build_opportunities:
        _, opportunity_report = build_country_opportunity_table()
        print(
            f"\nOpportunity table: {opportunity_report['findex_country_year_rows']:,} "
            "Findex country-year rows"
        )
        print(
            "Matched environmental coverage: "
            + ", ".join(
                f"{indicator}={details['matched_country_year_rows']}"
                for indicator, details in opportunity_report[
                    "environment_indicator_coverage"
                ].items()
            )
        )
        print(f"Processed data: {opportunity_report['output']}")
        print("Coverage report: reports/country_opportunity_coverage.json")
    if args.profile_kaggle_msme:
        kaggle_report = profile_kaggle_msme()
        print(
            f"\nKaggle MSME aggregate profile: {kaggle_report['rows']:,} rows; "
            f"{kaggle_report['source_columns']} source fields"
        )
        print(f"Aggregate report: reports/kaggle_msme_aggregate_profile.json")
        print(
            "Warning: eligibility flags are unverified publisher outputs, "
            "not observed finance outcomes."
        )
    if args.build_insights:
        insights = generate_finance_track_report()
        print(
            f"\nInsights generated: {insights['latest_wave_economies']} "
            f"economies in {insights['latest_survey_wave']}; "
            f"{insights['opportunity_screen']['candidate_rows']} exploratory "
            f"country candidates for follow-up."
        )
        print("HTML report: reports/finance_track/finance_track_insights.html")
        print("Machine-readable findings: reports/finance_track/finance_track_insights.json")
        print("No Kaggle applicant records are used.")
    if args.train_model:
        from src.models.financial_inclusion import train_findex_model

        model_report = train_findex_model()
        weighted_metrics = model_report["test_metrics"]["survey_weighted"]
        print(
            f"\nSelected model: {model_report['selected_model']}; "
            f"held-out weighted ROC-AUC: {weighted_metrics['roc_auc']:.3f}"
        )
        print(f"Model: {model_report['model_file']}")
        print("Evaluation: reports/financial_inclusion_evaluation.json")


if __name__ == "__main__":
    main()
