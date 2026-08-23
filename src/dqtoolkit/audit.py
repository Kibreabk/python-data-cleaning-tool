from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd

from .config import load_config
from .models import AuditResult, Issue
from .utils import (
    normalize_column_names,
    numeric_parse_ratio,
    parse_numeric_series,
    sample_values,
)


def _standardized_for_audit(data: pd.DataFrame, config: dict[str, Any]) -> tuple[pd.DataFrame, dict[str, str], list[Issue]]:
    frame = data.copy(deep=True)
    issues: list[Issue] = []
    mapping: dict[str, str] = {str(column): str(column) for column in frame.columns}
    if config["settings"].get("normalize_column_names", True):
        normalized, mapping = normalize_column_names(frame.columns)
        changed = sum(str(a) != b for a, b in zip(frame.columns, normalized))
        if changed:
            examples = [f"{a} -> {b}" for a, b in list(mapping.items())[:4] if a != b]
            issues.append(Issue(
                code="nonstandard_column_names", severity="medium", column=None,
                message="Column names contain spaces, punctuation, case differences, or collisions.",
                count=changed, examples=examples,
            ))
        frame.columns = normalized
    return frame, mapping, issues


def audit_dataframe(data: pd.DataFrame, config: dict[str, Any] | str | None = None) -> AuditResult:
    cfg = load_config(config)
    frame, _, issues = _standardized_for_audit(data, cfg)
    settings = cfg["settings"]
    missing_tokens = {str(value).strip().casefold() for value in settings.get("missing_tokens", [])}
    rules = cfg.get("column_rules", {})
    profiles: list[dict[str, Any]] = []

    duplicate_rows = int(frame.duplicated(keep=False).sum())
    duplicate_excess = int(frame.duplicated(keep=settings.get("duplicate_keep", "first")).sum())
    if duplicate_excess:
        issues.append(Issue(
            code="exact_duplicates", severity="high", column=None,
            message="Exact duplicate rows can inflate totals and bias analysis.",
            count=duplicate_excess,
        ))

    duplicate_keys = [key for key in settings.get("duplicate_keys", []) if key in frame.columns]
    if duplicate_keys:
        key_duplicates = int(frame.duplicated(duplicate_keys, keep=False).sum())
        key_excess = int(frame.duplicated(duplicate_keys, keep=settings.get("duplicate_keep", "first")).sum())
        if key_excess:
            issues.append(Issue(
                code="duplicate_keys", severity="high", column=", ".join(duplicate_keys),
                message=f"Duplicate business keys detected: {', '.join(duplicate_keys)}.",
                count=key_excess,
                examples=frame.loc[frame.duplicated(duplicate_keys, keep=False), duplicate_keys].astype(str).head(4).agg(" | ".join, axis=1).tolist(),
            ))

    invalid_total = 0
    consistency_total = 0
    missing_total = 0
    outlier_total = 0

    for column in frame.columns:
        series = frame[column]
        rule = rules.get(column, {}) or {}
        missing_like = series.isna()
        if pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series):
            text = series.astype("string")
            missing_like = missing_like | text.str.strip().str.casefold().isin(missing_tokens)
        missing_count = int(missing_like.sum())
        missing_total += missing_count

        if missing_count:
            severity = "high" if rule.get("required") else "medium"
            issues.append(Issue(
                code="missing_values", severity=severity, column=column,
                message="Missing or missing-like values detected.", count=missing_count,
                examples=sample_values(series[missing_like]),
            ))

        parse_ratio = None
        whitespace_count = 0
        case_variant_count = 0
        is_boolean = pd.api.types.is_bool_dtype(series)
        inferred_type = "boolean" if is_boolean else ("numeric" if pd.api.types.is_numeric_dtype(series) else "text")

        if pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series):
            text = series.astype("string")
            whitespace_mask = text.notna() & (text != text.str.strip())
            whitespace_count = int(whitespace_mask.sum())
            if whitespace_count:
                consistency_total += whitespace_count
                issues.append(Issue(
                    code="whitespace", severity="low", column=column,
                    message="Leading or trailing whitespace detected.", count=whitespace_count,
                    examples=sample_values(text[whitespace_mask]),
                ))

            canonical = text.dropna().str.strip().str.casefold()
            variants = pd.DataFrame({"original": text.dropna().str.strip(), "canonical": canonical}).drop_duplicates()
            variant_groups = variants.groupby("canonical")["original"].nunique()
            variant_keys = set(variant_groups[variant_groups > 1].index)
            if variant_keys:
                case_variant_count = int(canonical.isin(variant_keys).sum())
                consistency_total += case_variant_count
                issues.append(Issue(
                    code="case_variants", severity="low", column=column,
                    message="Values differ only by capitalization.", count=case_variant_count,
                    examples=variants[variants["canonical"].isin(variant_keys)]["original"].head(4).tolist(),
                ))

            parse_ratio = numeric_parse_ratio(series, missing_tokens)
            if parse_ratio >= settings.get("numeric_inference_threshold", 0.85) and rule.get("type") not in {"string", "date", "boolean"}:
                inferred_type = "numeric-like text"
                consistency_total += int((~missing_like).sum())
                issues.append(Issue(
                    code="numeric_stored_as_text", severity="medium", column=column,
                    message=f"{parse_ratio:.0%} of non-missing values can be parsed as numbers.",
                    count=int((~missing_like).sum()), examples=sample_values(series[~missing_like]),
                ))

        numeric_for_checks = None
        if rule.get("type") == "numeric" or (pd.api.types.is_numeric_dtype(series) and not is_boolean):
            numeric_for_checks = parse_numeric_series(series, bool(rule.get("percent_as_fraction", False)))
            inferred_type = "numeric"
            parse_failures = (~missing_like) & numeric_for_checks.isna()
            if parse_failures.any():
                count = int(parse_failures.sum())
                invalid_total += count
                issues.append(Issue(
                    code="numeric_parse_failure", severity="high", column=column,
                    message="Values expected to be numeric could not be parsed.", count=count,
                    examples=sample_values(series[parse_failures]),
                ))

            invalid_range = pd.Series(False, index=series.index)
            if rule.get("min") is not None:
                invalid_range |= numeric_for_checks < float(rule["min"])
            if rule.get("max") is not None:
                invalid_range |= numeric_for_checks > float(rule["max"])
            invalid_range &= numeric_for_checks.notna()
            if invalid_range.any():
                count = int(invalid_range.sum())
                invalid_total += count
                issues.append(Issue(
                    code="out_of_range", severity="high", column=column,
                    message=f"Values fall outside the configured range [{rule.get('min', '-inf')}, {rule.get('max', 'inf')}].",
                    count=count, examples=sample_values(series[invalid_range]),
                ))

        if rule.get("allowed_values"):
            allowed = {str(value).strip().casefold() for value in rule["allowed_values"]}
            mapping = {str(key).strip().casefold(): str(value).strip().casefold() for key, value in (rule.get("mapping") or {}).items()}
            canonical = series.astype("string").str.strip().str.casefold().map(lambda value: mapping.get(value, value) if pd.notna(value) else value)
            invalid = ~missing_like & ~canonical.isin(allowed)
            if invalid.any():
                count = int(invalid.sum())
                invalid_total += count
                issues.append(Issue(
                    code="invalid_category", severity="high", column=column,
                    message="Values are not included in the configured allowed categories.", count=count,
                    examples=sample_values(series[invalid]),
                ))

        if rule.get("regex"):
            text = series.astype("string")
            valid = text.str.match(re.compile(rule["regex"]), na=False)
            invalid = ~missing_like & ~valid
            if invalid.any():
                count = int(invalid.sum())
                invalid_total += count
                issues.append(Issue(
                    code="regex_mismatch", severity="high", column=column,
                    message="Values do not match the configured pattern.", count=count,
                    examples=sample_values(series[invalid]),
                ))

        if rule.get("unique"):
            duplicate_count = int(series[~missing_like].duplicated(keep=False).sum())
            if duplicate_count:
                invalid_total += duplicate_count
                issues.append(Issue(
                    code="non_unique_values", severity="high", column=column,
                    message="Column is configured as unique but repeated values were found.", count=duplicate_count,
                    examples=sample_values(series[series.duplicated(keep=False)]),
                ))

        if numeric_for_checks is None and pd.api.types.is_numeric_dtype(series) and not is_boolean:
            numeric_for_checks = pd.to_numeric(series, errors="coerce")
        outlier_count = 0
        if numeric_for_checks is not None and numeric_for_checks.notna().sum() >= 8:
            q1, q3 = numeric_for_checks.quantile([0.25, 0.75])
            iqr = q3 - q1
            factor = float(cfg.get("outliers", {}).get("factor", 1.5))
            if iqr > 0:
                outlier_mask = (numeric_for_checks < q1 - factor * iqr) | (numeric_for_checks > q3 + factor * iqr)
                outlier_count = int(outlier_mask.sum())
                outlier_total += outlier_count
                if outlier_count:
                    issues.append(Issue(
                        code="potential_outliers", severity="info", column=column,
                        message=f"Potential outliers flagged with the {factor:g}x IQR rule; no automatic removal is implied.",
                        count=outlier_count, examples=sample_values(series[outlier_mask]),
                    ))

        profiles.append({
            "column": column,
            "source_dtype": str(series.dtype),
            "inferred_type": inferred_type,
            "rows": len(series),
            "missing": missing_count,
            "missing_pct": round(missing_count / max(len(series), 1), 6),
            "unique": int(series.nunique(dropna=True)),
            "whitespace_issues": whitespace_count,
            "case_variant_rows": case_variant_count,
            "numeric_parse_ratio": None if parse_ratio is None else round(parse_ratio, 4),
            "potential_outliers": outlier_count,
            "sample_values": sample_values(series),
        })

    cells = max(frame.shape[0] * max(frame.shape[1], 1), 1)
    completeness = max(0.0, 1 - missing_total / cells)
    uniqueness = max(0.0, 1 - duplicate_excess / max(len(frame), 1))
    validity = max(0.0, 1 - invalid_total / cells)
    consistency = max(0.0, 1 - consistency_total / cells)
    quality_score = round(100 * (0.35 * completeness + 0.20 * uniqueness + 0.30 * validity + 0.15 * consistency), 1)

    severity_order = {"high": 0, "medium": 1, "low": 2, "info": 3}
    issues.sort(key=lambda issue: (severity_order.get(issue.severity, 9), -issue.count, issue.column or ""))
    summary = {
        "missing_cells": missing_total,
        "exact_duplicate_rows": duplicate_excess,
        "duplicate_rows_including_originals": duplicate_rows,
        "invalid_cells": invalid_total,
        "consistency_issues": consistency_total,
        "potential_outliers": outlier_total,
        "issue_count": len(issues),
        "high_severity_issues": sum(issue.severity == "high" for issue in issues),
        "completeness_score": round(completeness * 100, 1),
        "uniqueness_score": round(uniqueness * 100, 1),
        "validity_score": round(validity * 100, 1),
        "consistency_score": round(consistency * 100, 1),
    }
    return AuditResult(
        rows=int(frame.shape[0]), columns=int(frame.shape[1]), quality_score=quality_score,
        summary=summary, column_profiles=profiles, issues=issues,
    )
