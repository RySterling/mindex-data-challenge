"""Part 4: Analytics, answered with SQL against the warehouse (will say the same in README but
I use SQL quite simply because I'm more experienced and comfortable with it, personal preference).

Revenue is always total_amount (money that changed hands); returns are negative rows,
so they reduce revenue. Money is rounded to 2 decimals in the output only.
"""

from __future__ import annotations

import sqlite3

RETURN_RATE_THRESHOLD = 0.10
TOP_STORES = 5
TOP_CUSTOMERS = 10
WINDOW_DAYS = 30


def _rows(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> list:
    cursor = conn.execute(sql, params)
    names = [col[0] for col in cursor.description]
    return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]


def top_stores_by_net_revenue(conn: sqlite3.Connection, n: int = TOP_STORES, window_days: int = WINDOW_DAYS) -> dict:
    """Q1: Top N stores by net revenue in the most recent `window_days` days of the data.
    The direct question in the challenge of course is "top 5 stores in the last 30 days",
    but I made it a bit more flexible with parameters :)

    The window ends on the latest transaction date in the warehouse (not today's date) and
    includes that day: for 30 days that is the latest date and the 29 days before it.
    """
    bounds = conn.execute(
        'SELECT MAX(d.full_date), date(MAX(d.full_date), ?) '
        'FROM fact_sales f JOIN dim_date d ON d.date_key = f.date_key',
        (f'-{window_days - 1} days',),
    ).fetchone()
    window_end, window_start = bounds
    stores = _rows(
        conn,
        """
        SELECT s.store_id, s.store_name,
               ROUND(SUM(f.total_amount), 2) AS net_revenue,
               COUNT(*)                      AS transaction_count
        FROM fact_sales f
        JOIN dim_date  d ON d.date_key  = f.date_key
        JOIN dim_store s ON s.store_key = f.store_key
        WHERE d.full_date BETWEEN ? AND ?
        GROUP BY s.store_key
        ORDER BY net_revenue DESC, s.store_id
        LIMIT ?""",
        (window_start, window_end, n),
    )
    return {'window_start': window_start, 'window_end': window_end, 'stores': stores}


def monthly_revenue_change_by_category(conn: sqlite3.Connection) -> list:
    """Q2: Month-over-month net revenue change (%) by product category.

    Builds a full category x month grid first so a month with no sales counts as 0 instead of being
    skipped. Cheeky trap hidden there in the question!
    Months that the data covers only partly are flagged with is_partial_month so month-to-month comparisons
    can be ignored if desired/when heavily skewing the analytics.
    """
    return _rows(
        conn,
        """
        WITH months AS (
            SELECT year_month,
                   COUNT(*) AS days_in_data,
                   CAST(strftime('%d', date(year_month || '-01', '+1 month', '-1 day')) AS INTEGER)
                       AS days_in_month
            FROM dim_date GROUP BY year_month
        ),
        grid AS (
            SELECT c.category, m.year_month, m.days_in_data, m.days_in_month
            FROM (SELECT DISTINCT category FROM dim_product) c CROSS JOIN months m
        ),
        revenue AS (
            SELECT p.category, d.year_month, SUM(f.total_amount) AS net_revenue
            FROM fact_sales f
            JOIN dim_date    d ON d.date_key    = f.date_key
            JOIN dim_product p ON p.product_key = f.product_key
            GROUP BY p.category, d.year_month
        ),
        monthly AS (
            SELECT g.category, g.year_month,
                   COALESCE(r.net_revenue, 0) AS net_revenue,
                   g.days_in_data < g.days_in_month AS is_partial_month,
                   LAG(COALESCE(r.net_revenue, 0)) OVER w        AS prev_net_revenue,
                   LAG(g.days_in_data < g.days_in_month) OVER w  AS prev_is_partial
            FROM grid g
            LEFT JOIN revenue r ON r.category = g.category AND r.year_month = g.year_month
            WINDOW w AS (PARTITION BY g.category ORDER BY g.year_month)
        )
        SELECT category,
               year_month                       AS month,
               ROUND(net_revenue, 2)            AS net_revenue,
               ROUND(prev_net_revenue, 2)       AS prev_month_net_revenue,
               CASE WHEN prev_net_revenue IS NULL OR prev_net_revenue = 0 THEN NULL
                    ELSE ROUND((net_revenue - prev_net_revenue) * 100.0 / ABS(prev_net_revenue), 2)
               END                              AS pct_change,
               is_partial_month,
               COALESCE(prev_is_partial, 0)     AS prev_is_partial_month
        FROM monthly
        ORDER BY category, year_month""",
    )


def return_rate_by_store(conn: sqlite3.Connection, threshold: float = RETURN_RATE_THRESHOLD) -> list:
    """Q3: Return transactions / all transactions per store, flagged when above the threshold.
    This one was nice and simple!
    """
    return _rows(
        conn,
        """
        SELECT s.store_id, s.store_name,
               COALESCE(SUM(f.is_return), 0)  AS return_transactions,
               COUNT(f.transaction_id)        AS total_transactions,
               ROUND(1.0 * COALESCE(SUM(f.is_return), 0) / NULLIF(COUNT(f.transaction_id), 0), 4) AS return_rate,
               CASE WHEN 1.0 * COALESCE(SUM(f.is_return), 0) / NULLIF(COUNT(f.transaction_id), 0) > ?
                    THEN 1 ELSE 0 END         AS exceeds_threshold
        FROM dim_store s
        LEFT JOIN fact_sales f ON f.store_key = s.store_key
        GROUP BY s.store_key
        ORDER BY return_rate DESC, s.store_id""",
        (threshold,),
    )


def avg_transaction_value_by_region(conn: sqlite3.Connection) -> list:
    """Q4: Average transaction value by region, excluding return transactions.
    Also a nice and simple one; when accounting for and fixing those missing regions at least :)
    """
    return _rows(
        conn,
        """
        SELECT s.region,
               ROUND(AVG(f.total_amount), 2) AS avg_transaction_value,
               COUNT(*)                      AS transaction_count
        FROM fact_sales f
        JOIN dim_store s ON s.store_key = f.store_key
        WHERE f.is_return = 0
        GROUP BY s.region
        ORDER BY avg_transaction_value DESC, s.region""",
    )


def top_customers_by_lifetime_spend(conn: sqlite3.Connection, n: int = TOP_CUSTOMERS) -> list:
    """Q5: Top N identified customers by lifetime spend. Guest purchases are excluded.

    Ranked by net_spend (purchases minus refunds). The other columns are shown so the ranking can
    be judged: gross_spend and purchase_count cover purchases only, and avg_order_value is
    gross_spend / purchase_count.
    """
    return _rows(
        conn,
        """
        SELECT customer_id,
               ROUND(SUM(total_amount), 2)                                          AS net_spend,
               ROUND(SUM(CASE WHEN is_return = 0 THEN total_amount ELSE 0 END), 2)  AS gross_spend,
               SUM(CASE WHEN is_return = 0 THEN 1 ELSE 0 END)                       AS purchase_count,
               SUM(is_return)                                                       AS return_count,
               ROUND(SUM(CASE WHEN is_return = 0 THEN total_amount ELSE 0 END) * 1.0
                     / NULLIF(SUM(CASE WHEN is_return = 0 THEN 1 ELSE 0 END), 0), 2) AS avg_order_value
        FROM fact_sales
        WHERE is_guest = 0
        GROUP BY customer_id
        ORDER BY net_spend DESC, customer_id
        LIMIT ?""",
        (n,),
    )


def run_analytics(conn: sqlite3.Connection) -> dict:
    """Run all five questions and return one dict ready for analytics.json."""
    return {
        'q1_top_stores_by_net_revenue': top_stores_by_net_revenue(conn),
        'q2_monthly_revenue_change_by_category': monthly_revenue_change_by_category(conn),
        'q3_return_rate_by_store': return_rate_by_store(conn),
        'q4_avg_transaction_value_by_region': avg_transaction_value_by_region(conn),
        'q5_top_customers_by_lifetime_spend': top_customers_by_lifetime_spend(conn),
    }
