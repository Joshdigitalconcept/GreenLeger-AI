"""Dataset discovery and safe CSV loading helpers."""

from pathlib import Path
from typing import Iterable

import pandas as pd


def discover_datasets(raw_dir: str | Path = "data/raw") -> list[Path]:
    """Return supported source files without reading or modifying them."""
    root = Path(raw_dir)
    if not root.exists():
        return []
    supported = {".csv", ".xlsx", ".xls", ".json", ".parquet"}
    return sorted(
        path for path in root.rglob("*")
        if path.is_file() and path.suffix.lower() in supported
    )


def load_csv(path: str | Path) -> pd.DataFrame:
    """Load one CSV and reject an empty source."""
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"Dataset not found: {source}")
    frame = pd.read_csv(source)
    if frame.empty:
        raise ValueError(f"Dataset is empty: {source}")
    return frame


def profile_dataset(frame: pd.DataFrame) -> dict:
    """Return basic validation and missing-value information."""
    duplicate_count = int(frame.duplicated().sum())
    missing = frame.isna().sum()
    return {
        "rows": int(len(frame)),
        "columns": int(len(frame.columns)),
        "duplicate_rows": duplicate_count,
        "missing_values": {
            str(column): int(count)
            for column, count in missing.items()
            if count > 0
        },
        "dtypes": {str(column): str(dtype) for column, dtype in frame.dtypes.items()},
    }
