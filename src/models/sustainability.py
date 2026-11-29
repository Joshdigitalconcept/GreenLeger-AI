"""Country-level sustainability assessment framework."""

from typing import Iterable

import pandas as pd


def normalize_indicators(frame: pd.DataFrame, columns: Iterable[str]) -> pd.DataFrame:
    """Min-max normalize available indicators only."""
    normalized = frame.copy()
    for column in columns:
        if column not in normalized:
            raise KeyError(f"Sustainability indicator missing: {column}")
        values = pd.to_numeric(normalized[column], errors="coerce")
        minimum = values.min()
        maximum = values.max()
        if pd.isna(minimum) or pd.isna(maximum) or maximum == minimum:
            normalized[f"{column}_normalized"] = float("nan")
        else:
            normalized[f"{column}_normalized"] = (values - minimum) / (maximum - minimum)
    return normalized
