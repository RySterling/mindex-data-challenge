import pandas as pd

from regions import STATE_TO_REGION, region_for_states


def test_lookup_covers_50_states_and_dc():
    assert len(STATE_TO_REGION) == 51
    assert set(STATE_TO_REGION.values()) == {'Northeast', 'Midwest', 'South', 'West'}


def test_region_for_states_normalizes_and_handles_unknowns():
    result = region_for_states(pd.Series(['OR', ' ny ', 'TX', 'ZZ', None]))
    assert list(result.iloc[:3]) == ['West', 'Northeast', 'South']
    assert result.iloc[3:].isna().all()
