"""Download and prepare World Bank country-level environment indicators."""

import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


INDICATORS = {
    "EG.FEC.RNEW.ZS": {
        "column": "renewable_energy_pct",
        "label": "Renewable energy consumption (% of total final energy consumption)",
        "higher_is_better": True,
    },
    "EG.EGY.PRIM.PP.KD": {
        "column": "energy_intensity_mj_per_2021_ppp_gdp",
        "label": "Energy intensity level of primary energy (MJ/$2021 PPP GDP)",
        "higher_is_better": False,
    },
    "EN.GHG.CO2.PC.CE.AR5": {
        "column": "co2_emissions_tco2e_per_capita",
        "label": "CO2 emissions excluding LULUCF per capita (t CO2e/capita)",
        "higher_is_better": False,
    },
}

BASE_URL = "https://api.worldbank.org/v2/country/all/indicator/{indicator}"


def _request_json(url: str) -> list:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "GreenLedgerAI/1.0 (public data research)"},
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            body = response.read().decode("utf-8")
    except (urllib.error.URLError, TimeoutError) as error:
        raise RuntimeError(f"World Bank API request failed for {url}: {error}") from error

    try:
        payload = json.loads(body)
    except json.JSONDecodeError as error:
        raise ValueError(f"World Bank API returned invalid JSON for {url}") from error
    if not isinstance(payload, list) or not payload:
        raise ValueError(f"World Bank API returned an unexpected response for {url}")
    if isinstance(payload[0], dict) and "message" in payload[0]:
        messages = payload[0]["message"]
        details = "; ".join(
            str(item.get("value", item)) for item in messages
        ) if isinstance(messages, list) else str(messages)
        raise ValueError(f"World Bank API rejected {url}: {details}")
    return payload


def download_indicators(
    raw_dir: str | Path = "data/raw/world_bank_environment",
    start_year: int = 2011,
    end_year: int = 2024,
) -> dict:
    """Fetch raw World Bank API JSON snapshots; never overwrite prior downloads."""
    if start_year > end_year:
        raise ValueError("start_year must be less than or equal to end_year")

    root = Path(raw_dir)
    root.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    report = {
        "source": "World Bank Indicators API v2",
        "requested_years": [start_year, end_year],
        "raw_files_modified": False,
        "indicators": {},
    }

    for indicator, details in INDICATORS.items():
        query = urllib.parse.urlencode({
            "format": "json",
            "per_page": 20000,
            "date": f"{start_year}:{end_year}",
        })
        url = f"{BASE_URL.format(indicator=indicator)}?{query}"
        payload = _request_json(url)
        if len(payload) < 2 or not isinstance(payload[1], list):
            raise ValueError(f"World Bank API returned no observation array for {indicator}")

        metadata = payload[0]
        observations = payload[1]
        pages = int(metadata.get("pages", 1))
        if pages > 1:
            observations = list(observations)
            for page in range(2, pages + 1):
                page_query = urllib.parse.urlencode({
                    "format": "json",
                    "per_page": 20000,
                    "date": f"{start_year}:{end_year}",
                    "page": page,
                })
                page_payload = _request_json(
                    f"{BASE_URL.format(indicator=indicator)}?{page_query}"
                )
                if len(page_payload) < 2 or not isinstance(page_payload[1], list):
                    raise ValueError(
                        f"World Bank API returned an invalid page for {indicator}: {page}"
                    )
                observations.extend(page_payload[1])

        output = root / f"{indicator}_{timestamp}.json"
        with output.open("x", encoding="utf-8") as destination:
            json.dump(payload[0:1] + [observations], destination)
        report["indicators"][indicator] = {
            "label": details["label"],
            "last_updated": metadata.get("lastupdated"),
            "returned_observations": len(observations),
            "raw_snapshot": str(output),
            "api_url": url,
        }

    report["raw_files_modified"] = True
    return report


def _latest_snapshot(raw_dir: Path, indicator: str) -> Path:
    snapshots = sorted(raw_dir.glob(f"{indicator}_*.json"))
    if not snapshots:
        raise FileNotFoundError(
            f"No World Bank snapshot for {indicator} under {raw_dir}; download first"
        )
    return snapshots[-1]


def prepare_environment_country_year(
    raw_dir: str | Path = "data/raw/world_bank_environment",
    output_path: str | Path = "data/processed/world_bank_environment_country_year.csv",
) -> tuple[pd.DataFrame, dict]:
    """Convert latest raw snapshots to a long-preserving country-year table."""
    root = Path(raw_dir)
    indicator_frames = []
    report = {
        "source": "World Bank Indicators API v2",
        "indicator_definitions": {},
        "raw_files_modified": False,
        "excluded_aggregates_without_iso3": 0,
    }

    for indicator, details in INDICATORS.items():
        snapshot = _latest_snapshot(root, indicator)
        payload = json.loads(snapshot.read_text(encoding="utf-8"))
        if len(payload) < 2 or not isinstance(payload[1], list):
            raise ValueError(f"Invalid World Bank JSON snapshot: {snapshot}")
        observations = payload[1]
        valid = 0
        excluded_aggregates = 0
        indicator_rows = []
        for observation in observations:
            country_code = observation.get("countryiso3code")
            value = observation.get("value")
            if not country_code:
                excluded_aggregates += 1
                continue
            try:
                year = int(observation["date"])
                numeric_value = float(value) if value is not None else None
            except (KeyError, TypeError, ValueError) as error:
                raise ValueError(
                    f"Malformed observation in {snapshot}: {observation}"
                ) from error
            indicator_rows.append({
                "country_code": country_code.upper(),
                "country_name": observation["country"]["value"],
                "year": year,
                details["column"]: numeric_value,
            })
            valid += 1
        indicator_frame = pd.DataFrame(indicator_rows)
        if indicator_frame.duplicated(["country_code", "year"]).any():
            raise ValueError(
                f"World Bank indicator {indicator} has duplicate country-year observations"
            )
        indicator_frames.append((indicator, indicator_frame))

        report["excluded_aggregates_without_iso3"] += excluded_aggregates
        report["indicator_definitions"][indicator] = {
            "label": details["label"],
            "source_snapshot": str(snapshot),
            "rows_with_iso3": valid,
            "rows_without_iso3_excluded": excluded_aggregates,
            "higher_is_better_for_comparison": details["higher_is_better"],
        }

    wide = None
    for indicator, indicator_frame in indicator_frames:
        indicator_frame = indicator_frame.rename(
            columns={"country_name": f"country_name_{indicator}"}
        )
        if wide is None:
            wide = indicator_frame
        else:
            wide = wide.merge(
                indicator_frame,
                on=["country_code", "year"],
                how="outer",
                validate="one_to_one",
            )

    name_columns = [f"country_name_{indicator}" for indicator, _ in indicator_frames]
    wide["country_name"] = wide[name_columns].bfill(axis=1).iloc[:, 0]
    wide = wide.drop(columns=name_columns)
    desired_columns = [
        "country_code",
        "country_name",
        "year",
        *[details["column"] for details in INDICATORS.values()],
    ]
    wide = wide[desired_columns]

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    wide.to_csv(output, index=False)
    report["processed_rows"] = int(len(wide))
    report["processed_country_codes"] = int(wide["country_code"].nunique())
    report["year_coverage"] = sorted(wide["year"].dropna().astype(int).unique().tolist())
    report["output"] = str(output)
    report["normalization"] = (
        "No composite sustainability score is created. Indicator columns remain "
        "measured values; comparative ranks are calculated separately by year."
    )
    return wide, report


def download_and_prepare_environment(
    raw_dir: str | Path = "data/raw/world_bank_environment",
    output_path: str | Path = "data/processed/world_bank_environment_country_year.csv",
) -> tuple[pd.DataFrame, dict]:
    download_report = download_indicators(raw_dir=raw_dir)
    frame, preparation_report = prepare_environment_country_year(
        raw_dir=raw_dir,
        output_path=output_path,
    )
    return frame, {
        "download": download_report,
        "preparation": preparation_report,
    }
