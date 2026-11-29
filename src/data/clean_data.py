"""Reusable structural data cleaning operations."""

from typing import Iterable

import pandas as pd


def standardize_country_codes(frame: pd.DataFrame, column: str = "country_code") -> pd.DataFrame:
    """Standardize country codes when the source column exists."""
    if column not in frame:
        raise KeyError(f"Required country code column missing: {column}")
    cleaned = frame.copy()
    cleaned[column] = (
        cleaned[column].astype("string").str.strip().str.upper()
    )
    return cleaned


def validate_required_columns(
    frame: pd.DataFrame,
    required: Iterable[str],
) -> None:
    """Raise an informative error if required source fields are absent."""
    missing = sorted(set(required).difference(frame.columns))
    if missing:
        raise KeyError(f"Missing required columns: {', '.join(missing)}")
