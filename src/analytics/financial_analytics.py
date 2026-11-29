"""Financial inclusion analytical helpers."""

import pandas as pd


def summarize_country_inclusion(
    frame: pd.DataFrame,
    country_column: str,
    year_column: str,
    indicator_column: str,
) -> pd.DataFrame:
    """Compute descriptive country-year summaries from observed data."""
    required = {country_column, year_column, indicator_column}
    missing = sorted(required.difference(frame.columns))
    if missing:
        raise KeyError(f"Missing required columns: {', '.join(missing)}")
    values = pd.to_numeric(frame[indicator_column], errors="coerce")
    return (
        frame.assign(_indicator_value=values)
        .groupby([country_column, year_column], as_index=False)
        .agg(
            indicator_mean=("_indicator_value", "mean"),
            indicator_median=("_indicator_value", "median"),
            observation_count=("_indicator_value", "count"),
        )
        .sort_values([country_column, year_column])
    )
