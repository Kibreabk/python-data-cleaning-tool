from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dqtoolkit import audit_dataframe, build_html_report, clean_dataframe, load_config, read_table, write_table
from dqtoolkit.utils import normalize_column_names


class CleanerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.source = pd.DataFrame({
            " Customer ID ": [" c-1 ", "c-2", "c-2", "c-3"],
            "Amount ($)": ["1,200", "N/A", "N/A", "-50"],
            "Status": ["active", " ACTIVE ", " ACTIVE ", "closed"],
        })
        self.config = {
            "settings": {
                "duplicate_keys": ["customer_id"],
                "drop_duplicate_keys": False,
                "drop_exact_duplicates": True,
                "preserve_source_row": True,
            },
            "column_rules": {
                "customer_id": {"type": "string", "case": "upper", "required": True},
                "amount": {"type": "numeric", "min": 0, "invalid_action": "set_missing", "impute": "median"},
                "status": {
                    "type": "string", "case": "title", "allowed_values": ["Active", "Closed"],
                    "mapping": {"active": "Active", "closed": "Closed"},
                },
            },
            "outliers": {"method": "iqr", "action": "flag", "columns": ["amount"]},
        }

    def test_column_normalization_is_unique(self) -> None:
        names, _ = normalize_column_names(["Amount ($)", "Amount $", "2025 Value", ""])
        self.assertEqual(names, ["amount", "amount_2", "col_2025_value", "unnamed_column"])

    def test_cleaning_is_non_destructive_and_logged(self) -> None:
        original = self.source.copy(deep=True)
        result = clean_dataframe(self.source, self.config)
        pd.testing.assert_frame_equal(self.source, original)
        self.assertGreater(len(result.changes), 0)
        self.assertIn("source_row", result.data.columns)
        self.assertTrue(pd.api.types.is_numeric_dtype(result.data["amount"]))
        self.assertFalse(result.data["amount"].isna().any())
        self.assertTrue((result.data["amount"] >= 0).all())
        self.assertEqual(set(result.data["status"]), {"Active", "Closed"})

    def test_audit_detects_duplicates_and_missing_tokens(self) -> None:
        audit = audit_dataframe(self.source, self.config)
        codes = {issue.code for issue in audit.issues}
        self.assertIn("exact_duplicates", codes)
        self.assertIn("missing_values", codes)
        self.assertIn("nonstandard_column_names", codes)

    def test_html_report_contains_core_sections(self) -> None:
        result = clean_dataframe(self.source, self.config)
        report = build_html_report(result)
        self.assertIn("Quality scorecard", report)
        self.assertIn("Transformation log", report)
        self.assertIn("Cleaned-data preview", report)

    def test_boolean_outlier_flags_can_be_audited(self) -> None:
        result = clean_dataframe(self.source, self.config)
        second_pass = audit_dataframe(result.data, self.config)
        self.assertGreater(second_pass.quality_score, 0)

    def test_yaml_text_can_be_loaded_for_web_uploads(self) -> None:
        config = load_config("version: 1\nsettings:\n  trim_whitespace: false\n")
        self.assertFalse(config["settings"]["trim_whitespace"])

    def test_csv_and_excel_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            directory_path = Path(directory)
            csv_path = write_table(self.source, directory_path / "sample.csv")
            xlsx_path = write_table(self.source, directory_path / "sample.xlsx")
            self.assertEqual(read_table(csv_path).shape, self.source.shape)
            self.assertEqual(read_table(xlsx_path).shape, self.source.shape)


if __name__ == "__main__":
    unittest.main()
