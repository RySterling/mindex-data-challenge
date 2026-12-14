"""End-to-end test: run the real pipeline on the real raw files and check the results."""

import json
import sqlite3
from pathlib import Path

import pytest

from pipeline import run

RAW = Path(__file__).resolve().parent.parent / 'data' / 'raw'


@pytest.fixture(scope='module')
def result(tmp_path_factory):
    out = tmp_path_factory.mktemp('out')
    summary = run(raw_dir=RAW, output_dir=out, as_of='2026-06-02')
    return out, summary


def test_every_raw_row_is_either_loaded_or_rejected(result):
    out, summary = result
    assert summary['raw_transaction_rows'] == 505
    assert summary['rejected_rows'] == 31
    assert summary['warehouse_rows']['fact_sales'] == 505 - 31
    assert summary['rejected_by_reason'] == {
        'exact_duplicate': 15,
        'future_dated': 3,
        'unknown_product': 3,
        'unknown_store': 5,
        'zero_quantity': 5,
    }


def test_warehouse_has_clean_dimensions(result):
    out, _ = result
    conn = sqlite3.connect(out / 'warehouse.db')
    assert conn.execute('PRAGMA foreign_key_check').fetchall() == []
    assert conn.execute('SELECT COUNT(*) FROM dim_store').fetchone()[0] == 15  # S007 appeared twice
    assert conn.execute('SELECT COUNT(*) FROM dim_product').fetchone()[0] == 30
    assert conn.execute('SELECT COUNT(*) FROM dim_date').fetchone()[0] == 89  # 2026-03-05 .. 2026-06-01
    assert conn.execute("SELECT COUNT(*) FROM dim_store WHERE region IS NULL OR region = ''").fetchone()[0] == 0
    assert conn.execute('SELECT COUNT(*) FROM fact_sales WHERE is_return = 1').fetchone()[0] == 30
    assert conn.execute('SELECT COUNT(*) FROM fact_sales WHERE has_amount_discrepancy = 1').fetchone()[0] == 20
    assert conn.execute('SELECT ROUND(SUM(total_amount), 2) FROM fact_sales').fetchone()[0] == 158044.29
    conn.close()


def test_profiling_report_describes_the_raw_problems(result):
    out, _ = result
    report = json.loads((out / 'profiling_report.json').read_text())
    tx = report['transactions']
    assert tx['row_count'] == 505 and tx['duplicate_rows'] == 15
    assert tx['columns']['total_amount']['text_formatted_count'] == 25
    assert tx['columns']['transaction_date']['future_date_count'] == 3
    assert tx['columns']['customer_id']['null_count'] == 40
    assert report['products']['columns']['unit_price']['zero_count'] == 1
    assert report['stores']['columns']['region']['null_count'] == 2


def test_analytics_file_answers_all_five_questions(result):
    out, _ = result
    answers = json.loads((out / 'analytics.json').read_text())
    assert len(answers['q1_top_stores_by_net_revenue']['stores']) == 5
    assert answers['q1_top_stores_by_net_revenue']['window_end'] == '2026-06-01'
    assert len(answers['q3_return_rate_by_store']) == 15
    assert {r['region'] for r in answers['q4_avg_transaction_value_by_region']} == {
        'Northeast',
        'South',
        'Midwest',
        'West',
    }
    assert len(answers['q5_top_customers_by_lifetime_spend']) == 10
    assert answers['q5_top_customers_by_lifetime_spend'][0]['customer_id'] == 'CUST0213'


def test_running_twice_gives_identical_results(tmp_path):
    first, second = tmp_path / 'a', tmp_path / 'b'
    run(raw_dir=RAW, output_dir=first)
    run(raw_dir=RAW, output_dir=second)
    run(raw_dir=RAW, output_dir=second)  # a second run on the same folder must not add rows

    def dump(folder):
        conn = sqlite3.connect(folder / 'warehouse.db')
        rows = conn.execute('SELECT * FROM fact_sales ORDER BY transaction_id').fetchall()
        conn.close()
        return rows

    assert dump(first) == dump(second)
    for name in ('analytics.json', 'profiling_report.json', 'cleaning_log.json'):
        assert (first / name).read_text() == (second / name).read_text()


def test_raw_files_are_not_modified(tmp_path):
    before = {p.name: p.read_bytes() for p in RAW.glob('*.csv')}
    run(raw_dir=RAW, output_dir=tmp_path)
    assert before == {p.name: p.read_bytes() for p in RAW.glob('*.csv')}


def test_as_of_date_decides_what_counts_as_future(tmp_path):
    summary = run(raw_dir=RAW, output_dir=tmp_path, as_of='2026-06-30')
    assert 'future_dated' not in summary['rejected_by_reason']  # the 3 late-June rows now load
    assert summary['warehouse_rows']['fact_sales'] == 474 + 3
