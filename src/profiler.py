"""Part 1: Data profiling.

profile() works on any DataFrame. It never relies on column names; it inspects the values.
"""

from __future__ import annotations

import pandas as pd

from dates import detect_date_formats, parse_dates

NUMERIC_TEXT_THRESHOLD = 0.9  # share of text values that must parse as numbers
DATE_TEXT_THRESHOLD = 0.8  # share of text values that must look like dates
DATE_LIKE_PATTERN = r'\d{4}-\d{1,2}-\d{1,2}|\d{1,2}[/-]\d{1,2}[/-]\d{4}'


def profile(df: pd.DataFrame, name: str, as_of: str | pd.Timestamp | None = None) -> dict:
    """Return a data quality summary for any DataFrame.

    Args:
        df: the table to profile.
        name: label for the report.
        as_of: the date treated as "today" for future-date counts. Defaults to the real date.
    """
    as_of_ts = pd.Timestamp(as_of if as_of is not None else 'today').normalize()
    row_count = len(df)
    return {
        'name': name,
        'row_count': row_count,
        'column_count': df.shape[1],
        'duplicate_rows': int(df.duplicated().sum()),
        'columns': {str(col): _profile_column(df[col], row_count, as_of_ts) for col in df.columns},
    }


def _profile_column(series: pd.Series, row_count: int, as_of: pd.Timestamp) -> dict:
    nulls = int(series.isna().sum())
    report = {
        'dtype': str(series.dtype),
        'null_count': nulls,
        'null_pct': round(nulls / row_count * 100, 2) if row_count else 0.0,
        'distinct_count': int(series.nunique(dropna=True)),
    }
    numbers, formatted_count, unparseable = _numeric_view(series)
    if numbers is not None:
        report.update(_numeric_stats(numbers))
        report['unparseable_number_count'] = unparseable
        if formatted_count:
            report['stored_as_text'] = True
            report['text_formatted_count'] = formatted_count
    else:
        report.update(_date_stats(series, as_of))
    return report


def _is_text(series: pd.Series) -> bool:
    return pd.api.types.is_string_dtype(series) or pd.api.types.is_object_dtype(series)


def _numeric_view(series: pd.Series) -> tuple[pd.Series | None, int, int]:
    """Return (numeric values, count of '$'/',' formatted values, count of unparseable values).

    Returns (None, 0, 0) when the column is not numeric.

    Text counts as numeric only if it parses AND some values carry money formatting,
    so ID-like text such as zip codes is not reported as numbers.
    """
    if pd.api.types.is_bool_dtype(series):
        return None, 0, 0
    if pd.api.types.is_numeric_dtype(series):
        return series.dropna().astype(float), 0, 0
    if not _is_text(series):
        return None, 0, 0

    text = series.dropna().astype('string').str.strip()
    if text.empty:
        return None, 0, 0
    cleaned = text.str.replace(r'[$,]', '', regex=True)
    numbers = pd.to_numeric(cleaned, errors='coerce')
    formatted = int(((cleaned != text) & numbers.notna()).sum())
    if formatted and numbers.notna().mean() >= NUMERIC_TEXT_THRESHOLD:
        return numbers.dropna().astype(float), formatted, int(numbers.isna().sum())
    return None, 0, 0


def _numeric_stats(values: pd.Series) -> dict:
    if values.empty:
        return {'min': None, 'max': None, 'mean': None, 'zero_count': 0, 'negative_count': 0}
    return {
        'min': float(values.min()),
        'max': float(values.max()),
        'mean': round(float(values.mean()), 2),
        'zero_count': int((values == 0).sum()),
        'negative_count': int((values < 0).sum()),
    }


def _date_stats(series: pd.Series, as_of: pd.Timestamp) -> dict:
    """Date stats for datetime columns and text columns that look like dates; {} otherwise."""
    formats: dict = {}
    if pd.api.types.is_datetime64_any_dtype(series):
        parsed = series.dropna()
    elif _is_text(series):
        text = series.dropna().astype('string').str.strip()
        if text.empty or text.str.fullmatch(DATE_LIKE_PATTERN).mean() < DATE_TEXT_THRESHOLD:
            return {}
        formats = detect_date_formats(text).fillna('other').value_counts().sort_index()
        formats = {str(k): int(v) for k, v in formats.items()}
        parsed = parse_dates(text)
    else:
        return {}

    valid = parsed.dropna()
    stats = {
        'min_date': valid.min().strftime('%Y-%m-%d') if len(valid) else None,
        'max_date': valid.max().strftime('%Y-%m-%d') if len(valid) else None,
        'future_date_count': int((valid > as_of).sum()),
        'unparseable_date_count': int(parsed.isna().sum()),
    }
    if formats:
        stats['date_formats'] = formats
    return stats
