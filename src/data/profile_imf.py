"""Profile and reshape IMF FAS/WEO wide exports."""

from pathlib import Path

import pandas as pd


FAS_NAME = "dataset_2026-11-28T17_38_54.684569092Z_DEFAULT_INTEGRATION_IMF.STA_FAS_9.0.0.csv"
WEO_NAME = "dataset_2026-11-28T17_40_25.092236990Z_DEFAULT_INTEGRATION_IMF.RES_WEO_9.0.0.csv"

FAS_INDICATORS = [
    "Branches excluding headquarters",
    "Automated teller machines (ATMs)",
    "Deposit accounts",
    "Loan accounts",
    "Registered mobile money agent outlets",
    "Registered mobile money accounts",
    "Outstanding deposits",
    "Outstanding loans",
]

WEO_INDICATORS = [
    "Gross domestic product (GDP), Constant prices, Percent change",
    "Gross domestic product (GDP), Per capita, purchasing power parity (PPP) international dollar, ICP benchmarks 2017-2021",
    "All Items, Consumer price index (CPI), Period average, percent change",
    "Unemployment rate",
]


def _wide_to_long(frame: pd.DataFrame, metadata_columns: list[str]) -> pd.DataFrame:
    year_columns = [
        column for column in frame.columns
        if column.isdigit()
    ]
    return frame.melt(
        id_vars=metadata_columns,
        value_vars=year_columns,
        var_name="year",
        value_name="value",
    ).dropna(subset=["value"]).assign(year=lambda frame: frame["year"].astype(int))


def profile_imf_files(raw_dir: str | Path = "data/raw/imf") -> dict:
    root = Path(raw_dir)
    result = {"source": "IMF FAS and WEO", "raw_files_modified": False}
    fas_path = root / FAS_NAME
    weo_path = root / WEO_NAME

    if fas_path.is_file():
        frame = pd.read_csv(fas_path, low_memory=False)
        result["fas"] = {
            "file": str(fas_path),
            "bytes": fas_path.stat().st_size,
            "rows": int(len(frame)),
            "columns": int(len(frame.columns)),
            "economies": int(frame["COUNTRY"].nunique()),
            "indicators": int(frame["INDICATOR"].nunique()),
            "indicator_names": sorted(frame["INDICATOR"].dropna().unique().tolist()),
            "selected_indicator_names": [
                name for name in FAS_INDICATORS if name in set(frame["INDICATOR"])
            ],
            "missing_selected_indicator_names": [
                name for name in FAS_INDICATORS if name not in set(frame["INDICATOR"])
            ],
        }

    if weo_path.is_file():
        frame = pd.read_csv(weo_path, low_memory=False)
        result["weo"] = {
            "file": str(weo_path),
            "bytes": weo_path.stat().st_size,
            "rows": int(len(frame)),
            "columns": int(len(frame.columns)),
            "economies": int(frame["COUNTRY"].nunique()),
            "indicators": int(frame["INDICATOR"].nunique()),
            "selected_indicator_names": [
                name for name in WEO_INDICATORS if name in set(frame["INDICATOR"])
            ],
            "missing_selected_indicator_names": [
                name for name in WEO_INDICATORS if name not in set(frame["INDICATOR"])
            ],
        }
    return result


def prepare_imf_country_year(
    raw_dir: str | Path = "data/raw/imf",
    output_path: str | Path = "data/processed/imf_country_year.csv",
) -> tuple[pd.DataFrame, dict]:
    """Create selected, country-year FAS/WEO extracts with transparent metadata."""
    root = Path(raw_dir)
    fas_path = root / FAS_NAME
    weo_path = root / WEO_NAME
    tables = []
    report = {
        "source": "IMF FAS and WEO",
        "selected_fas_indicators": FAS_INDICATORS,
        "selected_weo_indicators": WEO_INDICATORS,
        "raw_files_modified": False,
        "unmatched_or_missing": {},
    }

    if fas_path.is_file():
        fas = pd.read_csv(fas_path, low_memory=False)
        available = fas[fas["INDICATOR"].isin(FAS_INDICATORS)].copy()
        bank_indicators = {
            "Branches excluding headquarters",
            "Deposit accounts",
            "Loan accounts",
            "Outstanding deposits",
            "Outstanding loans",
        }
        available = available[
            (
                available["INDICATOR"].isin(bank_indicators)
                & (available["SECTOR"] == "Deposit-taking corporations, except the central bank")
                & (available["SEX"] == "Total")
                & (available["COUNTERPARTY_SECTOR"] == "Not applicable")
            )
            | (
                ~available["INDICATOR"].isin(bank_indicators)
                & (available["SEX"] == "Total")
                & (available["COUNTERPARTY_SECTOR"] == "Not applicable")
            )
        ].copy()
        available["country_code"] = available["SERIES_CODE"].str.split(".").str[0]
        fas_long = _wide_to_long(
            available,
            [
                "COUNTRY", "country_code", "INDICATOR", "SECTOR",
                "COUNTERPARTY_SECTOR", "SEX", "UNIT", "SCALE",
            ],
        )
        fas_long["indicator_key"] = (
            "fas_"
            + fas_long["INDICATOR"].str.lower()
            .str.replace(r"[^a-z0-9]+", "_", regex=True)
            .str.strip("_")
        )
        fas_keyed = (
            fas_long.groupby(
                ["country_code", "COUNTRY", "year", "indicator_key"],
                as_index=False,
            )
            .agg(
                value=("value", "mean"),
                source_rows=("value", "count"),
                sector_values=("SECTOR", lambda values: "|".join(sorted(set(values.dropna())))),
                counterparty_values=(
                    "COUNTERPARTY_SECTOR",
                    lambda values: "|".join(sorted(set(values.dropna()))),
                ),
            )
        )
        fas_wide = fas_keyed.pivot(
            index=["country_code", "COUNTRY", "year"],
            columns="indicator_key",
            values="value",
        ).reset_index()
        tables.append(("fas", fas_wide.rename(columns={"COUNTRY": "fas_country_name"})))

    if weo_path.is_file():
        weo = pd.read_csv(weo_path, low_memory=False)
        available = weo[weo["INDICATOR"].isin(WEO_INDICATORS)].copy()
        available["country_code"] = available["SERIES_CODE"].str.split(".").str[0]
        weo_long = _wide_to_long(
            available,
            ["COUNTRY", "country_code", "INDICATOR", "UNIT", "SCALE"],
        )
        weo_long["indicator_key"] = (
            "weo_"
            + weo_long["INDICATOR"].str.lower()
            .str.replace(r"[^a-z0-9]+", "_", regex=True)
            .str.strip("_")
        )
        weo_keyed = (
            weo_long.groupby(
                ["country_code", "COUNTRY", "year", "indicator_key"],
                as_index=False,
            )
            .agg(value=("value", "mean"), source_rows=("value", "count"))
        )
        weo_wide = weo_keyed.pivot(
            index=["country_code", "COUNTRY", "year"],
            columns="indicator_key",
            values="value",
        ).reset_index()
        tables.append(("weo", weo_wide.rename(columns={"COUNTRY": "weo_country_name"})))

    if not tables:
        raise FileNotFoundError("No recognized IMF FAS or WEO source file was found")

    combined = tables[0][1]
    for _, table in tables[1:]:
        combined = combined.merge(
            table,
            on=["country_code", "year"],
            how="outer",
            validate="one_to_one",
        )
    name_columns = [
        column for column in ("fas_country_name", "weo_country_name")
        if column in combined
    ]
    if name_columns:
        combined["country_name"] = combined[name_columns].bfill(axis=1).iloc[:, 0]
        if len(name_columns) == 2:
            mismatch = (
                combined[name_columns[0]].notna()
                & combined[name_columns[1]].notna()
                & (combined[name_columns[0]] != combined[name_columns[1]])
            )
            report["country_name_mismatch_count"] = int(mismatch.sum())
        combined = combined.drop(columns=name_columns)
    combined["country_code"] = combined["country_code"].astype("string").str.upper()
    combined = combined.sort_values(["country_code", "year"]).reset_index(drop=True)
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    combined.to_csv(output, index=False)
    report["processed_rows"] = int(len(combined))
    report["processed_economies"] = int(combined["country_name"].nunique())
    report["country_code_source"] = (
        "Three-character economy prefix from IMF SERIES_CODE; normalized uppercase"
    )
    report["output"] = str(output)
    return combined, report
