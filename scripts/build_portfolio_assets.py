#!/usr/bin/env python3
"""Build reproducible portfolio graphics from the saved demonstration outputs."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs" / "demo"
ASSETS = ROOT / "assets"

NAVY = "#0B132B"
SLATE = "#334155"
MUTED = "#64748B"
TEAL = "#118C7E"
BLUE = "#2E86AB"
ORANGE = "#F4A261"
RED = "#D95D5D"
PALE = "#F4F7FA"
LINE = "#DCE4EC"


def card(ax, x: float, y: float, w: float, h: float, label: str, value: str, note: str, color: str = TEAL) -> None:
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.012,rounding_size=0.02", fc="white", ec=LINE, lw=1.1))
    ax.text(x + 0.025, y + h - 0.042, label.upper(), fontsize=9, color=MUTED, fontweight="bold", va="top")
    ax.text(x + 0.025, y + h * 0.50, value, fontsize=25, color=NAVY, fontweight="bold", va="center")
    ax.text(x + 0.025, y + 0.035, note, fontsize=8.7, color=color, va="bottom")


def build_dashboard() -> None:
    summary = json.loads((OUTPUT / "run_summary.json").read_text())
    before = json.loads((OUTPUT / "audit_before.json").read_text())
    changes = pd.read_csv(OUTPUT / "change_log.csv")

    fig = plt.figure(figsize=(16, 9), dpi=160, facecolor=PALE)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.add_patch(FancyBboxPatch((0, 0.82), 1, 0.18, boxstyle="square,pad=0", fc=NAVY, ec=NAVY))
    ax.add_patch(FancyBboxPatch((0, 0.99), 1, 0.01, boxstyle="square,pad=0", fc=TEAL, ec=TEAL))
    ax.text(0.055, 0.953, "DATA QUALITY AUTOMATION", fontsize=10, color="#52D4C3", fontweight="bold", va="top")
    ax.text(0.055, 0.905, "Cleaning results at a glance", fontsize=28, color="white", fontweight="bold", va="center")
    ax.text(0.055, 0.855, "UCI Wine Recognition data · transparent rule-based demo · source preserved", fontsize=11, color="#CBD5E1")

    card(ax, 0.055, 0.675, 0.205, 0.17, "Input records", f"{summary['rows_before']:,}", "178 real records + 12 replay rows", BLUE)
    card(ax, 0.285, 0.675, 0.205, 0.17, "Quality score", f"{summary['quality_before']:.1f} → {summary['quality_after']:.1f}", "+5.7 points after validation", TEAL)
    card(ax, 0.515, 0.675, 0.205, 0.17, "Logged actions", f"{summary['transformations']}", "Every transformation is auditable", TEAL)
    card(ax, 0.745, 0.675, 0.205, 0.17, "Rejected rows", f"{summary['rejected_rows']}", "Duplicates isolated, not hidden", ORANGE)

    ax.add_patch(FancyBboxPatch((0.055, 0.115), 0.52, 0.515, boxstyle="round,pad=0.012,rounding_size=0.018", fc="white", ec=LINE))
    ax.text(0.08, 0.585, "SOURCE-DATA ISSUES", fontsize=12, color=NAVY, fontweight="bold")
    selected = [
        ("Consistency", before["summary"]["consistency_issues"], BLUE),
        ("Duplicate replay rows", before["summary"]["exact_duplicate_rows"], RED),
        ("Missing cells", before["summary"]["missing_cells"], ORANGE),
        ("Invalid cells", before["summary"]["invalid_cells"], RED),
    ]
    maximum = max(value for _, value, _ in selected)
    for index, (label, value, color) in enumerate(selected):
        y = 0.505 - index * 0.095
        ax.text(0.08, y + 0.025, label, fontsize=10, color=SLATE, va="center")
        ax.add_patch(FancyBboxPatch((0.245, y), 0.275, 0.045, boxstyle="round,pad=0,rounding_size=0.01", fc="#EAF0F4", ec="none"))
        width = 0.275 * value / maximum
        ax.add_patch(FancyBboxPatch((0.245, y), width, 0.045, boxstyle="round,pad=0,rounding_size=0.01", fc=color, ec="none"))
        ax.text(0.53, y + 0.022, f"{value:,}", fontsize=10, color=NAVY, fontweight="bold", va="center", ha="right")
    ax.text(0.08, 0.16, "Outliers are review flags—not automatic deletions.", fontsize=9, color=MUTED)

    ax.add_patch(FancyBboxPatch((0.60, 0.115), 0.35, 0.515, boxstyle="round,pad=0.012,rounding_size=0.018", fc="white", ec=LINE))
    ax.text(0.625, 0.585, "CLEANING PIPELINE", fontsize=12, color=NAVY, fontweight="bold")
    stages = [
        ("01", "Audit", "Profile structure and configured rules"),
        ("02", "Standardize", "Headers, whitespace, types, categories"),
        ("03", "Validate", "Ranges, required values, uniqueness"),
        ("04", "Document", "Clean data, rejects, log, HTML report"),
    ]
    for index, (number, title, detail) in enumerate(stages):
        y = 0.505 - index * 0.105
        ax.add_patch(FancyBboxPatch((0.625, y - 0.01), 0.055, 0.06, boxstyle="round,pad=0.005,rounding_size=0.012", fc="#E6F5F2", ec="none"))
        ax.text(0.6525, y + 0.02, number, ha="center", va="center", fontsize=10, color=TEAL, fontweight="bold")
        ax.text(0.7, y + 0.032, title, fontsize=10.5, color=NAVY, fontweight="bold", va="center")
        ax.text(0.7, y, detail, fontsize=8.5, color=MUTED, va="center")
    affected = int(changes["affected_rows"].sum())
    ax.text(0.625, 0.16, f"{affected:,} row-action events recorded across {len(changes)} steps", fontsize=9, color=TEAL, fontweight="bold")

    ax.text(0.055, 0.065, "DATA QUALITY AUTOMATION TOOLKIT", fontsize=9, color=MUTED, fontweight="bold")
    ax.text(0.95, 0.065, "Python · pandas · YAML · Streamlit", fontsize=9, color=MUTED, ha="right")
    fig.savefig(ASSETS / "cleaning_dashboard.png", bbox_inches="tight", pad_inches=0)
    plt.close(fig)


def build_before_after() -> None:
    before = pd.read_csv(ROOT / "data" / "demo" / "wine_recognition_messy.csv", keep_default_na=False)
    after = pd.read_csv(OUTPUT / "cleaned_data.csv", keep_default_na=False)
    change_log = pd.read_csv(OUTPUT / "change_log.csv")

    fig = plt.figure(figsize=(16, 9), dpi=160, facecolor=PALE)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.055, 0.94, "FROM MESSY RECORDS TO ANALYSIS-READY DATA", fontsize=25, color=NAVY, fontweight="bold")
    ax.text(0.055, 0.895, "A reproducible demonstration using real UCI Wine measurements and disclosed data-quality defects", fontsize=11, color=MUTED)

    panels = [
        (0.055, "BEFORE", RED, before, [" Sample ID ", "Cultivar ", "Alcohol (%)", "Magnesium mg/L", "Proline Value"]),
        (0.515, "AFTER", TEAL, after, ["sample_id", "cultivar", "alcohol_pct", "magnesium_mg_l", "proline_value"]),
    ]
    for x, title, color, frame, columns in panels:
        ax.add_patch(FancyBboxPatch((x, 0.30), 0.43, 0.535, boxstyle="round,pad=0.012,rounding_size=0.018", fc="white", ec=LINE))
        ax.text(x + 0.025, 0.79, title, fontsize=12, color=color, fontweight="bold")
        ax.text(x + 0.39, 0.79, f"{len(frame):,} rows", fontsize=10, color=MUTED, ha="right")
        preview = frame[columns].head(8).astype(str)
        display_headers = [label.replace("_", " ").strip().title() for label in columns]
        table = ax.table(
            cellText=preview.values,
            colLabels=display_headers,
            cellLoc="left",
            colLoc="left",
            bbox=[x + 0.022, 0.345, 0.386, 0.40],
        )
        table.set_zorder(5)
        table.auto_set_font_size(False)
        table.set_fontsize(7.2)
        for (row, _), cell in table.get_celld().items():
            cell.set_edgecolor(LINE)
            cell.set_linewidth(0.6)
            if row == 0:
                cell.set_facecolor(NAVY)
                cell.set_text_props(color="white", fontweight="bold")
            elif row % 2 == 0:
                cell.set_facecolor("#F8FAFC")
        footer = "Raw formatting and quality defects retained" if title == "BEFORE" else "Standardized values with source-row lineage"
        ax.text(x + 0.025, 0.318, footer, fontsize=8.5, color=color)

    ax.annotate("", xy=(0.51, 0.57), xytext=(0.485, 0.57), arrowprops=dict(arrowstyle="-|>", lw=2.5, color=TEAL))

    actions = [
        f"{int(change_log.loc[change_log.action == 'drop_exact_duplicates', 'affected_rows'].sum())} duplicate rows isolated",
        "Invalid numeric values set missing, then median-imputed",
        "Category spelling, case, and whitespace standardized",
        "Outliers retained and flagged for analyst review",
    ]
    ax.add_patch(FancyBboxPatch((0.055, 0.105), 0.89, 0.135, boxstyle="round,pad=0.012,rounding_size=0.018", fc=NAVY, ec=NAVY))
    for index, action in enumerate(actions):
        x = 0.08 + (index % 2) * 0.44
        y = 0.193 - (index // 2) * 0.055
        ax.text(x, y, "✓", fontsize=12, color="#52D4C3", fontweight="bold", va="center")
        ax.text(x + 0.025, y, action, fontsize=9.3, color="white", va="center")

    ax.text(0.055, 0.055, "All source-data modifications are generated by scripts/create_demo_data.py and fully disclosed.", fontsize=8.8, color=MUTED)
    fig.savefig(ASSETS / "before_after_preview.png", bbox_inches="tight", pad_inches=0)
    plt.close(fig)


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    build_dashboard()
    build_before_after()
    print(f"Saved portfolio assets to {ASSETS}")


if __name__ == "__main__":
    main()
