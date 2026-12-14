"""Run the whole pipeline:  python src/pipeline.py [--as-of YYYY-MM-DD|today]

raw CSVs -> profile -> clean -> load star schema -> analytics -> JSON files in output/
"""

from __future__ import annotations

import argparse
import json
import logging
import sqlite3
from pathlib import Path

import pandas as pd

from analytics import run_analytics
from cleaner import clean_all
from loader import build_warehouse
from profiler import profile

log = logging.getLogger('pipeline')

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / 'data' / 'raw'
OUTPUT_DIR = ROOT / 'output'

# Export date of the source data (also TODAY in scripts/seed_data.py). Rows after it are future-dated.
DEFAULT_AS_OF = '2026-06-02'


def read_raw(raw_dir: Path) -> dict:
    """Read the three raw CSVs. Never modifies the files."""
    return {
        'transactions': pd.read_csv(raw_dir / 'transactions.csv'),
        # read zip_code as text so '0938' keeps its leading zero
        'stores': pd.read_csv(raw_dir / 'stores.csv', dtype={'zip_code': str}),
        'products': pd.read_csv(raw_dir / 'products.csv'),
    }


def write_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, indent=2, default=str) + '\n')


def run(raw_dir: Path = RAW_DIR, output_dir: Path = OUTPUT_DIR, as_of: str = DEFAULT_AS_OF) -> dict:
    """Run every step and return a summary of row counts."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    as_of_ts = pd.Timestamp.today().normalize() if as_of == 'today' else pd.Timestamp(as_of)

    raw = read_raw(Path(raw_dir))
    log.info('Read %s', {name: len(df) for name, df in raw.items()})
    report = {name: profile(df, name, as_of=as_of_ts) for name, df in raw.items()}
    write_json(output_dir / 'profiling_report.json', report)
    log.info('Profiled raw data -> profiling_report.json')

    result = clean_all(raw['stores'], raw['products'], raw['transactions'], as_of=as_of_ts)
    write_json(output_dir / 'cleaning_log.json', result.issues)
    result.rejected.to_csv(output_dir / 'rejected_transactions.csv', index=False)
    log.info('Cleaned: %d issues logged, %d transactions rejected', len(result.issues), len(result.rejected))

    db_path = output_dir / 'warehouse.db'
    table_counts = build_warehouse(db_path, result.stores, result.products, result.transactions)
    log.info('Loaded warehouse.db %s', table_counts)

    conn = sqlite3.connect(db_path)
    try:
        answers = run_analytics(conn)
    finally:
        conn.close()
    write_json(output_dir / 'analytics.json', answers)
    log.info('Answered analytics questions -> analytics.json')

    return {
        'as_of': str(as_of_ts.date()),
        'raw_transaction_rows': len(raw['transactions']),
        'rejected_rows': len(result.rejected),
        'rejected_by_reason': result.rejected['reject_reason'].value_counts().sort_index().to_dict(),
        'warehouse_rows': table_counts,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description='Run the retail data pipeline.')
    parser.add_argument(
        '--as-of',
        default=DEFAULT_AS_OF,
        help=f"Date treated as 'today' for future-date checks (YYYY-MM-DD or 'today'). Default: {DEFAULT_AS_OF}",
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    summary = run(as_of=args.as_of)
    log.info(
        'Done (as of %s): %d raw rows, %d rejected %s, %d loaded. Outputs in %s',
        summary['as_of'],
        summary['raw_transaction_rows'],
        summary['rejected_rows'],
        summary['rejected_by_reason'],
        summary['warehouse_rows']['fact_sales'],
        OUTPUT_DIR,
    )


if __name__ == '__main__':
    main()
