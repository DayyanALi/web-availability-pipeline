from __future__ import annotations

from pathlib import Path

import pandas as pd


def summarize_by_depth(results_file: Path) -> pd.DataFrame:
    frame = pd.read_csv(results_file)
    if not {"status", "depth"}.issubset(frame.columns):
        raise ValueError("Expected status and depth columns.")
    status = pd.to_numeric(frame["status"], errors="coerce")
    frame["is_down"] = status.ge(400) | status.isna()
    summary = frame.groupby("depth", as_index=False).agg(total_links=("url", "size"), down_links=("is_down", "sum"))
    summary["down_links_percent"] = (summary["down_links"] / summary["total_links"] * 100).round(2)
    return summary


def write_summary(results_file: Path, output_file: Path | None = None) -> Path:
    destination = output_file or results_file.with_name("depth_summary.csv")
    summarize_by_depth(results_file).to_csv(destination, index=False)
    return destination