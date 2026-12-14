"""Run the whole pipeline:  python src/pipeline.py

Currently wired up through analytics. Each later step is added as it is built.
"""

import json
import sqlite3
from pathlib import Path

import pandas as pd

from analytics import run_analytics
from cleaner import clean_all
from loader import build_warehouse
from profiler import profile

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / 'data' / 'raw'
OUTPUT_DIR = ROOT / 'output'

# Export date of the source data (also TODAY in scripts/seed_data.py). Rows after it are future-dated.
DEFAULT_AS_OF = '2026-06-02'


def read_raw(raw_dir: Path = RAW_DIR) -> dict:
    """Read the three raw CSVs. Never modifies the files."""
    return {
        'transactions': pd.read_csv(raw_dir / 'transactions.csv'),
        # read zip_code as text so '0938' keeps its leading zero
        'stores': pd.read_csv(raw_dir / 'stores.csv', dtype={'zip_code': str}),
        'products': pd.read_csv(raw_dir / 'products.csv'),
    }


def main() -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    raw = read_raw()

    report = {name: profile(df, name, as_of=DEFAULT_AS_OF) for name, df in raw.items()}
    (OUTPUT_DIR / 'profiling_report.json').write_text(json.dumps(report, indent=2) + '\n')
    print('Wrote output/profiling_report.json')

    result = clean_all(raw['stores'], raw['products'], raw['transactions'], as_of=DEFAULT_AS_OF)
    (OUTPUT_DIR / 'cleaning_log.json').write_text(json.dumps(result.issues, indent=2) + '\n')
    result.rejected.to_csv(OUTPUT_DIR / 'rejected_transactions.csv', index=False)
    print(f'Cleaned: {len(result.transactions)} transactions kept, {len(result.rejected)} rejected')
    print('Wrote output/cleaning_log.json and output/rejected_transactions.csv')

    table_counts = build_warehouse(OUTPUT_DIR / 'warehouse.db', result.stores, result.products, result.transactions)
    print(f'Loaded output/warehouse.db {table_counts}')

    conn = sqlite3.connect(OUTPUT_DIR / 'warehouse.db')
    try:
        answers = run_analytics(conn)
    finally:
        conn.close()
    (OUTPUT_DIR / 'analytics.json').write_text(json.dumps(answers, indent=2) + '\n')
    print('Wrote output/analytics.json')


if __name__ == '__main__':
    main()
