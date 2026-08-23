"""Safe, auditable data-quality automation for tabular files."""

from .audit import audit_dataframe
from .cleaner import clean_dataframe
from .config import load_config
from .io import read_table, write_table
from .report import build_html_report, write_report

__all__ = [
    "audit_dataframe", "clean_dataframe", "load_config", "read_table",
    "write_table", "build_html_report", "write_report",
]

__version__ = "1.0.0"

