# Data Quality Automation Toolkit

![Cleaning results dashboard](assets/cleaning_dashboard.png)

A portfolio-ready Python application for auditing, cleaning, validating, and
documenting tabular data. It supports CSV, TSV, and Excel files through a command
line interface, reusable Python API, and Streamlit web interface.

The design is intentionally conservative: the input is never overwritten,
outliers are flagged by default instead of silently deleted, and every applied
transformation appears in a change log.

## Demonstration results

The included demonstration starts with the **real UCI Wine Recognition data**
and adds a deterministic, fully disclosed set of realistic ingestion defects to
a working copy.

| Measure | Before | After |
|---|---:|---:|
| Rows | 190 | 178 |
| Configured quality score | 94.3 | 100.0 |
| Missing cells | 19 | 0 |
| Exact duplicate excess rows | 12 | 0 |
| Invalid cells | 30 | 0 |
| Logged transformation steps | — | 19 |
| Rejected rows available for review | — | 12 |

Potential outliers remain in the cleaned data with Boolean review flags. A
100.0 score means the output passed the **configured checks**; it does not claim
that the data is universally error-free.

![Before and after preview](assets/before_after_preview.png)

## What the tool handles

- Normalizes headers to unique `snake_case` names
- Converts configured missing-value tokens to null values
- Trims whitespace and standardizes category labels
- Parses formatted numeric, date, and Boolean fields
- Applies allowed-value, range, regular-expression, required, and uniqueness checks
- Supports median, mean, mode, constant, and row-rejection missing-value strategies
- Removes exact duplicates while preserving the original row number
- Flags IQR outliers by default; optional winsorization requires an explicit rule
- Writes cleaned data, rejected rows, audit JSON, a transformation log, and an HTML report

## Quick start

### 1. Create an environment

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

macOS or Linux:

```bash
source .venv/bin/activate
```

### 2. Install

```bash
python -m pip install --upgrade pip
python -m pip install -e ".[app]"
```

### 3. Run the included demonstration

```bash
dqtool clean data/demo/wine_recognition_messy.csv \
  --config configs/wine_demo_rules.yml \
  --output-dir outputs/my_demo
```

To write Excel instead of CSV:

```bash
dqtool clean data/demo/wine_recognition_messy.csv \
  --config configs/wine_demo_rules.yml \
  --output-dir outputs/my_excel_demo \
  --format xlsx
```

Open `outputs/my_demo/data_quality_report.html` in a browser to inspect the
client-ready report.

### 4. Launch the visual application

```bash
streamlit run streamlit_app.py
```

The application lets a user upload data, apply safe defaults or a YAML rules
file, compare before and after results, inspect issues and column profiles, and
download the output package.

## Command-line usage

Audit only:

```bash
dqtool audit input.xlsx --sheet "Sales" --output outputs/audit_summary.json
```

Clean with domain rules:

```bash
dqtool clean input.csv \
  --config configs/template_rules.yml \
  --output-dir outputs/client_delivery
```

The source file is only read. Output is written to the selected output directory.

## Python API

```python
from dqtoolkit import clean_dataframe, read_table, write_report, write_table

source = read_table("input.csv")
result = clean_dataframe(source, "configs/template_rules.yml")

write_table(result.data, "outputs/cleaned_data.xlsx")
write_report(result, "outputs/data_quality_report.html")

print(result.audit_before.quality_score)
print(result.audit_after.quality_score)
print(result.change_log)
```

See [`examples/python_api_example.py`](examples/python_api_example.py) for a
complete runnable example.

## Rules configuration

Cleaning decisions belong in a version-controlled YAML file, not hidden inside
the application. A numeric rule can look like this:

```yaml
column_rules:
  amount:
    type: numeric
    min: 0
    max: 1000000
    invalid_action: set_missing
    impute: median

outliers:
  method: iqr
  factor: 1.5
  action: flag
  columns: [amount]
```

Start from [`configs/template_rules.yml`](configs/template_rules.yml). The UCI
demonstration uses [`configs/wine_demo_rules.yml`](configs/wine_demo_rules.yml).

## Generated audit package

The included run is available under [`outputs/demo`](outputs/demo):

| File | Purpose |
|---|---|
| `cleaned_data.csv` / `cleaned_data.xlsx` | Analysis-ready output with source-row lineage |
| `rejected_rows.csv` | Rows excluded by an explicit rule, with rejection reasons |
| `change_log.csv` | Step, action, column, affected rows, and examples |
| `audit_before.json` | Machine-readable source-data profile and issue register |
| `audit_after.json` | Machine-readable cleaned-data verification |
| `data_quality_report.html` | Standalone client-facing report |
| `run_summary.json` | Headline before-and-after metrics |

## Data provenance

The underlying demonstration observations come from the
[UCI Wine Recognition dataset](https://archive.ics.uci.edu/dataset/109/wine),
also available through scikit-learn's
[`load_wine`](https://scikit-learn.org/stable/modules/generated/sklearn.datasets.load_wine.html)
loader. The dataset contains 178 observations and 13 chemical measurements. The
repository preserves a source snapshot at
`data/source/wine_recognition_original.csv`.

The script [`scripts/create_demo_data.py`](scripts/create_demo_data.py) creates
the messy working copy reproducibly. It adds duplicate ingestion replays,
formatting problems, missing tokens, category variants, and a few invalid
sentinel values. These injected defects are synthetic and are not represented as
original UCI measurements. See [`DATA_LICENSE.md`](DATA_LICENSE.md) for attribution
and licensing.

## Project structure

```text
python-data-cleaning-tool/
├── assets/                     # Portfolio graphics
├── configs/                    # Reusable YAML validation rules
├── data/
│   ├── source/                 # Preserved real-data snapshot
│   └── demo/                   # Transparently degraded working copy
├── docs/                       # Upwork-ready project copy
├── examples/                   # Python API example
├── outputs/demo/               # Reproducible audit package
├── scripts/                    # Demo-data and visual build scripts
├── src/dqtoolkit/              # Audit, cleaning, I/O, report, and CLI code
├── tests/                      # Unit and integration tests
├── streamlit_app.py            # Upload-and-download web interface
└── pyproject.toml              # Package metadata and dependencies
```

## Tests and reproducibility

Run the test suite:

```bash
python -m unittest discover -s tests -v
```

Rebuild the source snapshot and messy demonstration from scikit-learn's copy:

```bash
python -m pip install -e ".[demo]"
python scripts/create_demo_data.py
dqtool clean data/demo/wine_recognition_messy.csv \
  --config configs/wine_demo_rules.yml \
  --output-dir outputs/demo
```

GitHub Actions repeats the unit tests and a demo-pipeline smoke test on every
push and pull request.

## Deploy the Streamlit interface

1. Push this repository to GitHub.
2. Sign in to Streamlit Community Cloud and select **Create app**.
3. Choose the repository, branch, and `streamlit_app.py` entry point.
4. Deploy. Dependencies are read from `requirements.txt`.

See the official
[Streamlit deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
for the current interface and account steps.

## Professional limitations

- Validation rules must reflect the client's business definitions and be reviewed before production use.
- Statistical outliers are not automatically errors; they are retained and flagged by default.
- Median or other imputation can affect analysis and must be documented in the final methodology.
- This local tool is suitable for ordinary tabular workflows, not streaming or distributed big-data processing.
- Do not upload confidential client data to a public deployment without the client's authorization and appropriate security controls.

## Author

**Kibreab Kebede Debisa**  
Senior Statistics student · Addis Ababa University

This is an independent portfolio project demonstrating Python data cleaning,
statistical quality checks, reproducible workflows, and client-ready reporting.
## Live application

[Launch the interactive Data Quality Automation Toolkit](https://python-data-cleaning-tool-bpekqk5rtldtkangsebbxt.streamlit.app/)

Upload a CSV or Excel file, apply configurable cleaning rules, inspect before-and-after quality results, and download the cleaned data and audit report.
