"""Part 2: Data cleaning.

Each issue has its own small function that takes a DataFrame and returns a new one.
Removed transaction rows are never dropped silently: they go to a rejected table with a reason.
Every decision is recorded in an IssueLog, which becomes output/cleaning_log.json.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from dates import ambiguous_date_mask, detect_date_formats, parse_dates
from regions import region_for_states

PRICE_TOLERANCE = 0.01

# Plain-English reason written next to every rejected transaction, for client follow-up.
REJECT_DETAILS = {
    'exact_duplicate': 'Exact copy of an earlier row; the first copy was loaded.',
    'conflicting_transaction_id': 'Reuses a transaction_id already loaded with different values.',
    'unparseable_value': 'Date or number could not be read.',
    'zero_quantity': 'Quantity is 0, so no goods or money moved.',
    'sign_mismatch': 'Quantity and total_amount have opposite signs.',
    'future_dated': (
        'Transaction date is after the export / as-of date ({as_of}), which is impossible. '
        'Excluded from analytics until the client confirms the correct date.'
    ),
    'unknown_store': 'store_id is not in stores.csv.',
    'unknown_product': 'product_id is not in products.csv.',
}

TRANSACTION_COLUMNS = [
    'transaction_id',
    'transaction_date',
    'store_id',
    'product_id',
    'customer_id',
    'quantity',
    'unit_price',
    'total_amount',
    'gross_amount',
    'discount_amount',
    'has_amount_discrepancy',
    'is_return',
    'is_guest',
]
STORE_COLUMNS = [
    'store_id',
    'store_name',
    'city',
    'state',
    'zip_code',
    'zip_is_valid',
    'region',
    'region_source',
    'opened_date',
]
PRODUCT_COLUMNS = [
    'product_id',
    'product_name',
    'category',
    'category_source',
    'supplier_id',
    'list_price',
    'price_source',
    'price_note',
]


@dataclass
class IssueLog:
    """One entry per data quality issue: the rows of the README findings table."""

    entries: list[dict] = field(default_factory=list)

    def add(self, issue: str, file: str, count: int, decision: str, rationale: str) -> None:
        if count:
            self.entries.append(
                {'issue': issue, 'file': file, 'count': int(count), 'decision': decision, 'rationale': rationale}
            )


@dataclass
class CleaningResult:
    stores: pd.DataFrame
    products: pd.DataFrame
    transactions: pd.DataFrame
    rejected: pd.DataFrame
    issues: list[dict]


# --- Transactions ---------------------------------------------------------------------------


def drop_exact_duplicates(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split off rows identical to an earlier row.

    Returns (kept, removed) so the removed rows can be logged in the rejected file
    in case they are needed for further review in the future.
    """
    is_copy = df.duplicated(keep='first')
    return df[~is_copy].copy(), df[is_copy].copy()


def drop_conflicting_ids(df: pd.DataFrame, id_col: str = 'transaction_id') -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split off later rows that reuse an ID with different content.

    Returns (kept, removed), again so the removed rows can be logged for review.
    """
    is_repeat = df.duplicated(subset=[id_col], keep='first')
    return df[~is_repeat].copy(), df[is_repeat].copy()


def parse_transaction_dates(df: pd.DataFrame, col: str = 'transaction_date') -> pd.DataFrame:
    """Convert mixed-format date strings to real date values (NaT where unparseable).

    Once parsed, every date is written out in ISO YYYY-MM-DD form.
    """
    return df.assign(**{col: parse_dates(df[col])})


def count_non_iso_dates(series: pd.Series) -> tuple[int, int]:
    """Return (dates not in ISO format, dates whose day/month order is ambiguous)."""
    values = series.dropna()
    non_iso = detect_date_formats(values) != 'iso'
    return int(non_iso.fillna(True).sum()), int(ambiguous_date_mask(values).sum())


def parse_money(series: pd.Series) -> tuple[pd.Series, int]:
    """Convert amounts like '$1,234.50' or '(12.00)' to floats.

    Returns (floats with NaN where unparseable, count of values that needed reformatting).
    The count is only used for reporting in the cleaning log.
    """
    if pd.api.types.is_numeric_dtype(series):
        return series.astype(float), 0
    text = series.astype('string').str.strip()
    formatted = text.str.contains(r'[$,()]', na=False)
    cleaned = text.str.replace(r'^\((.*)\)$', r'-\1', regex=True).str.replace(  # accounting negative
        r'[$,\s]', '', regex=True
    )
    return pd.to_numeric(cleaned, errors='coerce').astype(float), int(formatted.sum())


def add_amount_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Add gross_amount, discount_amount (positive = charged less) and has_amount_discrepancy."""
    gross = (df['quantity'] * df['unit_price']).round(2)
    discount = (gross.abs() - df['total_amount'].abs()).round(2)
    return df.assign(
        gross_amount=gross,
        discount_amount=discount,
        has_amount_discrepancy=(discount.abs() > PRICE_TOLERANCE).astype(int),
    )


def split_invalid_rows(
    df: pd.DataFrame,
    valid_store_ids: set,
    valid_product_ids: set,
    as_of: str | pd.Timestamp,
) -> tuple[pd.DataFrame, pd.Series]:
    """Find rows that cannot be loaded. Returns (kept rows, reason per removed row).

    An especially naughty (Merry Christmas) row that breaks several rules gets the first reason in the list below.
    """
    checks = {
        'unparseable_value': df[['transaction_date', 'quantity', 'unit_price', 'total_amount']].isna().any(axis=1),
        'zero_quantity': df['quantity'] == 0,
        'sign_mismatch': (df['quantity'] < 0) != (df['total_amount'] < 0),
        'future_dated': df['transaction_date'] > pd.Timestamp(as_of),
        'unknown_store': ~df['store_id'].isin(valid_store_ids),
        'unknown_product': ~df['product_id'].isin(valid_product_ids),
    }
    reasons = pd.Series(pd.NA, index=df.index, dtype='object')
    for reason, mask in checks.items():
        reasons[mask & reasons.isna()] = reason
    removed = reasons.notna()
    return df[~removed].copy(), reasons[removed]


def add_row_flags(df: pd.DataFrame) -> pd.DataFrame:
    """Add is_return (negative quantity) and is_guest (no customer ID) as 0/1 columns."""
    return df.assign(
        is_return=(df['quantity'] < 0).astype(int),
        is_guest=df['customer_id'].isna().astype(int),
    )


def observed_unit_prices(df: pd.DataFrame) -> dict:
    """Most common unit price charged per product, from sales only (ties go to the lower price).

    Used to find the real list price when the catalog is wrong: a product with two
    catalog prices (P005) or a catalog price of 0.00 (P027).
    """
    sales = df[df['quantity'] > 0]
    if sales.empty:
        return {}
    counts = sales.groupby(['product_id', 'unit_price']).size().reset_index(name='n')
    top = counts.sort_values(['product_id', 'n', 'unit_price'], ascending=[True, False, True])
    return top.drop_duplicates('product_id').set_index('product_id')['unit_price'].round(2).to_dict()


# --- Stores ---------------------------------------------------------------------------------


def clean_stores(stores: pd.DataFrame, log: IssueLog | None = None) -> pd.DataFrame:
    """De-dupe store IDs, null malformed zips, and fill missing regions from the state for those regional analytics!"""
    log = log if log is not None else IssueLog()
    out = stores.copy()
    text_cols = ['store_id', 'store_name', 'city', 'state']
    out[text_cols] = out[text_cols].apply(lambda col: col.astype('string').str.strip())

    repeated = out.duplicated(subset=['store_id'], keep='first')
    out = out[~repeated].copy()
    log.add(
        'Store ID listed twice with different names',
        'stores.csv',
        repeated.sum(),
        'Kept the first row for each store_id',
        'Same ID, city, zip and opening date, so it is one store. The correct name needs client confirmation.',
    )

    zips = out['zip_code'].astype('string').str.strip()
    valid_zip = zips.str.fullmatch(r'\d{5}').fillna(False).astype(bool)
    out['zip_code'] = zips.where(valid_zip, pd.NA)
    out['zip_is_valid'] = valid_zip.astype(int)
    log.add(
        'Malformed zip code (not 5 digits)',
        'stores.csv',
        (~valid_zip).sum(),
        'Set zip_code to NULL and flagged zip_is_valid = 0; store kept',
        'Padding with a zero would produce a different, wrong zip. No analysis uses zip codes.',
    )

    missing = out['region'].isna()
    inferred = region_for_states(out['state'])
    out['region_source'] = 'source'
    out.loc[missing & inferred.notna(), 'region_source'] = 'inferred_from_state'
    out['region'] = out['region'].fillna(inferred).fillna('Unknown')
    log.add(
        'Missing region',
        'stores.csv',
        missing.sum(),
        'Filled from the state using US Census regions; recorded in region_source',
        'Region is needed for analytics question 4, and state determines Census region.',
    )

    return out[STORE_COLUMNS].sort_values('store_id').reset_index(drop=True)


# --- Products -------------------------------------------------------------------------------


def clean_products(
    products: pd.DataFrame, observed_prices: dict | None = None, log: IssueLog | None = None
) -> pd.DataFrame:
    """Run the product cleaning steps below and return one clean row per product."""
    log = log if log is not None else IssueLog()
    out, removed = drop_exact_duplicates(products)
    log.add(
        'Exact duplicate product row',
        'products.csv',
        len(removed),
        'Dropped the repeat',
        'Identical in every column, so nothing is lost.',
    )

    out = _resolve_list_prices(out, observed_prices or {}, log)
    out = _infer_missing_categories(out, log)
    return out[PRODUCT_COLUMNS].sort_values('product_id').reset_index(drop=True)


def _choose_list_price(catalog_prices: list[float], charged: float | None) -> tuple[float | None, str, str]:
    """Pick one list price for a product. Returns (price, price_source, price_note)."""
    if len(catalog_prices) == 1:
        return catalog_prices[0], 'catalog', ''
    if len(catalog_prices) > 1:
        if charged in catalog_prices:
            return (
                charged,
                'catalog_confirmed_by_sales',
                (f'Catalog lists {catalog_prices}; kept {charged}, the price charged in sales.'),
            )
        return None, 'missing', f'Catalog lists {catalog_prices}; none matches the prices charged in sales.'
    if charged is not None:
        return charged, 'observed_sales', f'Catalog price 0.00 treated as missing; filled with {charged} from sales.'
    return None, 'missing', 'Catalog price 0.00 treated as missing; no sales to fill it from.'


def _resolve_list_prices(products: pd.DataFrame, observed: dict, log: IssueLog) -> pd.DataFrame:
    catalog = (
        products.assign(unit_price=products['unit_price'].astype(float).round(2))
        .query('unit_price > 0')
        .groupby('product_id')['unit_price']
        .agg(lambda prices: sorted(float(p) for p in prices.unique()))
    )
    out = products.drop_duplicates('product_id', keep='first').drop(columns='unit_price')
    choices = [_choose_list_price(catalog.get(pid, []), observed.get(pid)) for pid in out['product_id']]
    out[['list_price', 'price_source', 'price_note']] = pd.DataFrame(choices, index=out.index)

    conflicts = int(catalog.map(len).gt(1).sum())
    zero_priced = int((~out['product_id'].isin(catalog.index)).sum())
    log.add(
        'Product with two catalog prices',
        'products.csv',
        conflicts,
        'list_price = the catalog price customers were actually charged; explained in price_note',
        'No effective dates say which price is current, so the sales history settles it.',
    )
    log.add(
        'Product with catalog price 0.00',
        'products.csv',
        zero_priced,
        'Treated 0.00 as missing and filled list_price from the price charged in sales; price_source = observed_sales',
        'A 0.00 price would distort price comparisons. Leaving it NULL was the alternative; '
        'every sale used one consistent price, so filling it is well supported.',
    )
    return out


def _infer_missing_categories(products: pd.DataFrame, log: IssueLog) -> pd.DataFrame:
    out = products.copy()
    categories_per_supplier = out.dropna(subset=['category']).groupby('supplier_id')['category'].unique()
    supplier_category = {sup: cats[0] for sup, cats in categories_per_supplier.items() if len(cats) == 1}

    missing = out['category'].isna()
    inferred = out['supplier_id'].map(supplier_category)
    can_infer = missing & inferred.notna()
    cannot_infer = missing & ~can_infer
    out.loc[can_infer, 'category'] = inferred[can_infer]
    out.loc[cannot_infer, 'category'] = 'Uncategorized'
    out['category_source'] = 'source'
    out.loc[can_infer, 'category_source'] = 'inferred_from_supplier'
    out.loc[cannot_infer, 'category_source'] = 'unknown'
    log.add(
        'Missing product category',
        'products.csv',
        missing.sum(),
        'Inferred from the supplier; recorded in category_source',
        'Every supplier with known categories sells exactly one category. '
        "Products that cannot be inferred are labelled 'Uncategorized', not dropped.",
    )
    return out


# --- Full flow ------------------------------------------------------------------------------


def clean_all(
    raw_stores: pd.DataFrame,
    raw_products: pd.DataFrame,
    raw_transactions: pd.DataFrame,
    as_of: str | pd.Timestamp,
    log: IssueLog | None = None,
) -> CleaningResult:
    """Run every cleaning step. Returns clean tables, rejected rows, and the issue log."""
    log = log if log is not None else IssueLog()
    raw = raw_transactions
    rejected_reasons: list[pd.Series] = []

    tx, dupes = drop_exact_duplicates(raw)
    rejected_reasons.append(pd.Series('exact_duplicate', index=dupes.index, dtype='object'))
    log.add(
        'Exact duplicate transaction rows',
        'transactions.csv',
        len(dupes),
        'Removed the repeats, kept the first; listed in rejected_transactions.csv',
        'Identical in every column including transaction_id, so the same sale was exported twice.',
    )
    tx, id_clash = drop_conflicting_ids(tx)
    rejected_reasons.append(pd.Series('conflicting_transaction_id', index=id_clash.index, dtype='object'))
    log.add(
        'Same transaction_id on different rows',
        'transactions.csv',
        len(id_clash),
        'Kept the first, rejected the rest',
        'A transaction ID must identify one transaction.',
    )

    non_iso, ambiguous = count_non_iso_dates(tx['transaction_date'])
    tx = parse_transaction_dates(tx)
    log.add(
        'Mixed date formats (MM/DD/YYYY and DD-MM-YYYY)',
        'transactions.csv',
        non_iso,
        'Standardized to ISO dates; slash = month first, dash = day first',
        f'Every unambiguous value follows this convention; {ambiguous} values could be read either way '
        'and all of them land inside the data window when read this way.',
    )

    tx['total_amount'], formatted = parse_money(tx['total_amount'])
    tx['quantity'] = pd.to_numeric(tx['quantity'], errors='coerce')
    tx['unit_price'] = pd.to_numeric(tx['unit_price'], errors='coerce')
    log.add(
        'Amounts stored as text with $ or ,',
        'transactions.csv',
        formatted,
        "Stripped '$' and ',' and converted to numbers",
        'Only the formatting was wrong, not the values.',
    )

    tx = add_amount_columns(tx)
    log.add(
        'total_amount lower than quantity x unit_price',
        'transactions.csv',
        tx['has_amount_discrepancy'].sum(),
        'Kept total_amount as recorded; flagged has_amount_discrepancy and stored discount_amount',
        'total_amount is the money that changed hands. Likely undocumented discounts; the client should confirm.',
    )

    products = clean_products(raw_products, observed_unit_prices(tx), log)
    stores = clean_stores(raw_stores, log)

    tx, reasons = split_invalid_rows(tx, set(stores['store_id']), set(products['product_id']), as_of)
    rejected_reasons.append(reasons)
    counts = reasons.value_counts()
    log.add(
        'Zero-quantity transactions',
        'transactions.csv',
        counts.get('zero_quantity', 0),
        'Rejected',
        'No goods or money moved; they would distort counts, averages and return rates.',
    )
    log.add(
        'Transactions dated after the as-of date',
        'transactions.csv',
        counts.get('future_dated', 0),
        f'Rejected (as-of date {pd.Timestamp(as_of).date()})',
        'A sale cannot happen after the export date; correcting the date would be guessing.',
    )
    log.add(
        'store_id not in stores.csv',
        'transactions.csv',
        counts.get('unknown_store', 0),
        'Rejected; saved in rejected_transactions.csv',
        'No store or region to attribute revenue to. The client can add the stores and re-run.',
    )
    log.add(
        'product_id not in products.csv',
        'transactions.csv',
        counts.get('unknown_product', 0),
        'Rejected; saved in rejected_transactions.csv',
        'No product or category to join to.',
    )
    log.add(
        'Sign of quantity and amount disagree',
        'transactions.csv',
        counts.get('sign_mismatch', 0),
        'Rejected',
        'A return must have both a negative quantity and a negative amount.',
    )
    log.add(
        'Unparseable date or number',
        'transactions.csv',
        counts.get('unparseable_value', 0),
        'Rejected',
        'Cannot be loaded as a valid transaction.',
    )

    tx = add_row_flags(tx)
    log.add(
        'Returns (negative quantity and amount)',
        'transactions.csv',
        tx['is_return'].sum(),
        'Kept as negative rows with is_return = 1',
        'Returns reduce net revenue and stay auditable as their own rows.',
    )
    log.add(
        'Missing customer_id (guest purchases)',
        'transactions.csv',
        tx['is_guest'].sum(),
        'Kept; customer_id stays NULL with is_guest = 1',
        'Guest sales are real revenue; they are excluded only from customer-level analysis.',
    )

    tx['quantity'] = tx['quantity'].astype(int)
    tx = tx.sort_values(['transaction_date', 'transaction_id']).reset_index(drop=True)

    all_reasons = pd.concat(rejected_reasons)
    as_of_date = pd.Timestamp(as_of).date()
    rejected = (
        raw.loc[all_reasons.index]
        .assign(
            reject_reason=all_reasons,
            reject_detail=all_reasons.map(lambda r: REJECT_DETAILS[r].format(as_of=as_of_date)),
        )
        .sort_values(['reject_reason', 'transaction_id'])
        .reset_index(drop=True)
    )

    return CleaningResult(
        stores=stores, products=products, transactions=tx[TRANSACTION_COLUMNS], rejected=rejected, issues=log.entries
    )
