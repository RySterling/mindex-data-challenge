"""Part 3: Build the SQLite warehouse."""
import sqlite3
from pathlib import Path

SCHEMA_PATH = Path(__file__).resolve().parent / 'schema.sql'


def create_schema(conn: sqlite3.Connection) -> None:
    """Create all tables from schema.sql."""
    conn.execute('PRAGMA foreign_keys = ON')  # SQLite ignores foreign keys unless you ask
    conn.executescript(SCHEMA_PATH.read_text())


def build_warehouse(db_path: Path, stores, products, transactions) -> None:
    """Create a fresh warehouse.db from CLEAN DataFrames.

    Re-runnable: deletes any existing database first, so running twice gives the same result.
    """
    db_path = Path(db_path)
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(db_path)
    try:
        create_schema(conn)
        # TODO: build and load dim_date (every date in the transaction window)
        # TODO: load dim_store and dim_product (generate the surrogate keys)
        # TODO: look up the keys, then load fact_sales
        #   Hint: df.to_sql('table_name', conn, if_exists='append', index=False)
        conn.commit()
    finally:
        conn.close()
