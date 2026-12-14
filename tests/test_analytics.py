import sqlite3

import pytest


@pytest.fixture
def tiny_warehouse():
    """A hand-built in-memory database where YOU know the right answers."""
    conn = sqlite3.connect(':memory:')
    # TODO: create the tables you need (you can reuse schema.sql via loader.create_schema)
    #       and insert a few rows with easy-to-check numbers.
    yield conn
    conn.close()


@pytest.mark.skip(reason='TODO: implement once an analytics query exists')
def test_known_query_result(tiny_warehouse):
    # Run one of your analytics functions against tiny_warehouse and assert the
    # exact expected value, calculated by hand.
    ...
