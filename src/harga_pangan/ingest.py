"""Perintah pengambilan data: python -m harga_pangan.ingest <perintah>.

backfill                          ambil semua data dari 2017
harian [--kota NAMA]              ambil ulang 7 hari terakhir
sudah-terbit --tanggal TGL        kode 0 kalau harga tanggal itu sudah ada, kode 1 kalau belum
olah-ulang --mulai TGL --selesai TGL   isi ulang harga dari respons tersimpan, tanpa memanggil BI
daftar-kota                       cetak daftar kota sebagai JSON
"""

import argparse
import json
import logging
import sys
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import psycopg

from harga_pangan.client import PihpsClient
from harga_pangan.config import CITIES, City
from harga_pangan.db import connect
from harga_pangan.storage import create_tables, rebuild_prices, save_response

logger = logging.getLogger(__name__)

FIRST_YEAR = 2017
REFRESH_DAYS = 7
# date.weekday(): Senin 0, Sabtu 5.
SATURDAY = 5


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


def last_saved_date(conn: psycopg.Connection, city: City) -> date:
    query = "SELECT max(date) FROM raw.prices WHERE city = %s"
    last_date = conn.execute(query, (city.name,)).fetchone()[0]
    if last_date is None:
        raise RuntimeError(f"Belum ada data {city.name}. Jalankan backfill dulu.")
    return last_date


def daily(
    conn: psycopg.Connection, client: PihpsClient, today: date, cities: Iterable[City] = CITIES
) -> None:
    """Ambil ulang 7 hari terakhir, karena BI bisa merevisi harga."""
    for city in cities:
        # Mundur lebih jauh kalau komputer sempat mati lebih dari 7 hari.
        start = min(last_saved_date(conn, city), today - timedelta(days=REFRESH_DAYS))
        fetch_and_save(conn, client, city, start, today)


def is_published(conn: psycopg.Connection, client: PihpsClient, day: date, today: date) -> bool:
    """Apakah harga tanggal itu sudah terbit? Cukup satu kota, supaya BI tidak sering dipanggil."""
    if day < today or day.weekday() >= SATURDAY:
        logger.info("%s sudah lewat atau akhir pekan, tidak perlu ditunggu", day)
        return True
    city = CITIES[0]
    if last_saved_date(conn, city) < day:
        fetch_and_save(conn, client, city, day, day)
    return last_saved_date(conn, city) >= day


def main() -> int:
    parser = argparse.ArgumentParser(description="Ambil harga cabai dari PIHPS")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("backfill")
    commands.add_parser("daftar-kota")
    daily_parser = commands.add_parser("harian")
    daily_parser.add_argument("--kota", choices=[city.name for city in CITIES])
    published_parser = commands.add_parser("sudah-terbit")
    published_parser.add_argument("--tanggal", type=date.fromisoformat, required=True)
    rebuild_parser = commands.add_parser("olah-ulang")
    rebuild_parser.add_argument("--mulai", type=date.fromisoformat, required=True)
    rebuild_parser.add_argument("--selesai", type=date.fromisoformat, required=True)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    if args.command == "daftar-kota":
        # Dibaca Airflow: satu task ambil_data untuk setiap isi daftar.
        print(json.dumps([{"KOTA": city.name} for city in CITIES]))
        return 0

    # autocommit: tiap save_response menjadi transaksi sendiri, jadi kemajuan backfill tidak hilang.
    with connect() as conn, PihpsClient() as client:
        conn.autocommit = True
        create_tables(conn)
        if args.command == "backfill":
            backfill(conn, client, today_wib())
        elif args.command == "harian":
            cities = [city for city in CITIES if args.kota in (None, city.name)]
            daily(conn, client, today_wib(), cities)
        elif args.command == "sudah-terbit":
            published = is_published(conn, client, args.tanggal, today_wib())
            logger.info("Harga %s %s", args.tanggal, "siap" if published else "belum terbit")
            return 0 if published else 1
        elif args.command == "olah-ulang":
            count = rebuild_prices(conn, args.mulai, args.selesai)
            logger.info("%s sampai %s: %d baris ditulis ulang", args.mulai, args.selesai, count)
    return 0


if __name__ == "__main__":
    sys.exit(main())
