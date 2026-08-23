from __future__ import annotations

import io
import sys
from pathlib import Path

import pandas as pd
import streamlit as st


PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from dqtoolkit import clean_dataframe  # noqa: E402
from dqtoolkit.config import load_config  # noqa: E402
from dqtoolkit.io import read_table  # noqa: E402
from dqtoolkit.report import build_html_report  # noqa: E402


st.set_page_config(
    page_title="Data Quality Automation Toolkit",
    page_icon="✓",
    layout="wide",
)

st.markdown(
    """
    <style>
      .block-container {max-width: 1250px; padding-top: 2rem;}
      [data-testid="stMetric"] {background:#f7fafc;border:1px solid #dce4ec;
        border-radius:12px;padding:15px 18px;}
      [data-testid="stMetric"], [data-testid="stMetric"] * {color:#0b132b !important;}
      .safety-note {background:#eef8f6;border-left:5px solid #118c7e;
        border-radius:8px;padding:12px 15px;margin:8px 0 18px;color:#0b132b !important;}
      .safety-note * {color:#0b132b !important;}
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("Data Quality Automation Toolkit")
st.caption("Audit, clean, validate, and document tabular data without overwriting the source.")
st.markdown(
    '<div class="safety-note"><b>Safe defaults:</b> transformations are logged, '
    "outliers are flagged rather than deleted, and the original upload is never modified.</div>",
    unsafe_allow_html=True,
)


def demo_inputs() -> tuple[pd.DataFrame, dict, str]:
    data_path = PROJECT_ROOT / "data" / "demo" / "wine_recognition_messy.csv"
    config_path = PROJECT_ROOT / "configs" / "wine_demo_rules.yml"
    if not data_path.exists():
        raise FileNotFoundError("Demo data is missing. Run scripts/create_demo_data.py first.")
    return pd.read_csv(data_path), load_config(config_path), data_path.name


def dataframe_csv(frame: pd.DataFrame) -> bytes:
    return frame.to_csv(index=False).encode("utf-8")


def display_safe_dataframe(frame: pd.DataFrame) -> pd.DataFrame:
    """Convert nested object cells to readable text for Arrow/Streamlit."""
    safe = frame.copy()
    nested_types = (list, tuple, set, dict)
    for column in safe.columns:
        contains_nested = safe[column].map(lambda value: isinstance(value, nested_types)).any()
        if contains_nested:
            safe[column] = safe[column].map(
                lambda value: ", ".join(map(str, value)) if isinstance(value, (list, tuple, set))
                else str(value) if isinstance(value, dict)
                else value
            )
    return safe


with st.sidebar:
    st.header("1. Choose data")
    uploaded_data = st.file_uploader("CSV, TSV, or Excel", type=["csv", "tsv", "xlsx", "xls"])
    uploaded_config = st.file_uploader("Optional YAML rules", type=["yml", "yaml"])
    use_demo = st.button("Load real-data demo", use_container_width=True)
    st.divider()
    st.header("2. Safe defaults")
    normalize_headers = st.checkbox("Normalize column names", value=True)
    trim_text = st.checkbox("Trim text whitespace", value=True)
    drop_duplicates = st.checkbox("Remove exact duplicates", value=True)
    infer_numeric = st.checkbox("Infer numeric text", value=True)
    st.caption("Domain-specific ranges and category mappings require a YAML rule file.")

if use_demo:
    st.session_state["demo_selected"] = True
if uploaded_data is not None:
    st.session_state["demo_selected"] = False

data: pd.DataFrame | None = None
config: dict | None = None
source_name = ""

try:
    if uploaded_data is not None:
        data = read_table(uploaded_data, filename=uploaded_data.name)
        source_name = uploaded_data.name
        if uploaded_config is not None:
            config = load_config(uploaded_config.getvalue().decode("utf-8"))
        else:
            config = load_config(None)
    elif st.session_state.get("demo_selected", False):
        data, config, source_name = demo_inputs()
except Exception as exc:
    st.error(f"Could not read the input: {exc}")

if data is None or config is None:
    st.info("Upload a file or select **Load real-data demo** to begin.")
    st.subheader("What the tool produces")
    st.markdown(
        "- A cleaned CSV with source-row lineage\n"
        "- A before/after quality score and issue register\n"
        "- A row-level transformation log and rejected-row file\n"
        "- A standalone HTML report for client delivery"
    )
    st.stop()

config["settings"]["normalize_column_names"] = normalize_headers
config["settings"]["trim_whitespace"] = trim_text
config["settings"]["drop_exact_duplicates"] = drop_duplicates
config["settings"]["infer_numeric_columns"] = infer_numeric

try:
    result = clean_dataframe(data, config)
except Exception as exc:
    st.exception(exc)
    st.stop()

st.caption(f"Source: {source_name} · {len(data):,} rows × {data.shape[1]:,} columns")

score_delta = result.audit_after.quality_score - result.audit_before.quality_score
c1, c2, c3, c4 = st.columns(4)
c1.metric("Quality before", f"{result.audit_before.quality_score:.1f}/100")
c2.metric("Quality after", f"{result.audit_after.quality_score:.1f}/100", f"{score_delta:+.1f}")
c3.metric("Clean rows", f"{len(result.data):,}", f"{len(result.data) - len(data):+,}")
c4.metric("Logged actions", f"{len(result.changes):,}")

overview, issues, comparison, profiles, downloads = st.tabs(
    ["Overview", "Issues", "Before / after", "Column profiles", "Downloads"]
)

with overview:
    left, right = st.columns([1.1, 1])
    with left:
        st.subheader("Transformation summary")
        if result.changes:
            action_summary = (
                result.change_log.groupby("action", as_index=False)["affected_rows"]
                .sum()
                .sort_values("affected_rows", ascending=False)
            )
            st.bar_chart(action_summary.set_index("action"), horizontal=True)
        else:
            st.success("No automatic transformations were required.")
    with right:
        st.subheader("Quality score")
        scores = pd.DataFrame(
            {"stage": ["Before", "After"], "score": [result.audit_before.quality_score, result.audit_after.quality_score]}
        )
        st.bar_chart(scores.set_index("stage"), y="score")
    st.subheader("Change log")
    st.dataframe(display_safe_dataframe(result.change_log), use_container_width=True, hide_index=True)

with issues:
    st.subheader("Issues detected in source data")
    issue_frame = pd.DataFrame([item.to_dict() for item in result.audit_before.issues])
    if issue_frame.empty:
        st.success("No configured quality issues were detected.")
    else:
        st.dataframe(display_safe_dataframe(issue_frame), use_container_width=True, hide_index=True)
    st.caption("An issue can require review even when the cleaner intentionally leaves it unchanged.")

with comparison:
    st.subheader("Source preview")
    st.dataframe(data.head(25), use_container_width=True, hide_index=True)
    st.subheader("Cleaned preview")
    st.dataframe(result.data.head(25), use_container_width=True, hide_index=True)

with profiles:
    profile_frame = pd.DataFrame(result.audit_after.column_profiles)
    st.dataframe(display_safe_dataframe(profile_frame), use_container_width=True, hide_index=True)

with downloads:
    report_html = build_html_report(result, title=f"Cleaning Report — {source_name}")
    st.download_button(
        "Download cleaned CSV",
        dataframe_csv(result.data),
        file_name="cleaned_data.csv",
        mime="text/csv",
        use_container_width=True,
    )
    st.download_button(
        "Download change log",
        dataframe_csv(result.change_log),
        file_name="change_log.csv",
        mime="text/csv",
        use_container_width=True,
    )
    st.download_button(
        "Download rejected rows",
        dataframe_csv(result.rejected_rows),
        file_name="rejected_rows.csv",
        mime="text/csv",
        use_container_width=True,
    )
    st.download_button(
        "Download HTML report",
        report_html.encode("utf-8"),
        file_name="data_quality_report.html",
        mime="text/html",
        use_container_width=True,
    )
