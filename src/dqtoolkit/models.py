from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

import pandas as pd


@dataclass
class Issue:
    code: str
    severity: str
    message: str
    count: int
    column: str | None = None
    examples: list[Any] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Change:
    step: int
    action: str
    column: str | None
    affected_rows: int
    details: str
    examples_before: list[Any] = field(default_factory=list)
    examples_after: list[Any] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AuditResult:
    rows: int
    columns: int
    quality_score: float
    summary: dict[str, Any]
    column_profiles: list[dict[str, Any]]
    issues: list[Issue]

    def to_dict(self) -> dict[str, Any]:
        return {
            "rows": self.rows,
            "columns": self.columns,
            "quality_score": self.quality_score,
            "summary": self.summary,
            "column_profiles": self.column_profiles,
            "issues": [issue.to_dict() for issue in self.issues],
        }


@dataclass
class CleaningResult:
    data: pd.DataFrame
    audit_before: AuditResult
    audit_after: AuditResult
    changes: list[Change]
    rejected_rows: pd.DataFrame
    column_name_map: dict[str, str]

    @property
    def change_log(self) -> pd.DataFrame:
        return pd.DataFrame([change.to_dict() for change in self.changes])

