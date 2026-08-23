from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

import pandas as pd

from .models import AuditResult, CleaningResult
from .utils import safe_json_value


def audit_json(audit: AuditResult) -> str:
    return json.dumps(audit.to_dict(), indent=2, default=safe_json_value)


def _table(headers: list[str], rows: list[list[Any]], classes: str = "") -> str:
    head = "".join(f"<th>{html.escape(str(value))}</th>" for value in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(value))}</td>" for value in row) + "</tr>"
        for row in rows
    )
    return f'<div class="table-wrap"><table class="{classes}"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def _severity_badge(severity: str) -> str:
    return f'<span class="badge {html.escape(severity)}">{html.escape(severity.upper())}</span>'


def build_html_report(result: CleaningResult, title: str = "Data Quality & Cleaning Report") -> str:
    before = result.audit_before
    after = result.audit_after
    score_delta = after.quality_score - before.quality_score

    issue_rows = []
    for issue in before.issues:
        examples = ", ".join(map(str, issue.examples)) or "-"
        issue_rows.append([
            issue.severity.upper(), issue.code.replace("_", " ").title(), issue.column or "Dataset",
            f"{issue.count:,}", issue.message, examples,
        ])

    change_rows = []
    for change in result.changes:
        change_rows.append([
            change.step, change.action.replace("_", " ").title(), change.column or "Dataset",
            f"{change.affected_rows:,}", change.details,
        ])

    profile_rows = []
    for profile in after.column_profiles:
        profile_rows.append([
            profile["column"], profile["source_dtype"], profile["inferred_type"],
            f"{profile['missing']:,}", f"{profile['missing_pct']:.1%}", f"{profile['unique']:,}",
            f"{profile['potential_outliers']:,}", ", ".join(profile["sample_values"]),
        ])

    before_sample = result.data.head(8)
    sample_rows = before_sample.astype("string").fillna("<null>").values.tolist()
    score_color = "#118C7E" if score_delta >= 0 else "#D95D5D"
    issue_count = before.summary.get("issue_count", len(before.issues))
    resolved = max(0, issue_count - after.summary.get("issue_count", len(after.issues)))

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  <style>
    :root{{--navy:#0b132b;--slate:#334155;--muted:#64748b;--teal:#118c7e;--blue:#2e86ab;--orange:#f4a261;--red:#d95d5d;--line:#dce4ec;--bg:#f4f7fa;}}
    *{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--slate);font-family:Inter,Segoe UI,Arial,sans-serif;line-height:1.5}}
    .hero{{background:var(--navy);color:white;padding:32px 5vw 30px;border-top:8px solid var(--teal)}}
    .hero .eyebrow{{color:#52d4c3;font-size:12px;font-weight:800;letter-spacing:.12em;text-transform:uppercase}}
    .hero h1{{margin:8px 0 6px;font-size:34px;line-height:1.15}} .hero p{{margin:0;color:#cbd5e1;max-width:900px}}
    main{{max-width:1220px;margin:auto;padding:26px 28px 50px}}
    .cards{{display:grid;grid-template-columns:repeat(4,minmax(180px,1fr));gap:14px;margin-top:-42px}}
    .card{{background:white;border:1px solid var(--line);border-radius:12px;padding:17px 18px;box-shadow:0 8px 24px rgba(15,23,42,.08)}}
    .card .label{{font-size:11px;color:var(--muted);font-weight:800;letter-spacing:.06em;text-transform:uppercase}}
    .card .value{{font-size:29px;line-height:1.1;font-weight:800;color:var(--navy);margin:6px 0 3px}} .card .note{{font-size:12px;color:var(--muted)}}
    section{{background:white;border:1px solid var(--line);border-radius:12px;padding:22px;margin-top:18px}}
    h2{{color:var(--navy);font-size:21px;margin:0 0 12px}} h3{{color:var(--navy)}}
    .score-row{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}
    .score-box{{padding:18px;border-radius:10px;background:#eef8f6;border-left:5px solid var(--teal)}}
    .score-box strong{{display:block;font-size:34px;color:var(--navy)}}
    .bar{{height:10px;background:#e6edf3;border-radius:99px;overflow:hidden;margin-top:10px}} .bar span{{display:block;height:100%;background:var(--teal)}}
    .table-wrap{{overflow-x:auto}} table{{width:100%;border-collapse:collapse;font-size:12.5px}} th{{background:var(--navy);color:white;text-align:left;padding:10px;white-space:nowrap}}
    td{{padding:9px 10px;border-bottom:1px solid var(--line);vertical-align:top}} tbody tr:nth-child(even){{background:#f8fafc}}
    .badge{{display:inline-block;border-radius:99px;padding:3px 8px;font-weight:800;font-size:10px}} .high{{background:#fde8e8;color:#a82929}} .medium{{background:#fff0df;color:#9b4f00}} .low{{background:#e8f4fb;color:#185c7b}} .info{{background:#e9f7f3;color:#12695e}}
    .callout{{background:#fff7ed;border-left:5px solid var(--orange);padding:13px 15px;border-radius:8px;margin-top:15px}}
    footer{{color:var(--muted);text-align:center;font-size:12px;padding:22px}}
    @media(max-width:850px){{.cards{{grid-template-columns:1fr 1fr;margin-top:15px}}.score-row{{grid-template-columns:1fr}}}}
  </style>
</head>
<body>
  <header class="hero">
    <div class="eyebrow">Automated quality assurance</div>
    <h1>{html.escape(title)}</h1>
    <p>Non-destructive audit, rule-based cleaning, transformation lineage, and before/after quality measurement.</p>
  </header>
  <main>
    <div class="cards">
      <div class="card"><div class="label">Rows received</div><div class="value">{before.rows:,}</div><div class="note">{before.columns} source columns</div></div>
      <div class="card"><div class="label">Quality before</div><div class="value">{before.quality_score:.1f}</div><div class="note">Weighted score out of 100</div></div>
      <div class="card"><div class="label">Quality after</div><div class="value">{after.quality_score:.1f}</div><div class="note" style="color:{score_color}">{score_delta:+.1f} point change</div></div>
      <div class="card"><div class="label">Transformations</div><div class="value">{len(result.changes)}</div><div class="note">{resolved} issue types resolved</div></div>
    </div>

    <section>
      <h2>Quality scorecard</h2>
      <div class="score-row">
        <div class="score-box"><span>Before cleaning</span><strong>{before.quality_score:.1f}</strong><div class="bar"><span style="width:{before.quality_score}%"></span></div></div>
        <div class="score-box"><span>After cleaning</span><strong>{after.quality_score:.1f}</strong><div class="bar"><span style="width:{after.quality_score}%"></span></div></div>
      </div>
      <div class="callout">Potential outliers are flagged by default rather than silently deleted. The source file is never overwritten.</div>
    </section>

    <section><h2>Issues detected before cleaning</h2>{_table(['Severity','Issue','Column','Rows','Why it matters','Examples'], issue_rows)}</section>
    <section><h2>Transformation log</h2>{_table(['Step','Action','Column','Rows','Details'], change_rows)}</section>
    <section><h2>Cleaned-data preview</h2>{_table(list(before_sample.columns), sample_rows)}</section>
    <section><h2>Column profiles after cleaning</h2>{_table(['Column','Stored type','Inferred type','Missing','Missing %','Unique','Outliers','Examples'], profile_rows)}</section>
  </main>
  <footer>Generated by the Data Quality Automation Toolkit. Review flagged issues and domain rules before operational use.</footer>
</body>
</html>"""


def write_report(result: CleaningResult, destination: str | Path, title: str = "Data Quality & Cleaning Report") -> Path:
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(build_html_report(result, title=title), encoding="utf-8")
    return path

