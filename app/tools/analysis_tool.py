import pandas as pd


def analyse_results(rows: list[dict]) -> dict:
    """Compute summary statistics over query results.

    Returns a dict with shape information, numeric summaries, and
    categorical breakdowns suitable for the analyst node to interpret.
    """
    if not rows:
        return {"summary": "No data to analyse."}

    df = pd.DataFrame(rows)

    analysis: dict = {
        "row_count": len(df),
        "columns": list(df.columns),
    }

    # Numeric columns
    numeric = df.select_dtypes(include="number")
    if not numeric.empty:
        stats = numeric.describe().round(2).to_dict()
        analysis["numeric_summary"] = stats

    # Categorical columns
    categorical = df.select_dtypes(include="object")
    for col in categorical.columns:
        value_counts = df[col].value_counts().head(10).to_dict()
        analysis.setdefault("categorical_summary", {})[col] = value_counts

    return analysis
