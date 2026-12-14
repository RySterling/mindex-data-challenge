import numpy as np
import pandas as pd

from profiler import profile


def test_profile_counts_rows_columns_and_duplicates():
    df = pd.DataFrame({'a': [1, 1, 2], 'b': ['x', 'x', 'y']})
    result = profile(df, 'demo')
    assert result['row_count'] == 3
    assert result['column_count'] == 2
    assert result['duplicate_rows'] == 1


def test_profile_null_counts_and_percentages():
    df = pd.DataFrame({'a': [1, None, 3, None]})
    col = profile(df, 'demo')['columns']['a']
    assert col['null_count'] == 2
    assert col['null_pct'] == 50.0


def test_profile_empty_dataframe_does_not_crash():
    result = profile(pd.DataFrame(), 'empty')
    assert result['row_count'] == 0
    assert result['column_count'] == 0


def test_profile_all_null_column():
    df = pd.DataFrame({'a': [np.nan, np.nan]})
    col = profile(df, 'demo')['columns']['a']
    assert col['null_count'] == 2
    assert col['null_pct'] == 100.0

# TODO: once you add numeric stats, test them here (min, max, zeros, negatives)
# TODO: once you add date stats, test min/max/future-date counts with known dates
