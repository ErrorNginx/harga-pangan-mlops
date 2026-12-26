"""Data harian: tunggu harga terbit, ambil per kota, lalu olah dan uji dengan dbt."""

import json
from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.providers.standard.sensors.bash import BashSensor
from airflow.sdk import DAG

from aset import DATA_SIAP
from notifikasi import notify_failure

PROJECT = "/opt/harga-pangan"
INGEST = f"{PROJECT}/.venv/bin/python -m harga_pangan.ingest"
DBT = f"{PROJECT}/.venv/bin/dbt"

# Satu slot (dibuat di docker-compose.yml), jadi situs BI tidak pernah dipanggil bersamaan.
PIHPS_POOL = "pihps"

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
    # Gangguan jaringan juga berarti "coba lagi nanti". Error yang menetap tetap ketahuan,
    # karena ambil_data akan gagal setelah batas waktunya habis.
    wait = BashSensor(
        task_id="tunggu_harga",
        bash_command=(
            f"{INGEST} sudah-terbit"
            " --tanggal {{ dag_run.run_after.astimezone(dag.timezone).date() }}"
        ),
        poke_interval=timedelta(minutes=30),
        timeout=timedelta(hours=3),
        # Slot pool dilepas selama menunggu.
        mode="reschedule",
        # Hari libur sering tidak punya harga. Lewati saja, lalu ambil revisi hari sebelumnya.
        soft_fail=True,
        pool=PIHPS_POOL,
    )
    list_cities = BashOperator(
        task_id="daftar_kota",
        bash_command=f"{INGEST} daftar-kota",
        output_processor=json.loads,
        # Tetap jalan walaupun tunggu_harga dilewati.
        trigger_rule="none_failed",
    )
    # Satu task per kota: kalau satu kota gagal, hanya kota itu yang diulang.
    fetch = BashOperator.partial(
        task_id="ambil_data",
        bash_command=f'{INGEST} harian --kota "$KOTA"',
        append_env=True,
        pool=PIHPS_POOL,
        map_index_template="{{ task.env['KOTA'] }}",
    ).expand(env=list_cities.output)
    transform = BashOperator(
        task_id="olah_data",
        bash_command=f"{DBT} build --project-dir {PROJECT}/dbt --profiles-dir {PROJECT}/dbt",
        # Hanya terbit kalau semua tes dbt lolos. Ini yang memulai DAG prediksi.
        outlets=[DATA_SIAP],
    )

    wait >> list_cities
    fetch >> transform
