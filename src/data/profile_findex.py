"""Streaming profile for the World Bank Global Findex CSV exports."""

import csv
from collections import Counter
from pathlib import Path


MICRODATA_NAME = "findex_microdata_2025_labelled_update112425.csv"
COUNTRY_NAME = "GlobalFindexDatabase2025.csv"
TARGET = "account_fin"
MICRODATA_MISSING_FIELDS = ("educ", "inc_q", "emp_in", "urbanicity")


def _profile_microdata(path: Path) -> dict:
    counts = Counter()
    years = Counter()
    economies = set()
    respondent_ids = set()
    duplicate_ids = 0
    missing = Counter()
    weighted_target = Counter()
    weight_total = 0.0
    row_count = 0
    columns = None

    with path.open("r", newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        columns = reader.fieldnames or []
        required = {
            "year", "economycode", "wpid_random", "wgt", TARGET,
            *MICRODATA_MISSING_FIELDS,
        }
        absent = sorted(required.difference(columns))
        if absent:
            raise ValueError(f"Findex microdata missing required fields: {absent}")

        for row in reader:
            row_count += 1
            years[row["year"]] += 1
            economies.add(row["economycode"])
            respondent_id = row["wpid_random"]
            if respondent_id in respondent_ids:
                duplicate_ids += 1
            respondent_ids.add(respondent_id)
            for field in MICRODATA_MISSING_FIELDS:
                if not row[field]:
                    missing[field] += 1

            target_value = row[TARGET]
            counts[target_value] += 1
            weight = float(row["wgt"])
            weight_total += weight
            weighted_target[target_value] += weight

    yes_weight = weighted_target["1"]
    weighted_prevalence = (
        yes_weight / weight_total if weight_total else None
    )
    return {
        "file": str(path),
        "bytes": path.stat().st_size,
        "rows": row_count,
        "columns": len(columns),
        "years": dict(sorted(years.items())),
        "economies": len(economies),
        "unique_respondent_ids": len(respondent_ids),
        "duplicate_respondent_ids": duplicate_ids,
        "selected_predictor_missing_counts": dict(sorted(missing.items())),
        "target": TARGET,
        "target_counts": dict(sorted(counts.items())),
        "target_unweighted_positive_rate": (
            counts["1"] / row_count if row_count else None
        ),
        "target_weighted_positive_rate": weighted_prevalence,
        "weight_column": "wgt",
    }


def _profile_country_database(path: Path) -> dict:
    required = {"codewb", "year", "group", "group2"}
    row_count = 0
    economies = set()
    years = Counter()
    groups = Counter()
    group2 = Counter()
    keys = Counter()

    with path.open("r", newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        columns = reader.fieldnames or []
        absent = sorted(required.difference(columns))
        if absent:
            raise ValueError(f"Findex country database missing fields: {absent}")
        for row in reader:
            row_count += 1
            economies.add(row["codewb"])
            years[row["year"]] += 1
            groups[row["group"]] += 1
            group2[row["group2"]] += 1
            keys[(row["codewb"], row["year"], row["group"], row["group2"])] += 1

    duplicate_keys = sum(count - 1 for count in keys.values() if count > 1)
    return {
        "file": str(path),
        "bytes": path.stat().st_size,
        "rows": row_count,
        "columns": len(columns),
        "years": dict(sorted(years.items())),
        "economies": len(economies),
        "group_counts": dict(sorted(groups.items())),
        "group2_counts": dict(sorted(group2.items())),
        "duplicate_country_year_group_group2_keys": duplicate_keys,
    }


def profile_findex_files(raw_dir: str | Path = "data/raw/findex") -> dict | None:
    """Profile both recognized Findex datasets without modifying the inputs."""
    root = Path(raw_dir)
    microdata_path = root / MICRODATA_NAME
    country_path = root / COUNTRY_NAME
    if not microdata_path.is_file() and not country_path.is_file():
        return None

    profile = {
        "source": "World Bank Global Findex 2025",
        "raw_files_modified": False,
    }
    if microdata_path.is_file():
        profile["individual_microdata"] = _profile_microdata(microdata_path)
    if country_path.is_file():
        profile["country_database"] = _profile_country_database(country_path)
    return profile
