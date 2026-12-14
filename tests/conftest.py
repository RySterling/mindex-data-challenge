"""Shared test helpers: tiny hand-built tables with answers you can check by hand."""

import pandas as pd
import pytest

from loader import build_warehouse


def make_stores():
    return pd.DataFrame(
        [
            ('S1', 'Alpha', 'Rochester', 'NY', '14604', 1, 'Northeast', 'source', '2010-01-01'),
            ('S2', 'Beta', 'Portland', 'OR', '97220', 1, 'West', 'inferred_from_state', '2012-01-01'),
        ],
        columns=[
            'store_id',
            'store_name',
            'city',
            'state',
            'zip_code',
            'zip_is_valid',
            'region',
            'region_source',
            'opened_date',
        ],
    )


def make_products():
    return pd.DataFrame(
        [
            ('P1', 'Shirt', 'Apparel', 'source', 'SUP1', 100.0, 'catalog', ''),
            ('P2', 'Phone', 'Electronics', 'source', 'SUP2', 200.0, 'catalog', ''),
        ],
        columns=[
            'product_id',
            'product_name',
            'category',
            'category_source',
            'supplier_id',
            'list_price',
            'price_source',
            'price_note',
        ],
    )


def make_transactions():
    """Six transactions. Expected answers (worked out by hand) are in test_analytics.py."""
    rows = [
        # id,  date,         store, prod, customer, qty, total
        ('T1', '2026-01-15', 'S1', 'P1', 'C1', 1, 100.0),
        ('T2', '2026-02-10', 'S1', 'P1', 'C1', 2, 150.0),
        ('T3', '2026-02-20', 'S2', 'P2', 'C2', 1, 200.0),
        ('T4', '2026-03-05', 'S1', 'P1', 'C1', -1, -50.0),  # a return
        ('T5', '2026-03-10', 'S2', 'P2', None, 1, 300.0),  # guest purchase
        ('T6', '2026-03-10', 'S2', 'P2', 'C2', 1, 100.0),
    ]
    df = pd.DataFrame(
        rows,
        columns=[
            'transaction_id',
            'transaction_date',
            'store_id',
            'product_id',
            'customer_id',
            'quantity',
            'total_amount',
        ],
    )
    df['transaction_date'] = pd.to_datetime(df['transaction_date'])
    df['unit_price'] = (df['total_amount'] / df['quantity']).abs()
    df['gross_amount'] = df['total_amount']
    df['discount_amount'] = 0.0
    df['has_amount_discrepancy'] = 0
    df['is_return'] = (df['quantity'] < 0).astype(int)
    df['is_guest'] = df['customer_id'].isna().astype(int)
    return df


@pytest.fixture
def warehouse_conn(tmp_path):
    """An open connection to a small warehouse built by the real loader."""
    import sqlite3

    db = tmp_path / 'tiny.db'
    build_warehouse(db, make_stores(), make_products(), make_transactions())
    conn = sqlite3.connect(db)
    yield conn
    conn.close()
