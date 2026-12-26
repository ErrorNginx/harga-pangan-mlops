"""Prediksi dan pantau, setiap kali data siap atau model baru dipakai."""

from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

from aset import DATA_SIAP, ERROR_NAIK, MODEL_BARU
from notifikasi import notify_failure

PYTHON = "/opt/harga-pangan/.venv/bin/python"

with DAG(
    dag_id="prediksi",
    schedule=(DATA_SIAP | MODEL_BARU),
    start_date=pendulum.datetime(2026, 12, 1, tz="Asia/Jakarta"),
    catchup=False,
    max_active_runs=1,
    is_paused_upon_creation=False,
    on_failure_callback=notify_failure,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=10)},
    tags=["harga-pangan"],
):
    predict = BashOperator(
        task_id="prediksi",
        bash_command=f"{PYTHON} -m harga_pangan.predict",
    )
    check = BashOperator(
        task_id="periksa",
        bash_command=f"{PYTHON} -m harga_pangan.monitor periksa",
    )
    # Sengaja gagal kalau ada yang melewati batas, supaya run ini merah dan pesan terkirim.
    alert = BashOperator(
        task_id="peringatan",
        bash_command=f"{PYTHON} -m harga_pangan.monitor peringatan",
        retries=0,
    )
    # Kode 99 berarti dilewati, dan task yang dilewati tidak menerbitkan asset. Jadi DAG
    # latih_ulang hanya jalan saat error melewati batas.
    needs_retraining = BashOperator(
        task_id="perlu_latih",
        bash_command=f"{PYTHON} -m harga_pangan.monitor perlu-latih",
        skip_on_exit_code=99,
        outlets=[ERROR_NAIK],
    )

    predict >> check >> [alert, needs_retraining]
