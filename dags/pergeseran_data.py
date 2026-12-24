"""Laporan mingguan: apakah harga akhir-akhir ini berbeda dari setahun sebelumnya?"""

from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

from notifikasi import notify_failure

with DAG(
    dag_id="pergeseran_data",
    schedule="0 10 * * 1",
    start_date=pendulum.datetime(2026, 12, 1, tz="Asia/Jakarta"),
    catchup=False,
    max_active_runs=1,
    is_paused_upon_creation=False,
    on_failure_callback=notify_failure,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=10)},
    tags=["harga-pangan"],
):
    BashOperator(
        task_id="laporan",
        bash_command="/opt/harga-pangan/.venv/bin/python -m harga_pangan.drift",
    )
