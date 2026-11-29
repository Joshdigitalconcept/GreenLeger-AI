"""Country-year integration for financial inclusion and sustainability context."""

import json
from pathlib import Path

import pandas as pd


ENVIRONMENT_INDICATORS = {
    "renewable_energy_pct": True,
    "energy_intensity_mj_per_2021_ppp_gdp": False,
    "co2_emissions_tco2e_per_capita": False,
}


def _validate_country_year(frame: pd.DataFrame, name: str) -> None:
    keys = ["country_code", "year"]
    missing = sorted(set(keys).difference(frame.columns))
    if missing:
        raise KeyError(f"{name} missing required columns: {missing}")
    if frame[keys].isna().any().any():
        raise ValueError(f"{name} contains missing country/year keys")
    duplicates = frame.duplicated(keys)
    if duplicates.any():
        raise ValueError(f"{name} contains duplicate country/year keys")


def rank_observed_indicators(frame: pd.DataFrame) -> pd.DataFrame:
    """Create separate within-year comparative percentiles; no composite score."""
    ranked = frame.copy()
    for column, higher_is_better in ENVIRONMENT_INDICATORS.items():
        if column not in ranked:
            raise KeyError(f"Required environmental indicator missing: {column}")
        values = pd.to_numeric(ranked[column], errors="coerce")
        ranked[f"{column}_favorable_percentile"] = values.groupby(
            ranked["year"]
        ).rank(
            method="average",
            pct=True,
            ascending=higher_is_better,
        )
    if "formal_account_ownership_rate" in ranked:
        values = pd.to_numeric(ranked["formal_account_ownership_rate"], errors="coerce")
        ranked["inclusion_gap_rank"] = values.groupby(ranked["year"]).rank(
            method="min",
            ascending=True,
        )
    return ranked


def build_country_opportunity_table(
    findex_path: str | Path = "data/raw/findex/GlobalFindexDatabase2025.csv",
    imf_path: str | Path = "data/processed/imf_country_year.csv",
    environment_path: str | Path = "data/processed/world_bank_environment_country_year.csv",
    output_path: str | Path = "data/processed/country_opportunity_context.csv",
    report_path: str | Path = "reports/country_opportunity_coverage.json",
) -> tuple[pd.DataFrame, dict]:
    """Join overall Findex, IMF, and environmental data on exact country/year keys."""
    findex_file, imf_file, environment_file = map(
        Path,
        (findex_path, imf_path, environment_path),
    )
    for path, label in (
        (findex_file, "Findex country database"),
        (imf_file, "processed IMF country-year data"),
        (environment_file, "processed environment country-year data"),
    ):
        if not path.is_file():
            raise FileNotFoundError(f"{label} not found: {path}")

    required = {
        "codewb", "countrynewwb", "year", "group", "group2", "fiaccount_t_d"
    }
    columns = pd.read_csv(findex_file, nrows=0).columns
    missing = sorted(required.difference(columns))
    if missing:
        raise KeyError(f"Findex country data missing columns: {missing}")
    findex = pd.read_csv(findex_file, usecols=sorted(required), low_memory=False)
    findex = findex[(findex.group == "all") & (findex.group2 == "all")].copy()
    findex = findex.rename(columns={
        "codewb": "country_code",
        "countrynewwb": "country_name",
        "fiaccount_t_d": "formal_account_ownership_rate",
    })
    findex["country_code"] = findex.country_code.astype("string").str.upper().str.strip()
    findex["year"] = pd.to_numeric(findex.year, errors="raise").astype(int)
    findex["formal_account_ownership_rate"] = pd.to_numeric(
        findex.formal_account_ownership_rate,
        errors="coerce",
    )
    invalid_rate = (
        findex.formal_account_ownership_rate.notna()
        & ~findex.formal_account_ownership_rate.between(0, 1)
    )
    if invalid_rate.any():
        raise ValueError("Findex account ownership values must be proportions from 0 to 1")
    findex = findex[
        ["country_code", "country_name", "year", "formal_account_ownership_rate"]
    ]
    _validate_country_year(findex, "Findex overall country estimates")

    imf = pd.read_csv(imf_file, low_memory=False).rename(
        columns={"country_name": "imf_country_name"}
    )
    imf["country_code"] = imf.country_code.astype("string").str.upper().str.strip()
    imf["year"] = pd.to_numeric(imf.year, errors="raise").astype(int)
    _validate_country_year(imf, "IMF country-year data")

    environment = pd.read_csv(environment_file, low_memory=False).rename(
        columns={"country_name": "environment_country_name"}
    )
    environment["country_code"] = (
        environment.country_code.astype("string").str.upper().str.strip()
    )
    environment["year"] = pd.to_numeric(environment.year, errors="raise").astype(int)
    _validate_country_year(environment, "environment country-year data")

    integrated = findex.merge(
        imf,
        on=["country_code", "year"],
        how="left",
        validate="one_to_one",
    ).merge(
        environment,
        on=["country_code", "year"],
        how="left",
        validate="one_to_one",
    )
    integrated = rank_observed_indicators(integrated).sort_values(
        ["year", "inclusion_gap_rank", "country_code"],
        na_position="last",
    ).reset_index(drop=True)

    fas_columns = [c for c in integrated if c.startswith("fas_")]
    weo_columns = [c for c in integrated if c.startswith("weo_")]
    imf_columns = fas_columns + weo_columns
    no_matches = pd.Series(False, index=integrated.index)
    has_fas = integrated[fas_columns].notna().any(axis=1) if fas_columns else no_matches
    has_weo = integrated[weo_columns].notna().any(axis=1) if weo_columns else no_matches
    has_imf = integrated[imf_columns].notna().any(axis=1) if imf_columns else no_matches

    yearly_coverage = []
    for year, group in integrated.groupby("year", sort=True):
        yearly_coverage.append({
            "year": int(year),
            "findex_country_rows": int(len(group)),
            "imf_fas_rows_with_any_selected_value": int(
                group[fas_columns].notna().any(axis=1).sum()
            ) if fas_columns else 0,
            "imf_weo_rows_with_any_selected_value": int(
                group[weo_columns].notna().any(axis=1).sum()
            ) if weo_columns else 0,
            "environment_rows_with_all_three_indicators": int(
                group[list(ENVIRONMENT_INDICATORS)].notna().all(axis=1).sum()
            ),
        })

    coverage = {}
    for column in ENVIRONMENT_INDICATORS:
        observed = integrated[column].notna()
        coverage[column] = {
            "matched_country_year_rows": int(observed.sum()),
            "coverage_rate": float(observed.mean()),
        }

    if "imf_country_name" in integrated:
        name_mismatch = (
            integrated.imf_country_name.notna()
            & (integrated.country_name.str.casefold()
               != integrated.imf_country_name.str.casefold())
        )
        mismatch_count = int(name_mismatch.sum())
    else:
        mismatch_count = 0

    report = {
        "unit_of_analysis": "country-year",
        "findex_selection": "Rows where group=all and group2=all; field fiaccount_t_d",
        "join_method": "Left join on exact uppercase country code and exact year",
        "findex_country_year_rows": int(len(findex)),
        "findex_unique_country_codes": int(findex.country_code.nunique()),
        "year_coverage": sorted(int(year) for year in findex.year.unique()),
        "imf_matched_country_year_rows": int(has_imf.sum()),
        "imf_country_year_coverage_rate": float(has_imf.mean()),
        "imf_fas_matched_country_year_rows": int(has_fas.sum()),
        "imf_weo_matched_country_year_rows": int(has_weo.sum()),
        "environment_indicator_coverage": coverage,
        "country_year_coverage": yearly_coverage,
        "imf_findex_country_name_mismatches": mismatch_count,
        "missing_findex_account_rate_rows": int(
            integrated.formal_account_ownership_rate.isna().sum()
        ),
        "score_method": (
            "No composite score. Environmental favorable percentiles are separate "
            "within-year comparisons; inclusion gap rank is based only on observed "
            "Findex account ownership."
        ),
        "limitations": [
            "All integrated indicators are country-level, not person- or business-level.",
            "Only exact country-code and year matches are used; no interpolation is performed.",
            "FAS counts and balances may have different units, sectors, and coverage.",
            "Country-code matches do not guarantee identical country-name conventions.",
            "Percentile ranks are relative to available matched countries, not sustainability thresholds.",
            "Favorable directions do not certify sustainability.",
            "No causal or investment-return claim is inferred.",
        ],
    }

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    integrated.to_csv(output, index=False)
    report["output"] = str(output)
    report_file = Path(report_path)
    report_file.parent.mkdir(parents=True, exist_ok=True)
    report_file.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return integrated, report


def join_country_opportunities(
    financial_inclusion: pd.DataFrame,
    sustainability: pd.DataFrame,
    country_column: str = "country_code",
    year_column: str = "year",
) -> pd.DataFrame:
    """Join country-year context without implying person-level linkage."""
    keys = [country_column, year_column]
    for label, frame in (
        ("financial inclusion", financial_inclusion),
        ("sustainability", sustainability),
    ):
        missing = sorted(set(keys).difference(frame.columns))
        if missing:
            raise KeyError(f"{label} data missing join keys: {missing}")
        if frame.duplicated(keys).any():
            raise ValueError(f"{label} data has duplicate country/year keys")
    return financial_inclusion.merge(
        sustainability,
        on=keys,
        how="inner",
        validate="one_to_one",
    )
