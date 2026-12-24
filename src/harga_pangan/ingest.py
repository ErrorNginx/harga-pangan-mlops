"""Perintah pengambilan data: python -m harga_pangan.ingest {backfill,harian}."""

import argparse
import logging
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import psycopg

from harga_pangan.client import PihpsClient
from harga_pangan.config import CITIES, City
from harga_pangan.db import connect
from harga_pangan.storage import create_tables, save_response

logger = logging.getLogger(__name__)

FIRST_YEAR = 2017
REFRESH_DAYS = 7


def today_wib() -> date:
    """Tanggal di Jakarta. Container Airflow memakai UTC, jadi zona waktunya harus eksplisit."""
    return datetime.now(ZoneInfo("Asia/Jakarta")).date()


def year_ranges(today: date) -> list[tuple[date, date]]:
    """Satu rentang per tahun, dari 2017 sampai hari ini."""
    return [
        (date(year, 1, 1), min(date(year, 12, 31), today))
        for year in range(FIRST_YEAR, today.year + 1)
    ]


def is_saved(conn: psycopg.Connection, city: City, start: date, end: date) -> bool:
    query = """
        SELECT 1 FROM raw.pihps_responses
        WHERE city = %s AND start_date = %s AND end_date = %s LIMIT 1
    """
    return conn.execute(query, (city.name, start, end)).fetchone() is not None


def fetch_and_save(
    conn: psycopg.Connection, client: PihpsClient, city: City, start: date, end: date
) -> None:
    count = save_response(conn, city, start, end, client.fetch(city, start, end))
    logger.info("%s %s sampai %s: %d baris", city.name, start, end, count)


def backfill(conn: psycopg.Connection, client: PihpsClient, today: date) -> None:
    """Ambil semua data dari 2017. Rentang yang sudah tersimpan dilewati, jadi bisa dilanjutkan."""
    for city in CITIES:
        for start, end in year_ranges(today):
            if is_saved(conn, city, start, end):
                logger.info("%s %d: sudah ada, dilewati", city.name, start.year)
                continue
            fetch_and_save(conn, client, city, start, end)


def daily(conn: psycopg.Connection, client: PihpsClient, today: date) -> None:
    """Ambil ulang 7 hari terakhir, karena BI bisa merevisi harga."""
    for city in CITIES:
        query = "SELECT max(date) FROM raw.prices WHERE city = %s"
        last_date = conn.execute(query, (city.name,)).fetchone()[0]
        if last_date is None:
            raise RuntimeError(f"Belum ada data {city.name}. Jalankan backfill dulu.")
        # Mundur lebih jauh kalau komputer sempat mati lebih dari 7 hari.
        start = min(last_date, today - timedelta(days=REFRESH_DAYS))
        fetch_and_save(conn, client, city, start, today)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ambil harga cabai dari PIHPS")
    parser.add_argument("command", choices=["backfill", "harian"])
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    run = {"backfill": backfill, "harian": daily}[args.command]
    # autocommit: tiap save_response menjadi transaksi sendiri, jadi kemajuan backfill tidak hilang.
    with connect() as conn, PihpsClient() as client:
        conn.autocommit = True
        create_tables(conn)
        run(conn, client, today_wib())


if __name__ == "__main__":
    main()
