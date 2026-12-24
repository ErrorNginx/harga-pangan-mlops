"""Menyimpan respons asli dan baris harga ke schema raw."""

from datetime import date
from importlib.resources import files
from typing import Any

import pandas as pd
import psycopg
from psycopg.types.json import Jsonb

from harga_pangan.config import City
from harga_pangan.parser import parse_prices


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


def save_backtest(conn: psycopg.Connection, df: pd.DataFrame, predicted: pd.Series) -> None:
    """Ganti isi predictions.backtest dengan prediksi terbaru di periode tes."""
    rows = [
        (
            row.city,
            row.commodity,
            row.date.date(),
            row.target_date.date(),
            int(row.price),
            round(value),
        )
        for row, value in zip(df.itertuples(), predicted, strict=True)
    ]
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
