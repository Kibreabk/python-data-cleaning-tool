from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any, Mapping

import yaml


DEFAULT_CONFIG: dict[str, Any] = {
    "version": 1,
    "settings": {
        "normalize_column_names": True,
        "standardize_missing_tokens": True,
        "missing_tokens": ["", "na", "n/a", "null", "none", "missing", "?", "-", "--"],
        "trim_whitespace": True,
        "infer_numeric_columns": True,
        "numeric_inference_threshold": 0.85,
        "drop_exact_duplicates": True,
        "duplicate_keep": "first",
        "duplicate_keys": [],
        "drop_duplicate_keys": False,
        "preserve_source_row": True,
    },
    "column_rules": {},
    "outliers": {
        "method": "iqr",
        "factor": 1.5,
        "action": "flag",
        "columns": [],
    },
}


def deep_merge(base: dict[str, Any], override: Mapping[str, Any]) -> dict[str, Any]:
    result = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, Mapping) and isinstance(result.get(key), Mapping):
            result[key] = deep_merge(dict(result[key]), value)
        else:
            result[key] = deepcopy(value)
    return result


def load_config(source: str | Path | Mapping[str, Any] | None = None) -> dict[str, Any]:
    if source is None:
        return deepcopy(DEFAULT_CONFIG)
    if isinstance(source, Mapping):
        return deep_merge(DEFAULT_CONFIG, source)

    if isinstance(source, Path):
        if not source.exists():
            raise FileNotFoundError(f"Configuration file not found: {source}")
        loaded = yaml.safe_load(source.read_text(encoding="utf-8")) or {}
    else:
        # Accept either a filesystem path (CLI/API) or YAML text (web upload).
        try:
            path = Path(source)
            is_file = "\n" not in source and path.exists()
        except OSError:
            is_file = False
        if is_file:
            loaded = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        elif "\n" in source or ":" in source:
            loaded = yaml.safe_load(source) or {}
        else:
            raise FileNotFoundError(f"Configuration file not found: {source}")
    if not isinstance(loaded, Mapping):
        raise ValueError("Configuration root must be a mapping.")
    config = deep_merge(DEFAULT_CONFIG, loaded)
    if config.get("version") != 1:
        raise ValueError("Only configuration version 1 is supported.")
    return config
