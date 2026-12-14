# Mindex Data Engineer Code Challenge: Retail Data Pipeline

A small, production-minded pipeline that takes three raw CSV exports from a client's legacy retail
systems, profiles them, cleans them, loads them into a SQLite star schema, and answers five business
questions with SQL.

```
raw CSVs ──► profile ──► clean ──► load (star schema) ──► analytics
```

## Running it

Requires Python 3.10+.

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1          # Windows PowerShell
# source .venv/bin/activate         # macOS / Linux
pip install -r requirements.txt

python src/pipeline.py              # as-of date 2026-06-02 (the export date)
python src/pipeline.py --as-of today
pytest tests/
```

Every run rebuilds everything from the raw files, so running it twice gives identical results.

### Outputs (written to `output/`, not committed)

| File | What it is |
|---|---|
| `profiling_report.json` | Part 1: quality profile of each raw file |
| `cleaning_log.json` | Part 2: every issue found, with count, decision and rationale (the table below) |
| `rejected_transactions.csv` | Every transaction that was not loaded, with a reason code and a plain-English explanation |
| `warehouse.db` | Part 3: the SQLite star schema |
| `analytics.json` | Part 4: answers to the five questions |

### The as-of date

The challenge asks for future dates "relative to today". Read literally, that would be the real
current date, and against that date nothing in this data is in the future, so a real problem would
be hidden. The data was exported on **2026-06-02** (it covers 2026-03-05 to 2026-06-01, and the
seed script uses that date as "today"), so the pipeline and overall challenge treats 2026-06-02 as "today" by default.
I made the date a parameter though, not hard-coded. The `profile()` function defaults to the real current date when no
parameter date is given, and `--as-of today` or `--as-of YYYY-MM-DD` runs the pipeline against any other date.

## Architecture

```
data/raw/*.csv  (never modified)
      │
      ▼
 profiler.py ─────────────► output/profiling_report.json
      │
      ▼
 cleaner.py ──────────────► output/cleaning_log.json
      │                     output/rejected_transactions.csv
      ▼
 loader.py + schema.sql ──► output/warehouse.db   (star schema)
      │
      ▼
 analytics.py (SQL) ──────► output/analytics.json

 dates.py    shared date parsing (used by the profiler and the cleaner)
 regions.py  US state → Census region lookup (used by the cleaner) to fix stores without a proper region set
 pipeline.py runs every step in order
```

| File | Responsibility |
|---|---|
| `src/profiler.py` | `profile(df, name, as_of)`: a reusable quality summary for any DataFrame. It never relies on column names; it inspects the values. |
| `src/dates.py` | Reads the three date formats in the data. The separator decides the format: slash means month first, dash means day first. |
| `src/regions.py` | All 50 states plus DC mapped to their US Census region. |
| `src/cleaner.py` | One small function per data issue. Every decision is logged, and nothing is dropped silently. |
| `src/schema.sql` | The star schema, in plain SQL. |
| `src/loader.py` | Builds the dimensions and the fact table and loads them into SQLite. |
| `src/analytics.py` | The five business questions, one SQL query each. |
| `src/pipeline.py` | Runs everything; the `--as-of` option and logging live here. |

## Data quality findings

Profiling runs on the **raw** data, so the report shows the problems as they arrived. These are the
issues I found and what I decided to do with each one.

| Issue | File | Count | Decision | Rationale |
|---|---|---|---|---|
| Exact duplicate rows | transactions.csv | 15 | Removed the repeats, kept the first; saved in the rejected file | Identical in every column, including the transaction ID, so the same sale was exported twice. Keeping both would count the revenue twice. |
| Mixed date formats (`MM/DD/YYYY`, `DD-MM-YYYY`) | transactions.csv | 20 | Standardized to ISO dates. Slash means month first, dash means day first | The data itself supports this: no slash date has a first part above 12, and no dash date has a second part above 12. 6 of the 20 could be read either way, and read this way, all of them land inside the data window. |
| Amounts stored as text with `$` or `,` | transactions.csv | 25 | Stripped the formatting and converted to numbers | The values were right; only the formatting was wrong. |
| `total_amount` lower than quantity × unit price | transactions.csv | 20 | Kept the total as recorded; flagged `has_amount_discrepancy` and stored `discount_amount` | `total_amount` is the money that actually changed hands, so revenue uses it. These look like undocumented discounts (5–20% lower). Recalculating them would invent revenue; the client should confirm. |
| Zero-quantity transactions | transactions.csv | 5 | Rejected | No goods and no money moved. They aren't sales or returns, and they would distort counts, averages and return rates. |
| Dated after the as-of date | transactions.csv | 3 | Rejected, with an explanation in the rejected file | A sale probably happened, but a transaction can't be dated after the export, so its date can't be trusted. Loading it would put revenue in the wrong period. The rows ($713.56) are kept so the client can look them up by transaction ID, correct the dates, and re-run. |
| `store_id` not in stores.csv (S016–S019) | transactions.csv | 5 | Rejected; saved in the rejected file | There's no store or region to attribute the revenue to. The client can add the stores and re-run. |
| `product_id` not in products.csv (P031, P032) | transactions.csv | 3 | Rejected; saved in the rejected file | There's no product or category to join to. |
| Returns (negative quantity and amount) | transactions.csv | 30 | Kept as negative rows with `is_return = 1` | Returns are real, and they reduce net revenue. Keeping them as their own rows keeps every transaction auditable. |
| Missing `customer_id` | transactions.csv | 40 | Kept; `customer_id` stays NULL with `is_guest = 1` | These are guest purchases, which are real revenue. They are only left out of customer-level analysis (question 5). |
| Same store ID twice with different names (S007) | stores.csv | 1 | Kept the first row ("Downtown Rochester") | Same ID, city, zip and opening date, so it's one store with an inconsistent name. The data can't say which name is right; the client should confirm. |
| Malformed zip code (S003: `0938`) | stores.csv | 1 | Set the zip to NULL, flagged `zip_is_valid = 0`, kept the store | Padding it to `00938` would make it a different (Puerto Rico) zip code, so it can't be repaired from the data. No analysis uses zip codes, so the store stays. |
| Missing region (S013, S014 in Portland, OR) | stores.csv | 2 | Filled from the state using US Census regions; recorded in `region_source` | Region is needed for question 4, and the state determines the Census region. OR is in the West, which matches how the file already labels WA. Every filled value is marked as inferred. |
| Exact duplicate product row (P012) | products.csv | 1 | Dropped the repeat | Identical in every column, so nothing is lost. |
| Product with two catalog prices (P005) | products.csv | 1 | Kept the price customers were actually charged (141.61); explained in `price_note` | The catalog has no effective dates, so it can't say which price is current. All 20 sales of P005 were at 141.61, so the sales history settles it. |
| Product with catalog price 0.00 (P027) | products.csv | 1 | Treated 0.00 as missing and filled it with the price charged in sales (195.34); `price_source = observed_sales` | A 0.00 price would make any price comparison wrong. All 19 sales used one consistent price, so filling it is well supported. Leaving it NULL was the alternative. |
| Missing product category | products.csv | 5 | Inferred from the supplier; recorded in `category_source` | Every supplier that has known categories sells exactly one category, so the supplier identifies the category. A product that can't be inferred would be labeled `Uncategorized` rather than dropped. The client should confirm. |

The cleaner also checks for the same transaction ID on two *different* rows. This data has none, but
the check is there so a future file would be caught and reported instead of breaking the load.

**Rejected rows** (31 of 505) go to `output/rejected_transactions.csv`, each with a `reject_reason`
code and a `reject_detail` sentence. Every raw row ends up either loaded or rejected: 474 + 31 = 505.

## Schema design

```
                 dim_date
                    │
   dim_store ── fact_sales ── dim_product
```

**Grain:** `fact_sales` has one row per transaction, sales and returns together.

| Table | Rows | Key | Notes |
|---|---|---|---|
| `dim_date` | 89 | `date_key` (e.g. `20260405`) | Every calendar day from the first to the last loaded sale, generated rather than collected, so days with no sales still exist. Includes `year_month` and `is_weekend`. |
| `dim_store` | 15 | `store_key` (surrogate) | `store_id` kept as a unique natural key. `zip_is_valid` and `region_source` record what cleaning did. |
| `dim_product` | 30 | `product_key` (surrogate) | `product_id` kept as a unique natural key. `list_price`, `price_source`, `price_note` and `category_source` record what cleaning did. |
| `fact_sales` | 474 | `transaction_id` | Foreign keys to all three dimensions; `quantity`, `unit_price` (the price actually charged), `total_amount`, `gross_amount`, `discount_amount`; flags `is_return`, `is_guest`, `has_amount_discrepancy`. |

**Key decisions**

- **Surrogate keys.** The source IDs were messy (S007 appeared twice with different names), so the
  warehouse generates its own integer keys and keeps the source IDs as unique columns for
  traceability. Keys are numbered in sorted ID order, so they are the same on every run.
- **The database enforces the rules.** Foreign keys are switched on (SQLite has them off by
  default), flags must be 0 or 1, quantity can't be 0, and a `CHECK` makes `is_return` agree with a
  negative quantity. The loader also runs `PRAGMA foreign_key_check` after loading.
- **Full rebuild on every run.** The old database is deleted first, which keeps runs simple and
  repeatable at this size (see Productionizing for how this would change).

**What the challenge asked me to explain:**

- **Products with more than one price:** `dim_product.list_price` holds one resolved catalog price,
  chosen from the sales history, with `price_source` and `price_note` explaining how. The price
  actually paid lives on every `fact_sales` row, so revenue never depends on the catalog price.
- **Returns:** kept in `fact_sales` as negative rows (negative quantity and amount) with
  `is_return = 1`. Summing `total_amount` gives net revenue automatically. The data has no link from
  a return to its original sale, so returns stand on their own.
- **Records excluded:** 31 transactions, listed in the table above and saved in
  `rejected_transactions.csv`: 15 exact duplicates, 5 zero-quantity, 3 future-dated, 5 unknown
  stores, 3 unknown products. In a production database these would go to a quarantine table rather
  than a CSV (see below).

## Analytics

All five questions are answered in SQL against the warehouse (`src/analytics.py`).

**Why SQL instead of pandas:** I'm more experienced and comfortable with SQL, and I believe it's the right
tool here. The data already lives in a database, and these questions are joins, group-bys and window
functions, which is what SQL is built for. Most importantly for this role, the same queries would
move to Snowflake almost unchanged, so this is the smoothest path from a prototype like this to a
real Snowflake environment.

**Definitions used in every query:** revenue is `total_amount`, the money that changed hands.
Returns are negative rows, so they reduce revenue. Money is rounded to 2 decimals only in the output.

| # | Question | How it's answered | Result |
|---|---|---|---|
| 1 | Top 5 stores by net revenue, most recent 30 days | The window ends on the latest date **in the data** (2026-06-01), not today's date, and covers 30 days including that day (2026-05-03 to 2026-06-01). Returns are included as negatives. | S011 $7,342.43, S008 $6,770.08, S001 $5,865.13, S014 $4,979.12, S012 $4,938.18 |
| 2 | Month-over-month revenue change (%) by category | A category × month grid first, so a month with no sales counts as 0 instead of being skipped. `LAG()` gets the previous month per category. | See note below |
| 3 | Return rate by store, flag above 10% | Return transactions ÷ all transactions. Starts from `dim_store` so stores with no sales still appear. "Exceeds" means strictly greater than 10%. | Flagged: S015 15.4%, S006 12.5%, S008 11.6% |
| 4 | Average transaction value by region, excluding returns | Average `total_amount` of non-return rows, by region. | Northeast $389.05, South $384.49, Midwest $375.82, West $364.02 |
| 5 | Top 10 customers by lifetime spend, excluding guests | Ranked by **net** spend (purchases minus refunds). Transaction count and average order value count purchases only, so a return lowers spend but isn't counted as an order. | #1 CUST0213, $3,077.96 over 4 purchases |

**Note on question 2 (partial months):** the data starts on March 5 and ends on June 1, so March and
June are only partly covered. June has a single day of sales, so every category shows a drop of
roughly 95–100% in June. That's an artifact of the data window, not a real decline, and both
months are flagged with `is_partial_month` in the output. Comparisons between full months are
reliable. For example, April to May, Office Supplies fell 39.4% while every other category grew.

## Tests

67 `pytest` tests across 7 files. They check exact values worked out by hand, not just that the
code runs.

| File | Tests | Covers |
|---|---|---|
| `test_profiler.py` | 14 | Empty DataFrame, all-null column, money stored as text, zip codes staying text, date formats, future-date boundary, JSON-safe output |
| `test_dates.py` | 13 | Each format, impossible dates, the ambiguity rule (`05/05` is not ambiguous) |
| `test_regions.py` | 2 | All 50 states + DC; unknown codes |
| `test_cleaner.py` | 16 | Each transformation against small known inputs: duplicates, money parsing, discounts on sales and returns, rejection reasons and their order, store and product fixes |
| `test_loader.py` | 7 | No gaps in `dim_date`, keys, and that the database **rejects** bad rows (a contradicting return flag, an unknown store) |
| `test_analytics.py` | 8 | All five questions against a hand-built warehouse with known answers, including the 30-day window, partial months, and the strictly-greater-than threshold |
| `test_pipeline.py` | 7 | End-to-end on the real data: every row loaded or rejected, outputs complete, identical reruns, raw files untouched, the as-of date |

Lint and formatting: `ruff check src tests` and `ruff format` (config in `pyproject.toml`).

## How I would productionize this

- **ELT in Snowflake.** Land the raw files in Snowflake unchanged, then do the cleaning and modeling
  as SQL inside the warehouse (pushdown), for example as Matillion/Maia transformation jobs or dbt
  models. The rules in `cleaner.py` translate directly into SQL.
- **Orchestration.** Run each step as a scheduled job (Matillion/Maia, Airflow or Dagster), with
  dependencies, retries, and a run ID attached to every row loaded.
- **Incremental loads.** Instead of rebuilding everything, load only transactions newer than the
  last successful load (a high-water mark on date or ID) and `MERGE` them into `fact_sales`, so
  reruns never create duplicates. Store and product changes (like a store renaming) would become
  slowly changing dimensions (type 2) so history is kept.
- **A quarantine table for rejects.** Instead of a CSV, rejected rows would go to a table beside the
  warehouse, not attached to the star, since by definition they fail its rules. It would hold the
  raw values as text exactly as they arrived, the reason, the run ID, the load time, the source
  file, and a status (open, fixed, reloaded). Corrected rows go back through the pipeline like any
  other load.
- **Observability.** Log row counts per step for every run, and alert when the reject rate jumps
  (for example from 31 to 300 rows), which usually means the source changed. Run data quality checks
  (unique keys, not-null, foreign keys, freshness) on every load, and track them on a dashboard.
- **Configuration and CI.** Move the as-of date, thresholds and paths into configuration, and run
  `ruff` and `pytest` automatically on every push.

## What I would do with more time

- **Confirm my assumptions with the client:** the correct name for S007; whether the 20 lower totals
  are real discounts; P005's current price; the missing stores (S016–S019) and products (P031,
  P032); the correct dates for the 3 future-dated transactions; and the inferred categories.
- **"Unknown" dimension rows** as an alternative to rejecting unknown stores and products, so their
  revenue still counts in company totals while being excluded from store and product reports.
- **Input contracts:** validate the shape and types of each incoming file (for example with
  `pandera`) before cleaning starts, so a changed export fails fast with a clear message.
- **Link returns to their original sales** if the source system can provide it, to analyze return
  reasons and timing.
- **A full-months-only option** for question 2, so partial months can be excluded instead of only
  flagged.

## Use of AI

As the challenge allows, I used an AI assistant (Claude) to write most of the code and boilerplate.
I made the data decisions myself: what to drop, flag, keep, fill or reject, and why. I reviewed
every module, rewrote documentation in my own words, and approved each decision before it was
committed. This was done over hours and hours of workshopping and brainstorming alongside Claude for my vision of the project to be fully realized.
The commit history shows the project built step by step, one reviewed milestone at a time.

While AI tools and agents *can* make for a more efficient or even smarter dev/engineer
I am fully aware and cautious of the issues that can arise from their use both personally and professionally
and believe the human element within our industry is more important than ever and make my contributions with focus on detail, quality, and care.

## Final Notes

Finally I would just like to say thank you very much to the staff of Mindex for giving me this opportunity and providing me with this technical challenge and interview process.
I had a lot of fun working through all of this and I hope that we can meet and potentially work together soon!