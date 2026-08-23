from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .audit import audit_dataframe
from .config import load_config
from .models import Change, CleaningResult
from .utils import normalize_column_names, numeric_parse_ratio, parse_numeric_series, sample_values


def _record(
    changes: list[Change], action: str, column: str | None, affected: int, details: str,
    before: list[Any] | None = None, after: list[Any] | None = None,
) -> None:
    if affected <= 0:
        return
    changes.append(Change(
        step=len(changes) + 1,
        action=action,
        column=column,
        affected_rows=int(affected),
        details=details,
        examples_before=before or [],
        examples_after=after or [],
    ))


def _case_transform(series: pd.Series, mode: str | None) -> pd.Series:
    text = series.astype("string")
    if mode == "lower":
        return text.str.lower()
    if mode == "upper":
        return text.str.upper()
    if mode == "title":
        return text.str.title()
    return text


def clean_dataframe(data: pd.DataFrame, config: dict[str, Any] | str | None = None) -> CleaningResult:
    """Clean a copy of *data* according to a transparent configuration.

    The input dataframe is never modified. Potential outliers are flagged by default,
    not removed. Every applied transformation is returned in the change log.
    """
    cfg = load_config(config)
    settings = cfg["settings"]
    rules: dict[str, dict[str, Any]] = cfg.get("column_rules", {})
    before = audit_dataframe(data, cfg)
    frame = data.copy(deep=True)
    changes: list[Change] = []
    rejected_parts: list[pd.DataFrame] = []

    if settings.get("preserve_source_row", True):
        source_name = "__source_row__"
        suffix = 1
        while source_name in frame.columns:
            suffix += 1
            source_name = f"__source_row_{suffix}__"
        frame.insert(0, source_name, np.arange(2, len(frame) + 2))
        _record(changes, "add_lineage", source_name, len(frame), "Stored the original file row number for traceability.")
    else:
        source_name = None

    column_map = {str(column): str(column) for column in frame.columns}
    if settings.get("normalize_column_names", True):
        normalized, column_map = normalize_column_names(frame.columns)
        changed = sum(str(a) != b for a, b in zip(frame.columns, normalized))
        examples_before = [str(a) for a, b in zip(frame.columns, normalized) if str(a) != b][:4]
        examples_after = [b for a, b in zip(frame.columns, normalized) if str(a) != b][:4]
        frame.columns = normalized
        source_name = column_map.get(source_name, source_name) if source_name else None
        _record(changes, "normalize_column_names", None, changed, "Converted headers to unique snake_case names.", examples_before, examples_after)

    missing_tokens = {str(value).strip().casefold() for value in settings.get("missing_tokens", [])}
    if settings.get("standardize_missing_tokens", True):
        for column in frame.select_dtypes(include=["object", "string"]).columns:
            text = frame[column].astype("string")
            mask = text.notna() & text.str.strip().str.casefold().isin(missing_tokens)
            examples = sample_values(frame.loc[mask, column])
            frame.loc[mask, column] = pd.NA
            _record(changes, "standardize_missing", column, int(mask.sum()), "Converted configured missing-value tokens to null.", examples, ["<null>"])

    if settings.get("trim_whitespace", True):
        for column in frame.select_dtypes(include=["object", "string"]).columns:
            original = frame[column].astype("string")
            trimmed = original.str.strip()
            mask = original.notna() & (original != trimmed)
            before_examples = sample_values(original[mask])
            after_examples = sample_values(trimmed[mask])
            frame[column] = trimmed
            _record(changes, "trim_whitespace", column, int(mask.sum()), "Removed leading and trailing whitespace.", before_examples, after_examples)

    # Apply explicit column types and category rules.
    rows_to_drop = pd.Series(False, index=frame.index)
    rejection_reasons = pd.Series("", index=frame.index, dtype="string")

    for column, rule in rules.items():
        if column not in frame.columns:
            continue
        kind = str(rule.get("type", "")).lower()

        if kind == "string":
            original = frame[column].astype("string")
            transformed = _case_transform(original, rule.get("case"))
            mask = original.notna() & (original != transformed)
            frame[column] = transformed
            _record(changes, "standardize_case", column, int(mask.sum()), f"Applied {rule.get('case')} case.", sample_values(original[mask]), sample_values(transformed[mask]))

            mapping = rule.get("mapping") or {}
            if mapping:
                canonical_mapping = {str(key).strip().casefold(): value for key, value in mapping.items()}
                original = frame[column].astype("string")
                mapped = original.map(lambda value: canonical_mapping.get(str(value).strip().casefold(), value) if pd.notna(value) else value)
                mask = original.notna() & (original.astype("string") != mapped.astype("string"))
                frame[column] = mapped
                _record(changes, "map_categories", column, int(mask.sum()), "Mapped configured category variants to canonical values.", sample_values(original[mask]), sample_values(mapped[mask]))

        elif kind == "numeric":
            original = frame[column].copy()
            parsed = parse_numeric_series(original, bool(rule.get("percent_as_fraction", False)))
            changed = original.notna() & (original.astype(str) != parsed.astype(str))
            parse_failures = original.notna() & parsed.isna()
            frame[column] = parsed
            _record(changes, "parse_numeric", column, int(changed.sum()), "Removed formatting characters and converted values to numeric.", sample_values(original[changed]), sample_values(parsed[changed]))
            _record(changes, "numeric_parse_failure", column, int(parse_failures.sum()), "Unparseable numeric values were set to null.", sample_values(original[parse_failures]), ["<null>"])

        elif kind == "date":
            original = frame[column].copy()
            parsed = pd.to_datetime(original, errors="coerce", format=rule.get("format"))
            parse_failures = original.notna() & parsed.isna()
            frame[column] = parsed
            _record(changes, "parse_date", column, int((original.notna() & parsed.notna()).sum()), "Converted values to datetime.", sample_values(original), sample_values(parsed))
            _record(changes, "date_parse_failure", column, int(parse_failures.sum()), "Unparseable dates were set to null.", sample_values(original[parse_failures]), ["<null>"])

        elif kind == "boolean":
            true_values = {str(value).strip().casefold() for value in rule.get("true_values", ["true", "yes", "1", "y"])}
            false_values = {str(value).strip().casefold() for value in rule.get("false_values", ["false", "no", "0", "n"])}
            original = frame[column].astype("string")
            canonical = original.str.strip().str.casefold()
            parsed = pd.Series(pd.NA, index=frame.index, dtype="boolean")
            parsed.loc[canonical.isin(true_values)] = True
            parsed.loc[canonical.isin(false_values)] = False
            failures = original.notna() & parsed.isna()
            frame[column] = parsed
            _record(changes, "parse_boolean", column, int((original.notna() & parsed.notna()).sum()), "Converted configured boolean labels to True/False.")
            _record(changes, "boolean_parse_failure", column, int(failures.sum()), "Unrecognized boolean values were set to null.", sample_values(original[failures]), ["<null>"])

        if kind == "numeric":
            invalid = pd.Series(False, index=frame.index)
            if rule.get("min") is not None:
                invalid |= frame[column] < float(rule["min"])
            if rule.get("max") is not None:
                invalid |= frame[column] > float(rule["max"])
            invalid &= frame[column].notna()
            action = rule.get("invalid_action", "set_missing")
            invalid_examples = sample_values(frame.loc[invalid, column])
            if action == "clip" and invalid.any():
                frame[column] = frame[column].clip(lower=rule.get("min"), upper=rule.get("max"))
                _record(changes, "clip_range", column, int(invalid.sum()), "Clipped values to the configured valid range.", invalid_examples, sample_values(frame.loc[invalid, column]))
            elif action == "drop_row" and invalid.any():
                rows_to_drop |= invalid
                rejection_reasons.loc[invalid] = rejection_reasons.loc[invalid].fillna("") + f"{column}:out_of_range;"
                _record(changes, "reject_out_of_range", column, int(invalid.sum()), "Marked rows outside the configured range for rejection.", invalid_examples, [])
            elif action == "set_missing" and invalid.any():
                frame.loc[invalid, column] = np.nan
                _record(changes, "set_invalid_missing", column, int(invalid.sum()), "Replaced out-of-range values with null before imputation.", invalid_examples, ["<null>"])

        if rule.get("allowed_values"):
            allowed = {str(value).strip().casefold() for value in rule["allowed_values"]}
            canonical = frame[column].astype("string").str.strip().str.casefold()
            invalid = frame[column].notna() & ~canonical.isin(allowed)
            action = rule.get("invalid_action", "set_missing")
            if action == "drop_row" and invalid.any():
                rows_to_drop |= invalid
                rejection_reasons.loc[invalid] = rejection_reasons.loc[invalid].fillna("") + f"{column}:invalid_category;"
            elif invalid.any():
                before_examples = sample_values(frame.loc[invalid, column])
                frame.loc[invalid, column] = pd.NA
                _record(changes, "set_invalid_category_missing", column, int(invalid.sum()), "Replaced categories outside the allowed list with null.", before_examples, ["<null>"])

        if rule.get("regex"):
            valid = frame[column].astype("string").str.match(rule["regex"], na=False)
            invalid = frame[column].notna() & ~valid
            action = rule.get("invalid_action", "set_missing")
            if action == "drop_row" and invalid.any():
                rows_to_drop |= invalid
                rejection_reasons.loc[invalid] = rejection_reasons.loc[invalid].fillna("") + f"{column}:pattern;"
            elif invalid.any():
                before_examples = sample_values(frame.loc[invalid, column])
                frame.loc[invalid, column] = pd.NA
                _record(changes, "set_pattern_failure_missing", column, int(invalid.sum()), "Replaced pattern violations with null.", before_examples, ["<null>"])

    # Conservative type inference for unconfigured numeric-like columns.
    if settings.get("infer_numeric_columns", True):
        threshold = float(settings.get("numeric_inference_threshold", 0.85))
        for column in frame.select_dtypes(include=["object", "string"]).columns:
            if column in rules or column == source_name:
                continue
            ratio = numeric_parse_ratio(frame[column], missing_tokens)
            if ratio >= threshold:
                original = frame[column].copy()
                parsed = parse_numeric_series(original)
                frame[column] = parsed
                _record(changes, "infer_numeric", column, int(parsed.notna().sum()), f"Converted numeric-like text because {ratio:.0%} of values parsed successfully.", sample_values(original), sample_values(parsed))

    if rows_to_drop.any():
        rejected = frame.loc[rows_to_drop].copy()
        rejected.insert(0, "__rejection_reason__", rejection_reasons.loc[rows_to_drop].values)
        rejected_parts.append(rejected)
        frame = frame.loc[~rows_to_drop].copy()

    # Missing-value treatments are applied after type and validity checks.
    for column, rule in rules.items():
        if column not in frame.columns:
            continue
        strategy = rule.get("impute", "keep")
        missing = frame[column].isna()
        if not missing.any() or strategy in {None, "keep"}:
            continue
        fill_value: Any
        if strategy == "median":
            fill_value = pd.to_numeric(frame[column], errors="coerce").median()
        elif strategy == "mean":
            fill_value = pd.to_numeric(frame[column], errors="coerce").mean()
        elif strategy == "mode":
            mode = frame[column].mode(dropna=True)
            fill_value = mode.iloc[0] if not mode.empty else rule.get("fill_value", "Unknown")
        elif strategy == "constant":
            fill_value = rule.get("fill_value")
        elif strategy == "drop_row":
            rejected = frame.loc[missing].copy()
            rejected.insert(0, "__rejection_reason__", f"{column}:missing_required;")
            rejected_parts.append(rejected)
            frame = frame.loc[~missing].copy()
            _record(changes, "reject_missing", column, int(missing.sum()), "Rejected rows missing a required value.")
            continue
        else:
            raise ValueError(f"Unsupported imputation strategy '{strategy}' for column '{column}'.")
        frame.loc[missing, column] = fill_value
        _record(changes, f"impute_{strategy}", column, int(missing.sum()), f"Filled missing values with {fill_value!r}.", ["<null>"], [fill_value])

    # Duplicate removal excludes the lineage column so it does not hide source replays.
    comparison_columns = [column for column in frame.columns if column != source_name]
    if settings.get("drop_exact_duplicates", True) and comparison_columns:
        duplicate_mask = frame.duplicated(comparison_columns, keep=settings.get("duplicate_keep", "first"))
        if duplicate_mask.any():
            rejected = frame.loc[duplicate_mask].copy()
            rejected.insert(0, "__rejection_reason__", "exact_duplicate;")
            rejected_parts.append(rejected)
            frame = frame.loc[~duplicate_mask].copy()
            _record(changes, "drop_exact_duplicates", None, int(duplicate_mask.sum()), "Removed exact duplicate records while preserving the first occurrence.")

    duplicate_keys = [key for key in settings.get("duplicate_keys", []) if key in frame.columns]
    if settings.get("drop_duplicate_keys", False) and duplicate_keys:
        duplicate_mask = frame.duplicated(duplicate_keys, keep=settings.get("duplicate_keep", "first"))
        if duplicate_mask.any():
            rejected = frame.loc[duplicate_mask].copy()
            rejected.insert(0, "__rejection_reason__", "duplicate_key;")
            rejected_parts.append(rejected)
            frame = frame.loc[~duplicate_mask].copy()
            _record(changes, "drop_duplicate_keys", ", ".join(duplicate_keys), int(duplicate_mask.sum()), "Removed repeated business keys according to the configured keep rule.")

    outlier_cfg = cfg.get("outliers", {})
    if outlier_cfg.get("method") == "iqr":
        factor = float(outlier_cfg.get("factor", 1.5))
        columns = outlier_cfg.get("columns") or [column for column in frame.select_dtypes(include=[np.number]).columns if column != source_name]
        for column in columns:
            if column not in frame.columns or not pd.api.types.is_numeric_dtype(frame[column]):
                continue
            values = frame[column]
            if values.notna().sum() < 8:
                continue
            q1, q3 = values.quantile([0.25, 0.75])
            iqr = q3 - q1
            if iqr <= 0:
                continue
            lower, upper = q1 - factor * iqr, q3 + factor * iqr
            mask = values.notna() & ((values < lower) | (values > upper))
            if not mask.any():
                continue
            action = outlier_cfg.get("action", "flag")
            if action == "winsorize":
                before_examples = sample_values(frame.loc[mask, column])
                frame[column] = frame[column].clip(lower=lower, upper=upper)
                _record(changes, "winsorize_outliers", column, int(mask.sum()), f"Clipped values to IQR bounds [{lower:.4g}, {upper:.4g}].", before_examples, sample_values(frame.loc[mask, column]))
            elif action == "flag":
                flag_column = f"{column}_outlier"
                frame[flag_column] = mask.astype(bool)
                _record(changes, "flag_outliers", column, int(mask.sum()), f"Added '{flag_column}' using {factor:g}x IQR bounds; values were not removed.", sample_values(frame.loc[mask, column]), [])

    frame = frame.reset_index(drop=True)
    rejected_rows = pd.concat(rejected_parts, ignore_index=True, sort=False) if rejected_parts else pd.DataFrame()
    after = audit_dataframe(frame, cfg)
    return CleaningResult(
        data=frame,
        audit_before=before,
        audit_after=after,
        changes=changes,
        rejected_rows=rejected_rows,
        column_name_map=column_map,
    )
