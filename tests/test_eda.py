from pathlib import Path
import pandas as pd
from app.ingestion.eda import create_eda


def test_eda_creates_five_nonempty_charts_and_zero_missing_explanation(tmp_path):
    frame = pd.DataFrame({
        "customer_id": ["C1", "C2", "C3"],
        "signup_date": ["2025-01-01", "2025-02-01", "2025-02-15"],
        "plan": ["Basic", "Pro", "Basic"],
        "tenure_months": [2, 8, 12],
        "monthly_spend": [100, 200, 150],
        "revenue": [200, 1600, 1800],
        "churn": [0, 1, 0],
    })
    report = create_eda(frame, out=tmp_path)
    assert len(report["charts"]) == 5
    assert report["missing_cells"] == 0
    assert "No missing values were detected." in report["insights"]
    for chart in report["charts"]:
        path = Path(tmp_path) / chart
        assert path.exists() and path.stat().st_size > 1000
    assert (Path(tmp_path) / "exploratory_summary.json").exists()


def test_eda_reports_missing_cells(tmp_path):
    frame = pd.DataFrame({"age": [20, None], "spend": [100, 200]})
    report = create_eda(frame, out=tmp_path)
    assert report["missing_cells"] == 1
    assert report["missing"]["age"] == 1
