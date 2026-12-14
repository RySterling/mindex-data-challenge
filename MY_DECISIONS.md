# My decisions so far (from the planning session, Sun 2026-12-13)

These are choices I made while planning the challenge out loud. They are my plan, not a finished solution. Claude Code: use this as context for coaching and for reviewing my work. Do not write the implementation unless I ask.

## Profiling (`profile(df, name, as_of=None)`)
- Takes a DataFrame and a name. Returns a dict, saved to `output/profiling_report.json`.
- Table-level: row count, column count, duplicate rows.
- Per column: dtype, null count, distinct count. Extra stats depend on type (numeric, date, text).
- Date columns: check the shape of the strings with a regex (dash and slash formats). Slash means month-first, dash means day-first.
- The "as of" date is a **parameter**, not hard-coded. The pipeline passes 2026-06-02. It is used to flag future-dated rows.

## Cleaning: transactions
- Exact duplicate rows: **drop**, and log the count and reason.
- Amounts with `$` or `,`: **strip** them and convert to numbers.
- Dates: **standardize to ISO** (YYYY-MM-DD).
- Totals lower than quantity x price: leaning toward **flag**, not fix (likely discounts).
- Zero-quantity rows: **remove**.
- Returns (negative quantity and total): **keep**, with a flag.
- Missing `customer_id`: treat as a guest purchase, **keep** with a flag.
- Unknown stores or products: send to a **separate rejected file**. It is a side file, not part of the star schema.
- Future-dated rows (after the as-of date): flag or reject (decide when coding).

## Cleaning: stores
- Duplicate store ID with different names: keep the first row, drop the other.
- Bad zip code: null the zip but **keep the store**, with a flag.
- Missing region: fill from a **state to Census region lookup dictionary**. Record the reasoning in the README.

## Cleaning: products
- Duplicate product row: drop it.
- Product with two prices: infer the price from what it actually sold at.
- Product with a 0.0 price: **fill from observed sales prices**. Mention the leave-empty alternative in the README.
- Missing categories: **infer from supplier**. Document the alternative and the client follow-up in the README.

## Schema (still to design)
- Star schema in SQLite: `dim_date`, `dim_store`, `dim_product`, `fact_sales` (one row per transaction).
- The fact table holds the foreign keys that point to the dimensions.
- `dim_date` is generated, not read from a CSV.

## Plan for tonight
1. Finish the profiler's numeric and date stats.
2. Cleaning functions, each with a logged issue (Issue | File | Count | Decision | Rationale).
3. Schema and loader.
4. Five analytics queries, tests, README.
