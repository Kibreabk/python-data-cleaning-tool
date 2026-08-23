from __future__ import annotations

import argparse
import json
from pathlib import Path

from .audit import audit_dataframe
from .cleaner import clean_dataframe
from .config import load_config
from .io import read_table, write_table
from .report import audit_json, write_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dqtool",
        description="Audit and clean CSV or Excel data without overwriting the source.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    audit_parser = subparsers.add_parser("audit", help="Profile data and write an audit JSON file.")
    audit_parser.add_argument("input", help="Input CSV, TSV, XLSX, or XLS file")
    audit_parser.add_argument("--config", help="Optional YAML cleaning rules")
    audit_parser.add_argument("--output", default="audit_summary.json", help="Output JSON path")
    audit_parser.add_argument("--sheet", default=0, help="Excel sheet name or zero-based index")

    clean_parser = subparsers.add_parser("clean", help="Clean data and produce an audit package.")
    clean_parser.add_argument("input", help="Input CSV, TSV, XLSX, or XLS file")
    clean_parser.add_argument("--config", help="Optional YAML cleaning rules")
    clean_parser.add_argument("--output-dir", default="cleaning_output", help="Directory for cleaned data and reports")
    clean_parser.add_argument("--format", choices=["csv", "xlsx"], default="csv", help="Cleaned-data output format")
    clean_parser.add_argument("--sheet", default=0, help="Excel sheet name or zero-based index")
    return parser


def _sheet_value(value: str | int) -> str | int:
    if isinstance(value, int):
        return value
    return int(value) if str(value).isdigit() else value


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config = load_config(args.config)
    frame = read_table(args.input, sheet_name=_sheet_value(args.sheet))

    if args.command == "audit":
        audit = audit_dataframe(frame, config)
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(audit_json(audit), encoding="utf-8")
        print(f"Audit complete: {audit.rows:,} rows, quality score {audit.quality_score:.1f}/100")
        print(f"Saved {output}")
        return 0

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    result = clean_dataframe(frame, config)
    cleaned_path = write_table(result.data, output_dir / f"cleaned_data.{args.format}")
    (output_dir / "audit_before.json").write_text(audit_json(result.audit_before), encoding="utf-8")
    (output_dir / "audit_after.json").write_text(audit_json(result.audit_after), encoding="utf-8")
    result.change_log.to_csv(output_dir / "change_log.csv", index=False)
    if not result.rejected_rows.empty:
        result.rejected_rows.to_csv(output_dir / "rejected_rows.csv", index=False)
    report_path = write_report(result, output_dir / "data_quality_report.html")
    summary = {
        "rows_before": result.audit_before.rows,
        "rows_after": len(result.data),
        "quality_before": result.audit_before.quality_score,
        "quality_after": result.audit_after.quality_score,
        "transformations": len(result.changes),
        "rejected_rows": len(result.rejected_rows),
    }
    (output_dir / "run_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Cleaning complete: {summary['rows_before']:,} -> {summary['rows_after']:,} rows")
    print(f"Quality score: {summary['quality_before']:.1f} -> {summary['quality_after']:.1f}")
    print(f"Saved {cleaned_path}")
    print(f"Saved {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

