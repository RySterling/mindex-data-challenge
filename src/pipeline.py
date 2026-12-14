"""Run the whole pipeline:  python src/pipeline.py

Currently wired up through profiling. Add each step as you finish it.
"""
import json
from pathlib import Path

import pandas as pd

from profiler import profile

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / 'data' / 'raw'
OUT = ROOT / 'output'


def read_raw() -> dict:
    """Read the three raw CSVs. Never modify the files in data/raw/."""
    return {
        'transactions': pd.read_csv(RAW / 'transactions.csv'),
        # zip_code must be read as text, or pandas turns '0938' into the number 938
        'stores': pd.read_csv(RAW / 'stores.csv', dtype={'zip_code': str}),
        'products': pd.read_csv(RAW / 'products.csv'),
    }


def main() -> None:
    OUT.mkdir(exist_ok=True)
    raw = read_raw()

    # Step 1: profile the raw data
    report = {name: profile(df, name) for name, df in raw.items()}
    (OUT / 'profiling_report.json').write_text(json.dumps(report, indent=2))
    print('Wrote output/profiling_report.json')

    # Step 2 TODO: clean   -> clean_transactions / clean_stores / clean_products
    # Step 3 TODO: load    -> build_warehouse(OUT / 'warehouse.db', ...)
    # Step 4 TODO: analyze -> run_analytics(conn), write output/analytics.json


if __name__ == '__main__':
    main()
