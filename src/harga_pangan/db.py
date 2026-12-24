"""Koneksi ke PostgreSQL."""

import psycopg

from harga_pangan.config import Settings


def connect(settings: Settings | None = None) -> psycopg.Connection:
    s = settings or Settings()
    return psycopg.connect(
        host=s.postgres_host,
        port=s.postgres_port,
        user=s.postgres_user,
        password=s.postgres_password.get_secret_value(),
        dbname=s.postgres_db,
        connect_timeout=5,
    )
