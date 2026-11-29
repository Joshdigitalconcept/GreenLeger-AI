"""Country-level sustainability comparisons."""

import pandas as pd


def compare_indicators(
    frame: pd.DataFrame,
    country_column: str,
    year_column: str,
    indicators: list[str],
) -> pd.DataFrame:
    """Summarize only indicators present in the supplied data."""
    required = {country_column, year_column}.union(indicators)
    missing = sorted(required.difference(frame.columns))
    if missing:
        raise KeyError(f"Missing required columns: {', '.join(missing)}")
    result = frame[[country_column, year_column, *indicators]].copy()
    for column in indicators:
        result[column] = pd.to_numeric(result[column], errors="coerce")
    return result.sort_values([country_column, year_column])
