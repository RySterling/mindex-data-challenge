"""Analytics tests use the 6-row fixture in conftest.py. Every expected value was worked out by hand.

T1 2026-01-15 S1 P1 C1     100   (Apparel, Northeast)
T2 2026-02-10 S1 P1 C1     150
T3 2026-02-20 S2 P2 C2     200   (Electronics, West)
T4 2026-03-05 S1 P1 C1     -50   return
T5 2026-03-10 S2 P2 guest  300
T6 2026-03-10 S2 P2 C2     100
"""

from analytics import (
    avg_transaction_value_by_region,
    monthly_revenue_change_by_category,
    return_rate_by_store,
    top_customers_by_lifetime_spend,
    top_stores_by_net_revenue,
)


def test_q1_window_ends_on_latest_data_date_and_returns_reduce_revenue(warehouse_conn):
    result = top_stores_by_net_revenue(warehouse_conn)
    assert result['window_end'] == '2026-03-10'
    assert result['window_start'] == '2026-02-09'  # 30 days including the end date
    # T1 (Jan 15) is outside the window. S2 = 200 + 300 + 100; S1 = 150 - 50 (the return counts)
    assert [(s['store_id'], s['net_revenue'], s['transaction_count']) for s in result['stores']] == [
        ('S2', 600.0, 3),
        ('S1', 100.0, 2),
    ]


def test_q1_respects_the_limit(warehouse_conn):
    assert len(top_stores_by_net_revenue(warehouse_conn, n=1)['stores']) == 1


def test_q2_month_over_month_change_by_category(warehouse_conn):
    rows = {(r['category'], r['month']): r for r in monthly_revenue_change_by_category(warehouse_conn)}
    assert rows[('Apparel', '2026-01')]['pct_change'] is None  # no earlier month
    assert rows[('Apparel', '2026-02')]['pct_change'] == 50.0  # 100 -> 150
    assert rows[('Apparel', '2026-03')]['net_revenue'] == -50.0  # the return
    assert rows[('Apparel', '2026-03')]['pct_change'] == -133.33  # 150 -> -50
    assert rows[('Electronics', '2026-02')]['pct_change'] is None  # previous month was 0
    assert rows[('Electronics', '2026-03')]['pct_change'] == 100.0  # 200 -> 400
    assert len(rows) == 6  # 2 categories x 3 months


def test_q2_flags_partial_months(warehouse_conn):
    rows = {(r['category'], r['month']): r for r in monthly_revenue_change_by_category(warehouse_conn)}
    assert rows[('Apparel', '2026-01')]['is_partial_month'] == 1  # data starts Jan 15
    assert rows[('Apparel', '2026-02')]['is_partial_month'] == 0  # all 28 days
    assert rows[('Apparel', '2026-03')]['is_partial_month'] == 1  # data ends Mar 10
    assert rows[('Apparel', '2026-02')]['prev_is_partial_month'] == 1


def test_q3_return_rate_and_flag(warehouse_conn):
    rows = {r['store_id']: r for r in return_rate_by_store(warehouse_conn)}
    assert (rows['S1']['return_transactions'], rows['S1']['total_transactions']) == (1, 3)
    assert rows['S1']['return_rate'] == 0.3333 and rows['S1']['exceeds_threshold'] == 1
    assert rows['S2']['return_rate'] == 0.0 and rows['S2']['exceeds_threshold'] == 0


def test_q3_threshold_is_strictly_greater_than(warehouse_conn):
    # S1's rate is exactly 1/3, so a threshold of 1/3 must not flag it
    rows = {r['store_id']: r for r in return_rate_by_store(warehouse_conn, threshold=1 / 3)}
    assert rows['S1']['exceeds_threshold'] == 0


def test_q4_average_excludes_returns(warehouse_conn):
    rows = {r['region']: r for r in avg_transaction_value_by_region(warehouse_conn)}
    assert rows['Northeast']['avg_transaction_value'] == 125.0  # (100 + 150) / 2; the -50 return is excluded
    assert rows['Northeast']['transaction_count'] == 2
    assert rows['West']['avg_transaction_value'] == 200.0  # (200 + 300 + 100) / 3


def test_q5_customers_exclude_guests_and_net_out_returns(warehouse_conn):
    rows = top_customers_by_lifetime_spend(warehouse_conn)
    assert [r['customer_id'] for r in rows] == ['C2', 'C1']  # guest T5 (300) is not a customer
    c1 = rows[1]
    assert c1['net_spend'] == 200.0 and c1['gross_spend'] == 250.0
    assert (c1['purchase_count'], c1['return_count']) == (2, 1)
    assert c1['avg_order_value'] == 125.0  # 250 / 2 purchases
    assert rows[0]['net_spend'] == 300.0 and rows[0]['avg_order_value'] == 150.0
