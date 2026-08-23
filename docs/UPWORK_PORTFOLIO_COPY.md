# Upwork portfolio copy

## Title

Python Automated Data Cleaning & Quality Reporting Tool

## Short description

I built a reusable Python tool that audits and cleans CSV and Excel datasets
using transparent YAML rules. It standardizes headers and categories, parses
numeric and date fields, handles missing values, detects duplicates, validates
ranges, flags outliers, and produces a complete audit package.

For the demonstration, I used the real UCI Wine Recognition dataset and added a
documented set of realistic ingestion defects to a copy. The pipeline processed
190 rows, isolated 12 replay duplicates, recorded 19 transformations, and
improved the configured quality score from 94.3 to 100.0. The original source
file remained unchanged.

## Deliverables demonstrated

- Automated CSV, TSV, and Excel ingestion
- Before-and-after data-quality audit
- Rule-based, reproducible cleaning
- Source-row lineage and transformation log
- Rejected-row file for review
- Clean CSV and Excel outputs
- Standalone HTML report
- Streamlit upload-and-download interface
- Unit tests and continuous-integration workflow

## Skills

Python, pandas, NumPy, data cleaning, data validation, exploratory data
analysis, YAML, Streamlit, Excel, CSV, Git, GitHub, statistics

## Suggested portfolio attachments

1. `assets/cleaning_dashboard.png`
2. `assets/before_after_preview.png`
3. `outputs/demo/data_quality_report.html` (or a PDF/screenshot made from it)

## Honest client-facing note

This is an independent portfolio project using public research data, not paid
client work. For a client project, the validation ranges, required fields,
duplicate keys, and imputation decisions would be agreed with the client before
the final cleaning run.

