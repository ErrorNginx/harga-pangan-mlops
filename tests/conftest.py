import os
import subprocess
from pathlib import Path

import psycopg
import pytest

from harga_pangan.config import Settings
from harga_pangan.db import connect
from harga_pangan.storage import create_tables

# Satu database per proses pytest-xdist, supaya tes paralel tidak saling mengganggu.
TEST_DB = "harga_pangan_test_" + os.environ.get("PYTEST_XDIST_WORKER", "utama")
DBT_DIR = Path(__file__).parent.parent / "dbt"


@pytest.fixture
def test_settings():
    """Database kosong khusus tes, supaya data asli di `warehouse` tidak pernah tersentuh."""
    with connect() as admin:
        admin.autocommit = True
        admin.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
        admin.execute(f"CREATE DATABASE {TEST_DB}")
    yield Settings(postgres_db=TEST_DB)
    with connect() as admin:
        admin.autocommit = True
        admin.execute(f"DROP DATABASE {TEST_DB} WITH (FORCE)")


@pytest.fixture
def conn(test_settings) -> psycopg.Connection:
    with connect(test_settings) as conn:
        create_tables(conn)
        yield conn


@pytest.fixture
def run_dbt(test_settings, tmp_path):
    """Jalankan dbt ke database tes."""
    env = os.environ | {
        "POSTGRES_HOST": test_settings.postgres_host,
        "POSTGRES_PORT": str(test_settings.postgres_port),
        "POSTGRES_USER": test_settings.postgres_user,
        "POSTGRES_PASSWORD": test_settings.postgres_password.get_secret_value(),
        "POSTGRES_DB": test_settings.postgres_db,
        "DBT_TARGET_PATH": str(tmp_path / "target"),
        "DBT_LOG_PATH": str(tmp_path / "logs"),
    }

    def run(*args: str) -> subprocess.CompletedProcess:
        command = ["dbt", *args, "--project-dir", DBT_DIR, "--profiles-dir", DBT_DIR]
        return subprocess.run(command, env=env, capture_output=True, text=True)

    return run
