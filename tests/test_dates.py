import pandas as pd
import pytest

from dates import ambiguous_date_mask, detect_date_formats, parse_dates


@pytest.mark.parametrize(
    'text, expected',
    [
        ('2026-04-05', '2026-04-05'),  # ISO
        ('04/05/2026', '2026-04-05'),  # slash = month first
        ('05-04-2026', '2026-04-05'),  # dash = day first
        ('04/30/2026', '2026-04-30'),  # only valid as month/day
        ('25-05-2026', '2026-05-25'),  # only valid as day-month
        ('12-03-2026', '2026-03-12'),  # ambiguous: dash means day first, so 12 March
    ],
)
def test_parse_dates_uses_separator_convention(text, expected):
    assert parse_dates(pd.Series([text])).iloc[0] == pd.Timestamp(expected)


@pytest.mark.parametrize('text', ['31/02/2026', '13/01/2026', 'not a date', '', None])
def test_unparseable_dates_become_nat(text):
    assert pd.isna(parse_dates(pd.Series([text], dtype='object')).iloc[0])


def test_detect_date_formats_labels_each_value():
    values = pd.Series(['2026-04-05', '04/05/2026', '05-04-2026', 'nope'])
    assert list(detect_date_formats(values).fillna('none')) == ['iso', 'us_slash', 'eu_dash', 'none']


def test_ambiguous_date_mask():
    values = pd.Series(['04/12/2026', '24-03-2026', '05/05/2026', '2026-04-05', None])
    # 05/05 reads the same either way, so it is not ambiguous
    assert list(ambiguous_date_mask(values)) == [True, False, False, False, False]
