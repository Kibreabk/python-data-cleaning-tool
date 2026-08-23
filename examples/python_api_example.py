from pathlib import Path

from dqtoolkit import clean_dataframe
from dqtoolkit.io import read_table, write_table
from dqtoolkit.report import write_report


PROJECT_ROOT = Path(__file__).resolve().parents[1]
source = PROJECT_ROOT / "data" / "demo" / "wine_recognition_messy.csv"
rules = PROJECT_ROOT / "configs" / "wine_demo_rules.yml"
output_dir = PROJECT_ROOT / "outputs" / "python_api_example"

result = clean_dataframe(read_table(source), rules)
write_table(result.data, output_dir / "cleaned_data.csv")
write_report(result, output_dir / "cleaning_report.html")

print(f"Quality score: {result.audit_before.quality_score:.1f} -> {result.audit_after.quality_score:.1f}")
print(f"Logged transformations: {len(result.changes)}")

