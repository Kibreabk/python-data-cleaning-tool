from __future__ import annotations

import re
import unicodedata
from typing import Any, Iterable

import numpy as np
import pandas as pd


def normalize_column_name(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode("ascii")
    text = text.strip().lower().replace("%", " pct ").replace("&", " and ")
    text = re.sub(r"[^a-z0-9]+", "_", text)
    text = re.sub(r"_+", "_", text).strip("_")
    if not text:
        text = "unnamed_column"
    if text[0].isdigit():
        text = f"col_{text}"
    return text


def normalize_column_names(columns: Iterable[Any]) -> tuple[list[str], dict[str, str]]:
    used: dict[str, int] = {}
    normalized: list[str] = []
    mapping: dict[str, str] = {}
    for original in columns:
        base = normalize_column_name(original)
        used[base] = used.get(base, 0) + 1
        clean = base if used[base] == 1 else f"{base}_{used[base]}"
        normalized.append(clean)
        mapping[str(original)] = clean
    return normalized, mapping


def parse_numeric_series(series: pd.Series, percent_as_fraction: bool = False) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce")
    text = series.astype("string").str.strip()
    negative_parentheses = text.str.match(r"^\(.*\)$", na=False)
    has_percent = text.str.contains("%", regex=False, na=False)
    text = text.str.replace(r"[,$€£¥]", "", regex=True)
    text = text.str.replace("%", "", regex=False)
    text = text.str.replace(r"^\((.*)\)$", r"\1", regex=True)
    numeric = pd.to_numeric(text, errors="coerce")
    numeric.loc[negative_parentheses] = -numeric.loc[negative_parentheses].abs()
    if percent_as_fraction:
        numeric.loc[has_percent] = numeric.loc[has_percent] / 100
    return numeric


def numeric_parse_ratio(series: pd.Series, missing_tokens: set[str]) -> float:
    if pd.api.types.is_numeric_dtype(series):
        return 1.0
    text = series.astype("string").str.strip()
    usable = text.notna() & ~text.str.casefold().isin(missing_tokens)
    if usable.sum() == 0:
        return 0.0
    return float(parse_numeric_series(text[usable]).notna().mean())


def sample_values(series: pd.Series, limit: int = 4) -> list[Any]:
    values = series.dropna().astype(str).drop_duplicates().head(limit).tolist()
    return values


def safe_json_value(value: Any) -> Any:
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return None if np.isnan(value) else float(value)
    if isinstance(value, (pd.Timestamp,)):
        return value.isoformat()
    if pd.isna(value):
        return None
    return value

