"""Dataset preparation entry points."""

from pathlib import Path

import pandas as pd

from src.data.load_data import profile_dataset


def save_processed(
    frame: pd.DataFrame,
    output_path: str | Path,
    source_name: str,
) -> Path:
    """Save cleaned data and prevent overwriting the raw source."""
    output = Path(output_path)
    if "raw" in output.parts:
        raise ValueError("Processed output must not be written under data/raw")
    output.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output, index=False)
    profile = profile_dataset(frame)
    print(f"Saved {source_name}: {output} ({profile['rows']} rows)")
    return output
