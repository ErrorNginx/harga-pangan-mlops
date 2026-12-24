import psycopg
import pytest

from harga_pangan.config import Settings
from harga_pangan.db import connect
from harga_pangan.storage import create_tables

TEST_DB = "harga_pangan_test"


@pytest.fixture
def test_settings():
    """Database kosong khusus tes, supaya data asli di `warehouse` tidak pernah tersentuh."""
    with connect() as admin:
        admin.autocommit = True
        admin.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
        admin.execute(f"CREATE DATABASE {TEST_DB}")
    return Settings(postgres_db=TEST_DB)


@pytest.fixture
def conn(test_settings) -> psycopg.Connection:
    with connect(test_settings) as conn:
        create_tables(conn)
        yield conn
