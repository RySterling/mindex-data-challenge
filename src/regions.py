"""US Census Bureau regions, used to fill a missing store region from its state.

Source: US Census Bureau, "Census Regions and Divisions of the United States".
"""

from __future__ import annotations

import pandas as pd

CENSUS_REGIONS = {
    'Northeast': ['CT', 'ME', 'MA', 'NH', 'RI', 'VT', 'NJ', 'NY', 'PA'],
    'Midwest': ['IL', 'IN', 'MI', 'OH', 'WI', 'IA', 'KS', 'MN', 'MO', 'NE', 'ND', 'SD'],
    'South': ['DE', 'DC', 'FL', 'GA', 'MD', 'NC', 'SC', 'VA', 'WV', 'AL', 'KY', 'MS', 'TN', 'AR', 'LA', 'OK', 'TX'],
    'West': ['AZ', 'CO', 'ID', 'MT', 'NV', 'NM', 'UT', 'WY', 'AK', 'CA', 'HI', 'OR', 'WA'],
}

STATE_TO_REGION = {state: region for region, states in CENSUS_REGIONS.items() for state in states}


def region_for_states(states: pd.Series) -> pd.Series:
    """Map two-letter state codes to Census regions (<NA> for unknown codes)."""
    return states.astype('string').str.strip().str.upper().map(STATE_TO_REGION).astype('string')
