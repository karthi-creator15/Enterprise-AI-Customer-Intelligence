from pathlib import Path
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def _save(fig, path):
    fig.tight_layout()
    fig.savefig(path, dpi=140, bbox_inches="tight")
    plt.close(fig)


def create_eda(df, out="artifacts/eda"):
    """Create five interpretable EDA charts and a machine-readable summary."""
    p = Path(out)
    p.mkdir(parents=True, exist_ok=True)
    data = df.copy()
    charts = []

    # 1. Time trend: use monthly sign-ups when a date field is available.
    date_col = next((c for c in data.columns if c.lower() in {"signup_date", "order_date", "created_at", "date"}), None)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    if date_col:
        dates = pd.to_datetime(data[date_col], errors="coerce")
        trend = dates.dropna().dt.to_period("M").value_counts().sort_index()
        if not trend.empty:
            trend.index = trend.index.astype(str)
            trend.plot(ax=ax, marker="o", linewidth=2)
            ax.set_ylabel("Records")
            ax.set_xlabel("Month")
            ax.tick_params(axis="x", rotation=45)
            ax.set_title(f"Monthly record trend ({date_col})")
        else:
            ax.text(.5, .5, "No valid dates available", ha="center", va="center", transform=ax.transAxes)
            ax.set_axis_off()
    else:
        numeric = data.select_dtypes(include="number")
        if not numeric.empty:
            numeric.iloc[:, 0].reset_index(drop=True).plot(ax=ax)
            ax.set_title(f"Record trend: {numeric.columns[0]}")
            ax.set_ylabel(numeric.columns[0])
        else:
            ax.text(.5, .5, "No date or numeric fields available", ha="center", va="center", transform=ax.transAxes)
            ax.set_axis_off()
    _save(fig, p / "01_line.png")
    charts.append("01_line.png")

    # 2. Churn by plan (or categorical frequency as a general fallback).
    fig, ax = plt.subplots(figsize=(8, 4.5))
    if "plan" in data.columns and "churn" in data.columns:
        churn_by_plan = data.assign(churn_num=pd.to_numeric(data["churn"], errors="coerce")).groupby("plan")["churn_num"].mean().dropna() * 100
        if not churn_by_plan.empty:
            churn_by_plan.sort_values(ascending=False).plot(kind="bar", ax=ax)
            ax.set_ylabel("Churn rate (%)")
            ax.set_xlabel("Plan")
            ax.set_title("Churn rate by customer plan")
            ax.tick_params(axis="x", rotation=0)
        else:
            ax.text(.5, .5, "Churn data unavailable", ha="center", va="center", transform=ax.transAxes)
            ax.set_axis_off()
    else:
        cat = next(iter(data.select_dtypes(include=["object", "category", "string"]).columns), None)
        if cat:
            data[cat].value_counts().head(10).plot(kind="bar", ax=ax)
            ax.set_title(f"Top categories: {cat}")
            ax.set_ylabel("Records")
            ax.tick_params(axis="x", rotation=25)
        else:
            ax.text(.5, .5, "No categorical fields available", ha="center", va="center", transform=ax.transAxes)
            ax.set_axis_off()
    _save(fig, p / "02_bar.png")
    charts.append("02_bar.png")

    # 3. Tenure or first numeric feature distribution.
    numeric = data.select_dtypes(include="number")
    hist_col = "tenure_months" if "tenure_months" in numeric.columns else (numeric.columns[0] if not numeric.empty else None)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    if hist_col:
        data[hist_col].dropna().plot(kind="hist", bins=20, ax=ax, edgecolor="white")
        ax.set_title(f"Distribution of {hist_col.replace('_', ' ')}")
        ax.set_xlabel(hist_col.replace("_", " ").title())
        ax.set_ylabel("Frequency")
    else:
        ax.text(.5, .5, "No numeric fields available", ha="center", va="center", transform=ax.transAxes)
        ax.set_axis_off()
    _save(fig, p / "03_histogram.png")
    charts.append("03_histogram.png")

    # 4. Spend versus revenue, otherwise first two numeric columns.
    fig, ax = plt.subplots(figsize=(8, 4.5))
    x_col = "monthly_spend" if "monthly_spend" in numeric.columns else (numeric.columns[0] if len(numeric.columns) else None)
    y_col = "revenue" if "revenue" in numeric.columns else (numeric.columns[1] if len(numeric.columns) > 1 else None)
    if x_col and y_col and x_col != y_col:
        ax.scatter(data[x_col], data[y_col], alpha=.55, s=18)
        ax.set_xlabel(x_col.replace("_", " ").title())
        ax.set_ylabel(y_col.replace("_", " ").title())
        ax.set_title(f"{y_col.replace('_', ' ').title()} vs {x_col.replace('_', ' ').title()}")
    else:
        ax.text(.5, .5, "Two numeric fields are required for a scatter plot", ha="center", va="center", transform=ax.transAxes)
        ax.set_axis_off()
    _save(fig, p / "04_scatter.png")
    charts.append("04_scatter.png")

    # 5. Missing-value profile; explicitly explain the all-zero case.
    missing = data.isna().sum()
    fig, ax = plt.subplots(figsize=(8, 4.5))
    if int(missing.sum()) == 0:
        ax.bar(["All columns"], [0], color="#94a3b8")
        ax.set_ylim(0, 1)
        ax.text(.5, .55, "No missing values detected", ha="center", va="center",
                transform=ax.transAxes, fontsize=12, fontweight="bold")
        ax.set_ylabel("Missing cells")
        ax.set_title("Data completeness")
    else:
        missing[missing > 0].sort_values(ascending=False).plot(kind="bar", ax=ax, color="#d97706")
        ax.set_ylabel("Missing cells")
        ax.set_xlabel("Column")
        ax.set_title("Missing values by column")
        ax.tick_params(axis="x", rotation=35)
    _save(fig, p / "05_missing.png")
    charts.append("05_missing.png")

    numeric_summary = data.describe(include="number").replace({float("nan"): None}).to_dict()
    categorical_summary = {}
    for col in data.select_dtypes(include=["object", "category", "string"]).columns:
        categorical_summary[col] = {
            "unique_values": int(data[col].nunique(dropna=True)),
            "top_value": None if data[col].mode(dropna=True).empty else str(data[col].mode(dropna=True).iloc[0]),
        }
    date_summary = {}
    if date_col:
        parsed = pd.to_datetime(data[date_col], errors="coerce").dropna()
        date_summary = {"date_column": date_col, "valid_dates": int(len(parsed)),
                        "earliest": None if parsed.empty else str(parsed.min().date()),
                        "latest": None if parsed.empty else str(parsed.max().date())}
    report = {
        "rows": int(len(data)),
        "column_count": int(len(data.columns)),
        "columns": list(data.columns),
        "missing": {str(k): int(v) for k, v in missing.items()},
        "missing_cells": int(missing.sum()),
        "duplicate_rows": int(data.duplicated().sum()),
        "numeric_summary": numeric_summary,
        "categorical_summary": categorical_summary,
        "date_summary": date_summary,
        "insights": [
            f"Analysed {len(data):,} records across {len(data.columns)} columns.",
            "No missing values were detected." if int(missing.sum()) == 0 else f"{int(missing.sum())} missing cells were detected.",
            f"{int(data.duplicated().sum())} duplicate rows are present in the source data."
        ],
        "charts": charts,
    }
    (p / "exploratory_summary.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    return report
