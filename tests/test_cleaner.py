import pandas as pd

from cleaner import (
    REJECT_DETAILS,
    IssueLog,
    add_amount_columns,
    add_row_flags,
    clean_products,
    clean_stores,
    count_non_iso_dates,
    drop_conflicting_ids,
    drop_exact_duplicates,
    observed_unit_prices,
    parse_money,
    parse_transaction_dates,
    split_invalid_rows,
)

# ---- duplicates --------------------------------------------------------------------------


def test_drop_exact_duplicates_keeps_first_and_reports_removed():
    df = pd.DataFrame({'id': ['T1', 'T1', 'T2'], 'amt': [10.0, 10.0, 5.0]})
    kept, removed = drop_exact_duplicates(df)
    assert list(kept['id']) == ['T1', 'T2']
    assert list(removed.index) == [1]


def test_same_id_with_different_content_is_not_an_exact_duplicate():
    df = pd.DataFrame({'transaction_id': ['T1', 'T1'], 'amt': [10.0, 99.0]})
    kept, removed = drop_exact_duplicates(df)
    assert len(kept) == 2 and removed.empty
    kept, clash = drop_conflicting_ids(kept)
    assert list(kept['amt']) == [10.0]
    assert list(clash['amt']) == [99.0]


# ---- dates --------------------------------------------------------------------------------


def test_parse_transaction_dates_converts_a_column():
    df = pd.DataFrame({'transaction_date': ['2026-03-05', '03/19/2026', '24-03-2026']})
    out = parse_transaction_dates(df)
    assert list(out['transaction_date']) == [
        pd.Timestamp('2026-03-05'),
        pd.Timestamp('2026-03-19'),
        pd.Timestamp('2026-03-24'),
    ]


def test_count_non_iso_and_ambiguous_dates():
    series = pd.Series(['2026-03-05', '04/12/2026', '24-03-2026', '01-04-2026'])
    assert count_non_iso_dates(series) == (3, 2)


# ---- amounts -----------------------------------------------------------------------------


def test_parse_money_handles_currency_commas_and_negatives():
    values = pd.Series(['$1,234.50', '12', '(5.00)', 'abc', None])
    result, formatted = parse_money(values)
    assert result.iloc[0] == 1234.5
    assert result.iloc[1] == 12.0
    assert result.iloc[2] == -5.0
    assert pd.isna(result.iloc[3]) and pd.isna(result.iloc[4])
    assert formatted == 2  # '$1,234.50' and '(5.00)' needed reformatting


def test_parse_money_passes_numbers_through():
    result, formatted = parse_money(pd.Series([1.5, 2.5]))
    assert list(result) == [1.5, 2.5] and formatted == 0


def test_amount_columns_flag_a_silent_discount_for_sales_and_returns():
    df = pd.DataFrame(
        {'quantity': [4, 2, -3, 1], 'unit_price': [10.0, 10.0, 10.0, 10.0], 'total_amount': [40.0, 18.0, -27.0, 10.0]}
    )
    out = add_amount_columns(df)
    assert list(out['gross_amount']) == [40.0, 20.0, -30.0, 10.0]
    assert list(out['discount_amount']) == [0.0, 2.0, 3.0, 0.0]  # positive = charged less than list
    assert list(out['has_amount_discrepancy']) == [0, 1, 1, 0]


# ---- rows that cannot be loaded --------------------------------------------------------------


def _tx(**overrides):
    base = {
        'transaction_date': pd.Timestamp('2026-04-01'),
        'store_id': 'S1',
        'product_id': 'P1',
        'quantity': 1,
        'unit_price': 10.0,
        'total_amount': 10.0,
    }
    base.update(overrides)
    return base


def test_split_invalid_rows_gives_the_first_matching_reason():
    df = pd.DataFrame(
        [
            _tx(),  # 0 fine
            _tx(quantity=0, total_amount=0.0),  # 1 zero quantity
            _tx(transaction_date=pd.Timestamp('2026-06-10')),  # 2 future
            _tx(store_id='S9'),  # 3 unknown store
            _tx(product_id='P9'),  # 4 unknown product
            _tx(quantity=-1, total_amount=10.0),  # 5 sign mismatch
            _tx(transaction_date=pd.Timestamp('2026-06-10'), store_id='S9'),  # 6 future AND unknown store
            _tx(transaction_date=pd.NaT),  # 7 unparseable
        ]
    )
    kept, reasons = split_invalid_rows(df, {'S1'}, {'P1'}, as_of='2026-06-02')
    assert list(kept.index) == [0]
    assert reasons.to_dict() == {
        1: 'zero_quantity',
        2: 'future_dated',
        3: 'unknown_store',
        4: 'unknown_product',
        5: 'sign_mismatch',
        6: 'future_dated',
        7: 'unparseable_value',
    }


def test_row_flags_mark_returns_and_guests():
    df = pd.DataFrame({'quantity': [2, -1], 'customer_id': ['C1', None]})
    out = add_row_flags(df)
    assert list(out['is_return']) == [0, 1]
    assert list(out['is_guest']) == [0, 1]


def test_observed_prices_use_sales_only_and_pick_the_most_common():
    df = pd.DataFrame(
        {'product_id': ['P1', 'P1', 'P1', 'P1'], 'quantity': [1, 1, 2, -1], 'unit_price': [9.0, 10.0, 10.0, 99.0]}
    )
    assert observed_unit_prices(df) == {'P1': 10.0}


# ---- stores ----------------------------------------------------------------------------------


def _stores(rows):
    return pd.DataFrame(rows, columns=['store_id', 'store_name', 'city', 'state', 'zip_code', 'region', 'opened_date'])


def test_clean_stores_dedupes_nulls_bad_zips_and_fills_region():
    raw = _stores(
        [
            ('S1', 'Downtown', 'Rochester', 'NY', '14604', 'Northeast', '2006-01-22'),
            ('S1', 'Downtown Rochester', 'Rochester', 'NY', '14604', 'Northeast', '2006-01-22'),
            ('S2', 'Cascade', 'Portland', 'OR', '97220', None, '2019-05-14'),
            ('S3', 'Greece', 'Greece', 'NY', '0938', 'Northeast', '2012-06-20'),
        ]
    )
    log = IssueLog()
    out = clean_stores(raw, log).set_index('store_id')
    assert list(out.index) == ['S1', 'S2', 'S3']
    assert out.loc['S1', 'store_name'] == 'Downtown'  # first row kept
    assert out.loc['S2', 'region'] == 'West'
    assert out.loc['S2', 'region_source'] == 'inferred_from_state'
    assert pd.isna(out.loc['S3', 'zip_code']) and out.loc['S3', 'zip_is_valid'] == 0
    assert out.loc['S1', 'zip_is_valid'] == 1
    assert {e['issue']: e['count'] for e in log.entries}['Missing region'] == 1


# ---- products --------------------------------------------------------------------------------


def _products(rows):
    return pd.DataFrame(rows, columns=['product_id', 'product_name', 'category', 'unit_price', 'supplier_id'])


def test_clean_products_resolves_prices_duplicates_and_categories():
    raw = _products(
        [
            ('P1', 'One', 'Apparel', 10.0, 'SUP1'),
            ('P1', 'One', 'Apparel', 12.0, 'SUP1'),  # second catalog price
            ('P2', 'Two', 'Apparel', 5.0, 'SUP1'),
            ('P2', 'Two', 'Apparel', 5.0, 'SUP1'),  # exact duplicate row
            ('P3', 'Three', None, 7.0, 'SUP1'),  # missing category, supplier sells Apparel
            ('P4', 'Four', 'Toys', 0.0, 'SUP2'),  # zero price
            ('P5', 'Five', None, 3.0, 'SUP9'),  # missing category, supplier unknown
        ]
    )
    out = clean_products(raw, observed_prices={'P1': 12.0, 'P4': 8.5}, log=IssueLog()).set_index('product_id')
    assert len(out) == 5
    assert out.loc['P1', 'list_price'] == 12.0  # price that was actually charged
    assert '[10.0, 12.0]' in out.loc['P1', 'price_note']
    assert out.loc['P2', 'list_price'] == 5.0
    assert out.loc['P3', 'category'] == 'Apparel'
    assert out.loc['P3', 'category_source'] == 'inferred_from_supplier'
    assert out.loc['P1', 'price_source'] == 'catalog_confirmed_by_sales'
    assert out.loc['P2', 'price_source'] == 'catalog'
    assert out.loc['P4', 'list_price'] == 8.5  # 0.00 filled from sales
    assert out.loc['P4', 'price_source'] == 'observed_sales'
    assert out.loc['P5', 'category'] == 'Uncategorized' and out.loc['P5', 'category_source'] == 'unknown'


def test_category_is_not_inferred_when_a_supplier_sells_several_categories():
    raw = _products(
        [
            ('P1', 'One', 'Apparel', 1.0, 'SUP1'),
            ('P2', 'Two', 'Toys', 1.0, 'SUP1'),
            ('P3', 'Three', None, 1.0, 'SUP1'),
        ]
    )
    out = clean_products(raw, log=IssueLog()).set_index('product_id')
    assert out.loc['P3', 'category'] == 'Uncategorized'


def test_zero_price_with_no_sales_stays_missing():
    raw = _products([('P1', 'One', 'Toys', 0.0, 'SUP1')])
    out = clean_products(raw, log=IssueLog()).set_index('product_id')
    assert pd.isna(out.loc['P1', 'list_price']) and out.loc['P1', 'price_source'] == 'missing'


def test_conflicting_prices_not_confirmed_by_sales_stay_missing():
    raw = _products([('P1', 'One', 'Toys', 10.0, 'SUP1'), ('P1', 'One', 'Toys', 12.0, 'SUP1')])
    out = clean_products(raw, observed_prices={'P1': 11.0}, log=IssueLog()).set_index('product_id')
    assert pd.isna(out.loc['P1', 'list_price']) and out.loc['P1', 'price_source'] == 'missing'


def test_every_reject_reason_has_a_detail():
    df = pd.DataFrame([_tx(quantity=0, total_amount=0.0), _tx(transaction_date=pd.Timestamp('2026-06-10'))])
    _, reasons = split_invalid_rows(df, {'S1'}, {'P1'}, as_of='2026-06-02')
    assert set(reasons).issubset(REJECT_DETAILS)
    assert '2026-06-02' in REJECT_DETAILS['future_dated'].format(as_of='2026-06-02')
