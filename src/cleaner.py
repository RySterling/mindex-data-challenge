"""Part 2: Data cleaning.

Rule of thumb: ONE small function per issue. Each takes a DataFrame and returns
a DataFrame. Small functions are easy to test and easy to explain.

For every issue you handle, add a row to the README table:
| Issue | File | Count | Decision | Rationale |
"""
import pandas as pd


def clean_transactions(df: pd.DataFrame) -> pd.DataFrame:
    """Chain the transaction cleaning steps together."""
    df = df.copy()
    # TODO: call your small cleaning functions here, e.g.
    #   df = drop_duplicate_transactions(df)
    #   df = parse_dates(df)
    return df


def clean_stores(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    # TODO: store issues (check the data for duplicates, zip codes, missing values)
    return df


def clean_products(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    # TODO: product issues (check the data for duplicates, prices, missing values)
    return df


# --- Example of the one-function-per-issue pattern (replace with your own) ---
def drop_duplicate_transactions(df: pd.DataFrame) -> pd.DataFrame:
    """Remove exact duplicate rows, keeping the first. Print how many were dropped."""
    before = len(df)
    out = df.drop_duplicates(keep='first')
    print(f'drop_duplicate_transactions: removed {before - len(out)} of {before} rows')
    return out
