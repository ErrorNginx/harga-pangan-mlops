"""Isi ulang harga satu bulan dari respons BI yang tersimpan, tanpa memanggil situs BI.

Berguna setelah parser diperbaiki. Jalankan untuk rentang bulan lewat Backfill di Airflow.
"""

from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG
from airflow.timetables.interval import CronDataIntervalTimetable

from notifikasi import notify_failure

with DAG(
    dag_id="olah_ulang",
    # Satu run mewakili satu bulan. Jadwal diperlukan supaya fitur Backfill bisa dipakai.
    schedule=CronDataIntervalTimetable("0 0 1 * *", timezone="Asia/Jakarta"),
    start_date=pendulum.datetime(2017, 1, 1, tz="Asia/Jakarta"),
    # Bulan lama hanya diolah ulang kalau diminta.
    catchup=False,
    is_paused_upon_creation=False,
    on_failure_callback=notify_failure,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=1)},
    tags=["harga-pangan"],
):
    BashOperator(
        task_id="olah_ulang",
        bash_command=(
            "/opt/harga-pangan/.venv/bin/python -m harga_pangan.ingest olah-ulang"
            " --mulai {{ data_interval_start.in_timezone('Asia/Jakarta').to_date_string() }}"
            " --selesai {{ data_interval_end.in_timezone('Asia/Jakarta')"
            ".subtract(days=1).to_date_string() }}"
        ),
    )
