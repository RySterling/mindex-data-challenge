import sqlite3

import pytest
from conftest import make_products, make_stores, make_transactions

from loader import build_dim_date, build_fact_sales, build_warehouse


def test_dim_date_has_every_day_with_no_gaps():
    dim = build_dim_date('2026-02-26', '2026-03-02')
    assert list(dim['full_date']) == ['2026-02-26', '2026-02-27', '2026-02-28', '2026-03-01', '2026-03-02']
    assert dim['date_key'].is_unique
    assert dim.loc[dim['full_date'] == '2026-02-28', 'day_of_week'].item() == 'Saturday'
    assert dim.loc[dim['full_date'] == '2026-02-28', 'is_weekend'].item() == 1
    assert dim.loc[dim['full_date'] == '2026-03-02', 'day_of_week_num'].item() == 1  # Monday


def test_warehouse_row_counts_and_keys(warehouse_conn):
    counts = {
        t: warehouse_conn.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]
        for t in ('dim_date', 'dim_store', 'dim_product', 'fact_sales')
    }
    assert counts == {'dim_date': 55, 'dim_store': 2, 'dim_product': 2, 'fact_sales': 6}  # Jan 15 - Mar 10
    assert warehouse_conn.execute('PRAGMA foreign_key_check').fetchall() == []


def test_fact_rows_point_at_the_right_dimension_rows(warehouse_conn):
    row = warehouse_conn.execute("""
        SELECT s.store_id, p.product_id, d.full_date
        FROM fact_sales f JOIN dim_store s USING (store_key) JOIN dim_product p USING (product_key)
        JOIN dim_date d USING (date_key) WHERE f.transaction_id = 'T3'""").fetchone()
    assert row == ('S2', 'P2', '2026-02-20')


def test_database_rejects_a_return_flag_that_disagrees_with_quantity(warehouse_conn):
    warehouse_conn.execute('PRAGMA foreign_keys = ON')
    with pytest.raises(sqlite3.IntegrityError):
        warehouse_conn.execute("UPDATE fact_sales SET is_return = 1 WHERE transaction_id = 'T1'")


def test_database_rejects_a_fact_row_with_an_unknown_store(warehouse_conn):
    warehouse_conn.execute('PRAGMA foreign_keys = ON')
    with pytest.raises(sqlite3.IntegrityError):
        warehouse_conn.execute("UPDATE fact_sales SET store_key = 999 WHERE transaction_id = 'T1'")


def test_build_fact_sales_refuses_unknown_keys():
    tx = make_transactions()
    with pytest.raises(ValueError):
        build_fact_sales(tx, store_keys={'S1': 1}, product_keys={'P1': 1, 'P2': 2})


def test_rebuilding_gives_the_same_database(tmp_path):
    db = tmp_path / 'w.db'
    for _ in range(2):
        build_warehouse(db, make_stores(), make_products(), make_transactions())
    conn = sqlite3.connect(db)
    assert conn.execute('SELECT COUNT(*) FROM fact_sales').fetchone()[0] == 6
    conn.close()
