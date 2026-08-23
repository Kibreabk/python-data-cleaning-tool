from __future__ import annotations

from pathlib import Path
from typing import BinaryIO

import pandas as pd


SUPPORTED_EXTENSIONS = {".csv", ".tsv", ".xlsx", ".xls"}


def read_table(source: str | Path | BinaryIO, filename: str | None = None, sheet_name: str | int = 0) -> pd.DataFrame:
    name = filename or getattr(source, "name", None) or str(source)
    suffix = Path(name).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported input format '{suffix}'. Use CSV, TSV, XLSX, or XLS.")

    if suffix in {".xlsx", ".xls"}:
        return pd.read_excel(source, sheet_name=sheet_name)
    if suffix == ".tsv":
        return pd.read_csv(source, sep="\t")

    try:
        return pd.read_csv(source, sep=None, engine="python", encoding="utf-8-sig")
    except UnicodeDecodeError:
        if hasattr(source, "seek"):
            source.seek(0)
        return pd.read_csv(source, sep=None, engine="python", encoding="latin-1")


def write_table(data: pd.DataFrame, destination: str | Path, sheet_name: str = "Clean Data") -> Path:
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    suffix = path.suffix.lower()
    if suffix == ".csv":
        data.to_csv(path, index=False)
    elif suffix == ".tsv":
        data.to_csv(path, sep="\t", index=False)
    elif suffix == ".xlsx":
        with pd.ExcelWriter(path, engine="openpyxl") as writer:
            data.to_excel(writer, sheet_name=sheet_name, index=False)
    else:
        raise ValueError("Output format must be CSV, TSV, or XLSX.")
    return path

