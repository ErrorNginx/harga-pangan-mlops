"""Menyimpan respons asli dan baris harga ke schema raw."""

from datetime import date
from importlib.resources import files
from typing import Any

import pandas as pd
import psycopg
from psycopg.types.json import Jsonb

from harga_pangan.config import CITIES, City
from harga_pangan.parser import parse_prices

BACKTEST_COLUMNS = ["city", "commodity", "date", "target_date", "price", "predicted_price"]


def create_tables(conn: psycopg.Connection) -> None:
    with conn.transaction():
        conn.execute(files("harga_pangan").joinpath("schema.sql").read_text())


def save_response(
    conn: psycopg.Connection, city: City, start: date, end: date, payload: dict[str, Any]
) -> int:
    """Simpan respons, lalu ganti harga kota itu pada rentang yang sama. Kembalikan jumlah baris."""
    # Diurai sebelum menyentuh database: respons rusak tidak boleh menghapus harga lama.
    rows = parse_prices(payload, city)

    # Satu transaksi: hapus dan isi ulang terjadi bersama, atau tidak sama sekali.
    with conn.transaction(), conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO raw.pihps_responses (city, start_date, end_date, payload)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (city, start_date, end_date, md5(payload::text))
            DO UPDATE SET fetched_at = now()
            """,
            (city.name, start, end, Jsonb(payload)),
        )
        # Bukan upsert, supaya harga yang direvisi BI menjadi "-" ikut hilang.
        cur.execute(
            "DELETE FROM raw.prices WHERE city = %s AND date BETWEEN %s AND %s",
            (city.name, start, end),
        )
        cur.executemany(
            "INSERT INTO raw.prices (city, commodity, date, price) VALUES (%s, %s, %s, %s)",
            [(row.city, row.commodity, row.date, row.price) for row in rows],
        )
    return len(rows)


def rebuild_prices(conn: psycopg.Connection, start: date, end: date) -> int:
    """Isi ulang raw.prices pada rentang tanggal dari respons yang tersimpan, tanpa memanggil BI."""
    total = 0
    with conn.transaction(), conn.cursor() as cur:
        # Pengambilan data harian menunggu sebentar, supaya harga barunya tidak tertimpa.
        cur.execute("LOCK TABLE raw.prices IN SHARE ROW EXCLUSIVE MODE")
        for city in CITIES:
            responses = cur.execute(
                """
                SELECT start_date, end_date, payload, fetched_at FROM raw.pihps_responses
                WHERE city = %s AND start_date <= %s AND end_date >= %s
                ORDER BY fetched_at, id
                """,
                (city.name, end, start),
            ).fetchall()
            if not responses:
                continue

            # Respons yang lebih baru mengganti seluruh rentangnya, sama seperti save_response.
            prices = {}
            for first, last, payload, fetched_at in responses:
                replaced = [key for key in prices if first <= key[1] <= last]
                for key in replaced:
                    del prices[key]
                for row in parse_prices(payload, city):
                    if start <= row.date <= end:
                        prices[row.commodity, row.date] = (row.price, fetched_at)

            cur.execute(
                "DELETE FROM raw.prices WHERE city = %s AND date BETWEEN %s AND %s",
                (city.name, start, end),
            )
            cur.executemany(
                """
                INSERT INTO raw.prices (city, commodity, date, price, fetched_at)
                VALUES (%s, %s, %s, %s, %s)
                """,
                [(city.name, *key, *value) for key, value in prices.items()],
            )
            total += len(prices)
    return total


def save_backtest(conn: psycopg.Connection, backtest: pd.DataFrame) -> None:
    """Ganti isi predictions.backtest dengan prediksi model yang dipakai di periode tes."""
    rows = backtest[BACKTEST_COLUMNS].values.tolist()
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("DELETE FROM predictions.backtest")
        cur.executemany(
            """
            INSERT INTO predictions.backtest
                (city, commodity, date, target_date, price, predicted_price)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            rows,
        )
