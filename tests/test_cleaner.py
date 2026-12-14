import pandas as pd

from cleaner import drop_duplicate_transactions


def test_drop_duplicate_transactions_removes_exact_copies():
    df = pd.DataFrame({
        'transaction_id': ['T1', 'T1', 'T2'],
        'total_amount': [10.0, 10.0, 5.0],
    })
    result = drop_duplicate_transactions(df)
    assert list(result['transaction_id']) == ['T1', 'T2']

# TODO: add a test for each cleaning function you write.
# Pattern: build a tiny DataFrame, run the function, assert the exact output.
