"""Pemeriksaan harian: python -m harga_pangan.monitor {periksa,peringatan,perlu-latih}.

periksa      hitung dan simpan hasil ke monitoring.checks
peringatan   gagal (kode 1) kalau ada pemeriksaan terakhir yang melewati batas
perlu-latih  kode 0 kalau error prediksi melewati batas, kode 99 kalau tidak
"""

import argparse
import logging
import sys
from dataclasses import dataclass
from datetime import date

import psycopg

from harga_pangan.db import connect
from harga_pangan.ingest import today_wib
from harga_pangan.storage import create_tables

logger = logging.getLogger(__name__)

STALE_DATA = "hari kerja tanpa data"
RELATIVE_ERROR = "error dibanding harga tetap"

# Satu hari kosong masih wajar, misalnya libur yang tidak tercatat di kalender.
MAX_STALE_WORKDAYS = 2
# Dalam dua tahun backtest, rasio 28 hari paling tinggi 1,138.
MAX_RELATIVE_ERROR = 1.15
ERROR_WINDOW_DAYS = 28
# Sekitar 5 hari untuk 10 pasangan kota dan komoditas.
MIN_PREDICTIONS = 50

# BashOperator menganggap kode ini "dilewati", bukan "gagal".
SKIP_EXIT_CODE = 99


@dataclass(frozen=True)
class Check:
    name: str
    value: float | None
    threshold: float

    @property
    def is_ok(self) -> bool:
        return self.value is None or self.value <= self.threshold


def check_stale_data(conn: psycopg.Connection, today: date) -> Check:
    """Hari kerja sejak harga terakhir, di kota yang paling terlambat."""
    query = """
        SELECT count(*)
        FROM mart.calendar
        WHERE is_workday AND date <= %s AND date > (
            SELECT min(last_date)
            FROM (SELECT max(date) AS last_date FROM raw.prices GROUP BY city) AS cities
        )
    """
    return Check(STALE_DATA, conn.execute(query, (today,)).fetchone()[0], MAX_STALE_WORKDAYS)


def check_relative_error(conn: psycopg.Connection, today: date) -> Check:
    """Error model dibagi error "harga tetap". Di atas 1 berarti model kalah.

    Dibandingkan dengan harga tetap, bukan batas rupiah, karena error ikut naik saat harga
    bergejolak. Hanya versi model terbaru yang dihitung, jadi model hasil latih ulang dinilai
    dari prediksinya sendiri dan tidak langsung dilatih ulang lagi besoknya.
    """
    query = """
        SELECT count(*), sum(model_error)::float / nullif(sum(baseline_error), 0)
        FROM mart.prediction_errors
        WHERE source = 'harian' AND target_date > %s::date - %s
          AND model_version = (
              SELECT model_version FROM predictions.daily ORDER BY date DESC LIMIT 1
          )
    """
    count, ratio = conn.execute(query, (today, ERROR_WINDOW_DAYS)).fetchone()
    return Check(RELATIVE_ERROR, ratio if count >= MIN_PREDICTIONS else None, MAX_RELATIVE_ERROR)


def run_checks(conn: psycopg.Connection, today: date) -> list[Check]:
    checks = [check_stale_data(conn, today), check_relative_error(conn, today)]
    with conn.transaction(), conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO monitoring.checks (name, value, threshold, is_ok) VALUES (%s, %s, %s, %s)",
            [(check.name, check.value, check.threshold, check.is_ok) for check in checks],
        )
    return checks


def failed_checks(conn: psycopg.Connection) -> list[str]:
    """Nama pemeriksaan yang hasil terakhirnya melewati batas."""
    query = """
        SELECT name
        FROM (SELECT DISTINCT ON (name) name, is_ok FROM monitoring.checks ORDER BY name, id DESC)
             AS latest
        WHERE NOT is_ok ORDER BY name
    """
    return [row[0] for row in conn.execute(query)]


def main() -> int:
    parser = argparse.ArgumentParser(description="Pemeriksaan harian")
    parser.add_argument("command", choices=["periksa", "peringatan", "perlu-latih"])
    command = parser.parse_args().command
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

    with connect() as conn:
        create_tables(conn)
        if command == "periksa":
            for check in run_checks(conn, today_wib()):
                logger.info("%s", check)
            return 0
        failed = failed_checks(conn)

    logger.info("Melewati batas: %s", ", ".join(failed) or "tidak ada")
    if command == "peringatan":
        return 1 if failed else 0
    return 0 if RELATIVE_ERROR in failed else SKIP_EXIT_CODE


if __name__ == "__main__":
    sys.exit(main())
