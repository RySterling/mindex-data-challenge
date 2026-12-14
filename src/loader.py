"""Part 3: Build the SQLite warehouse (star schema)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

SCHEMA_PATH = Path(__file__).resolve().parent / 'schema.sql'


def create_schema(conn: sqlite3.Connection) -> None:
    """Create all tables and indexes from schema.sql."""
    conn.execute('PRAGMA foreign_keys = ON')  # off by default in SQLite
    conn.executescript(SCHEMA_PATH.read_text())


def build_dim_date(start: str | pd.Timestamp, end: str | pd.Timestamp) -> pd.DataFrame:
    """One row per calendar day from start to end inclusive, with no gaps.

    Days with no sales still exist, so they can still count in analytics.
    """
    days = pd.date_range(pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize(), freq='D')
    iso = days.isocalendar()
    return pd.DataFrame(
        {
            'date_key': days.strftime('%Y%m%d').astype(int),
            'full_date': days.strftime('%Y-%m-%d'),
            'year': days.year,
            'quarter': days.quarter,
            'month': days.month,
            'month_name': days.strftime('%B'),
            'year_month': days.strftime('%Y-%m'),
            'day': days.day,
            'day_of_week': days.strftime('%A'),
            'day_of_week_num': days.day_of_week + 1,
            'iso_week': iso['week'].astype(int).to_numpy(),
            'is_weekend': (days.day_of_week >= 5).astype(int),
        }
    )


def _with_key(df: pd.DataFrame, key_name: str, order_by: str) -> pd.DataFrame:
    """Add a surrogate key 1..n, numbered in a stable order so reruns give identical keys."""
    out = df.sort_values(order_by).reset_index(drop=True).copy()
    out.insert(0, key_name, range(1, len(out) + 1))
    return out


def build_fact_sales(transactions: pd.DataFrame, store_keys: dict, product_keys: dict) -> pd.DataFrame:
    """Swap the natural keys in clean transactions for dimension keys."""
    fact = pd.DataFrame(
        {
            'transaction_id': transactions['transaction_id'],
            'date_key': transactions['transaction_date'].dt.strftime('%Y%m%d').astype(int),
            'store_key': transactions['store_id'].map(store_keys),
            'product_key': transactions['product_id'].map(product_keys),
            'customer_id': transactions['customer_id'],
            'quantity': transactions['quantity'],
            'unit_price': transactions['unit_price'],
            'total_amount': transactions['total_amount'],
            'gross_amount': transactions['gross_amount'],
            'discount_amount': transactions['discount_amount'],
            'has_amount_discrepancy': transactions['has_amount_discrepancy'],
            'is_return': transactions['is_return'],
            'is_guest': transactions['is_guest'],
        }
    )
    if fact[['store_key', 'product_key']].isna().any().any():
        # Just in case an issue or bug has happened with the cleaner and those rows weren't already removed.
        raise ValueError('Transactions reference a store or product missing from the dimensions')
    return fact


def build_warehouse(
    db_path: str | Path, stores: pd.DataFrame, products: pd.DataFrame, transactions: pd.DataFrame
) -> dict:
    """Build a fresh warehouse from clean DataFrames. Returns the row count per table.

    The old file is deleted first, so re-running gives an identical database :)
    """
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    dim_store = _with_key(stores, 'store_key', 'store_id')
    dim_product = _with_key(products, 'product_key', 'product_id')
    dates = transactions['transaction_date']
    dim_date = build_dim_date(dates.min(), dates.max())
    fact = build_fact_sales(
        transactions,
        dict(zip(dim_store['store_id'], dim_store['store_key'], strict=True)),
        dict(zip(dim_product['product_id'], dim_product['product_key'], strict=True)),
    )

    conn = sqlite3.connect(db_path)
    try:
        create_schema(conn)
        for name, frame in [
            ('dim_date', dim_date),
            ('dim_store', dim_store),
            ('dim_product', dim_product),
            ('fact_sales', fact),
        ]:
            frame.to_sql(name, conn, if_exists='append', index=False)
        conn.commit()

        broken = conn.execute('PRAGMA foreign_key_check').fetchall()
        if broken:
            raise ValueError(f'Foreign key violations found: {broken[:5]}')
        return {
            name: conn.execute(f'SELECT COUNT(*) FROM {name}').fetchone()[0]
            for name in ('dim_date', 'dim_store', 'dim_product', 'fact_sales')
        }
    finally:
        conn.close()
