"""Run the whole pipeline:  python src/pipeline.py

Currently wired up through profiling. Each later step is added as it is built.
"""

import json
from pathlib import Path

import pandas as pd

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


if __name__ == '__main__':
    main()
