"""Part 1: Data profiling.

profile() must work on ANY DataFrame, so never hardcode column names here.
"""
import pandas as pd


def profile(df: pd.DataFrame, name: str) -> dict:
    """Return a data quality summary for a DataFrame.

    Starter version: row/column counts, duplicates, and per-column nulls.
    """
    row_count = len(df)
    report = {
        'name': name,
        'row_count': row_count,
        'column_count': df.shape[1],
        'duplicate_rows': int(df.duplicated().sum()),
        'columns': {},
    }

    for col in df.columns:
        series = df[col]
        nulls = int(series.isna().sum())
        col_report = {
            'dtype': str(series.dtype),
            'null_count': nulls,
            # Guard against dividing by zero on an empty DataFrame
            'null_pct': round(nulls / row_count * 100, 2) if row_count else 0.0,
        }

        # TODO (numeric columns): add min, max, mean, zero_count, negative_count.
        #   Hint: pd.api.types.is_numeric_dtype(series)
        #   Think about: what if the column is numeric but ALL values are null?
        #
        # TODO (date columns): add min_date, max_date, future_date_count.
        #   Hint: how do you decide a text column "appears to contain dates"?
        #   Hint: pd.to_datetime(series, errors='coerce') turns bad values into NaT.
        #   Think about: "future" relative to what? Document your choice.

        report['columns'][col] = col_report

    return report
