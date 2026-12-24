import pytest

from harga_pangan.db import connect


@pytest.mark.integration
def test_schema_raw_tersedia():
    with connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM information_schema.schemata WHERE schema_name = 'raw'"
        ).fetchone()
    assert row == (1,)
