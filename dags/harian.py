"""Pipeline harian: ambil data, olah dengan dbt, lalu prediksi."""

from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

from notifikasi import notify_failure

PROJECT = "/opt/harga-pangan"
PYTHON = f"{PROJECT}/.venv/bin/python"
DBT = f"{PROJECT}/.venv/bin/dbt"

with DAG(
    dag_id="harian",
    # Data PIHPS terbit sekitar pukul 13.00 WIB.
    schedule="0 15 * * 1-5",
    start_date=pendulum.datetime(2026, 12, 1, tz="Asia/Jakarta"),
    # Hari yang terlewat tidak perlu diulang: perintah "harian" menutup celahnya sendiri.
    catchup=False,
    max_active_runs=1,
    is_paused_upon_creation=False,
    on_failure_callback=notify_failure,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=10)},
    tags=["harga-pangan"],
):
    fetch = BashOperator(
        task_id="ambil_data",
        bash_command=f"{PYTHON} -m harga_pangan.ingest harian",
    )
    transform = BashOperator(
        task_id="olah_data",
        bash_command=f"{DBT} build --project-dir {PROJECT}/dbt --profiles-dir {PROJECT}/dbt",
    )
    predict = BashOperator(
        task_id="prediksi",
        bash_command=f"{PYTHON} -m harga_pangan.predict",
    )
    fetch >> transform >> predict
