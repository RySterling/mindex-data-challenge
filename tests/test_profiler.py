import json

import numpy as np
import pandas as pd

from profiler import profile


def test_counts_rows_columns_and_duplicates():
    df = pd.DataFrame({'a': [1, 1, 2], 'b': ['x', 'x', 'y']})
    result = profile(df, 'demo')
    assert (result['row_count'], result['column_count'], result['duplicate_rows']) == (3, 2, 1)


def test_null_counts_and_percentages():
    col = profile(pd.DataFrame({'a': [1, None, 3, None]}), 'demo')['columns']['a']
    assert col['null_count'] == 2
    assert col['null_pct'] == 50.0


def test_empty_dataframe_does_not_crash():
    result = profile(pd.DataFrame(), 'empty')
    assert result['row_count'] == 0
    assert result['column_count'] == 0
    assert result['duplicate_rows'] == 0
    assert result['columns'] == {}


def test_empty_rows_with_columns_has_zero_percentages():
    result = profile(pd.DataFrame({'a': pd.Series([], dtype=float)}), 'empty')
    assert result['columns']['a']['null_pct'] == 0.0
    assert result['columns']['a']['min'] is None


def test_all_null_column():
    col = profile(pd.DataFrame({'a': [np.nan, np.nan]}), 'demo')['columns']['a']
    assert col['null_count'] == 2
    assert col['null_pct'] == 100.0
    assert col['min'] is None and col['max'] is None and col['mean'] is None


def test_numeric_stats():
    df = pd.DataFrame({'n': [-2, 0, 0, 4, 10]})
    col = profile(df, 'demo')['columns']['n']
    assert col['min'] == -2
    assert col['max'] == 10
    assert col['mean'] == 2.4
    assert col['zero_count'] == 2
    assert col['negative_count'] == 1


def test_currency_text_is_profiled_as_numeric():
    df = pd.DataFrame({'amt': ['10.50', '$20.00', '$1,000.00', '5']})
    col = profile(df, 'demo')['columns']['amt']
    assert col['stored_as_text'] is True
    assert col['text_formatted_count'] == 2
    assert col['max'] == 1000.0
    assert col['min'] == 5.0


def test_zip_codes_are_not_mistaken_for_numbers():
    col = profile(pd.DataFrame({'zip': ['14604', '97220', '0938']}), 'demo')['columns']['zip']
    assert 'min' not in col


def test_date_stats_with_mixed_formats_and_future_dates():
    df = pd.DataFrame({'d': ['2026-03-05', '04/12/2026', '25-05-2026', '2026-06-27']})
    col = profile(df, 'demo', as_of='2026-06-02')['columns']['d']
    assert col['min_date'] == '2026-03-05'
    assert col['max_date'] == '2026-06-27'
    assert col['future_date_count'] == 1  # only 2026-06-27 is after 2026-06-02
    assert col['unparseable_date_count'] == 0
    assert col['date_formats'] == {'eu_dash': 1, 'iso': 2, 'us_slash': 1}


def test_unparseable_dates_are_counted():
    df = pd.DataFrame({'d': ['2026-03-05', '2026-03-06', '31/02/2026', '2026-03-07', '2026-03-08']})
    col = profile(df, 'demo', as_of='2026-06-02')['columns']['d']
    assert col['unparseable_date_count'] == 1


def test_report_can_be_written_as_json():
    df = pd.DataFrame({'a': [1, 2], 'b': ['x', None], 'd': ['2026-01-01', '2026-01-02']})
    json.dumps(profile(df, 'demo'))  # raises if any value is a NumPy type


def test_a_date_on_the_as_of_day_is_not_future():
    df = pd.DataFrame({'d': ['2026-06-01', '2026-06-02', '2026-06-03']})
    assert profile(df, 't', as_of='2026-06-02')['columns']['d']['future_date_count'] == 1


def test_money_text_that_cannot_be_parsed_is_counted():
    df = pd.DataFrame({'amt': ['$1,000.00', '$5.00', '12'] * 4 + ['n/a']})
    col = profile(df, 't')['columns']['amt']
    assert col['stored_as_text'] and col['unparseable_number_count'] == 1
    assert col['min'] == 5.0 and col['max'] == 1000.0  # the bad value is left out of the stats


def test_real_numeric_columns_have_no_unparseable_values():
    col = profile(pd.DataFrame({'q': [1, 2, None]}), 't')['columns']['q']
    assert col['unparseable_number_count'] == 0
