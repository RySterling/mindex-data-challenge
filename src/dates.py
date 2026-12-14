"""Date helpers shared by the profiler and the cleaner.

Raw transaction dates arrive in three formats. The separator decides how to read them:

    2026-04-05   ISO          year-month-day
    04/05/2026   US slash     month/day/year
    05-04-2026   EU dash      day-month-year
"""

from __future__ import annotations

import pandas as pd

DATE_FORMATS = {
    'iso': (r'\d{4}-\d{2}-\d{2}', '%Y-%m-%d'),
    'us_slash': (r'\d{1,2}/\d{1,2}/\d{4}', '%m/%d/%Y'),
    'eu_dash': (r'\d{1,2}-\d{1,2}-\d{4}', '%d-%m-%Y'),
}


def _as_text(series: pd.Series) -> pd.Series:
    return series.astype('string').str.strip()


def detect_date_formats(series: pd.Series) -> pd.Series:
    """Label each value 'iso', 'us_slash', 'eu_dash', or <NA> when it matches none."""
    text = _as_text(series)
    labels = pd.Series(pd.NA, index=series.index, dtype='string')
    for name, (pattern, _) in DATE_FORMATS.items():
        labels = labels.mask(labels.isna() & text.str.fullmatch(pattern).fillna(False), name)
    return labels


def parse_dates(series: pd.Series) -> pd.Series:
    """Parse mixed-format date strings to datetime64. Unknown or impossible dates become NaT."""
    text = _as_text(series)
    formats = detect_date_formats(series)
    parsed = pd.Series(pd.NaT, index=series.index, dtype='datetime64[ns]')
    for name, (_, fmt) in DATE_FORMATS.items():
        mask = (formats == name).fillna(False)
        if mask.any():
            parsed[mask] = pd.to_datetime(text[mask], format=fmt, errors='coerce')
    return parsed


def ambiguous_date_mask(series: pd.Series) -> pd.Series:
    """True for non-ISO dates that read differently with day and month swapped (04/05 vs 05/04)."""
    parts = _as_text(series).str.extract(r'^(\d{1,2})[/-](\d{1,2})[/-]\d{4}$').astype('Float64')
    first, second = parts[0], parts[1]
    return ((first <= 12) & (second <= 12) & (first != second)).fillna(False).astype(bool)
