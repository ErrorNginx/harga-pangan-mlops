"""Bukti bahwa fitur tidak memakai data masa depan.

Caranya: bangun fitur, ubah semua harga setelah tanggal batas, bangun ulang, lalu bandingkan.
Kalau ada fitur yang mengintip, nilainya pada atau sebelum tanggal batas akan ikut berubah.
"""

import random
from datetime import date, timedelta

import pytest
from psycopg.rows import dict_row

pytestmark = pytest.mark.integration

START = date(2026, 1, 1)
CUTOFF = date(2026, 3, 2)
DAYS = 90


def insert_random_prices(conn):
    rng = random.Random(42)
    rows = [
        (city, commodity, START + timedelta(days=i), rng.randrange(20_000, 90_000))
        for city in ("Bandung", "Medan")
        for commodity in ("Cabai Merah", "Cabai Rawit")
        for i in range(DAYS)
    ]
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO raw.prices (city, commodity, date, price) VALUES (%s, %s, %s, %s)", rows
        )
    conn.commit()


def build_and_read(conn, run_dbt):
    result = run_dbt("build")
    assert result.returncode == 0, result.stdout
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "SELECT * FROM mart.features WHERE date <= %s ORDER BY city, commodity, date", (CUTOFF,)
        )
        rows = cur.fetchall()
    # Tutup transaksi baca, supaya dbt bisa mengganti tabelnya.
    conn.commit()
    targets = [row.pop("target_price") for row in rows]
    return rows, targets


def test_fitur_tidak_berubah_saat_masa_depan_diubah(conn, run_dbt):
    insert_random_prices(conn)
    features_before, targets_before = build_and_read(conn, run_dbt)

    conn.execute("UPDATE raw.prices SET price = price * 3 WHERE date > %s", (CUTOFF,))
    conn.commit()
    features_after, targets_after = build_and_read(conn, run_dbt)

    assert len(features_before) == 4 * ((CUTOFF - START).days + 1)
    assert features_after == features_before
    # Target memang melihat ke depan. Ini memastikan perubahan tadi benar-benar terbaca.
    assert targets_after != targets_before
