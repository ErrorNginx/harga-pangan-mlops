"""Latih beberapa kandidat, uji yang terbaik, lalu minta persetujuan sebelum dipakai."""

import json
from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.providers.standard.operators.hitl import ApprovalOperator
from airflow.sdk import DAG
from airflow.timetables.assets import AssetOrTimeSchedule
from airflow.timetables.trigger import CronTriggerTimetable

from aset import ERROR_NAIK, MODEL_BARU
from notifikasi import notify_approval_needed, notify_failure

TRAIN = "/opt/harga-pangan/.venv/bin/python -m harga_pangan.train"
RESULT = "ti.xcom_pull(task_ids='pilih')"

with DAG(
    dag_id="latih_ulang",
    # Tanggal 1 pagi, jauh dari jadwal DAG harian. Atau kapan saja saat error melewati batas.
    schedule=AssetOrTimeSchedule(
        timetable=CronTriggerTimetable("0 9 1 * *", timezone="Asia/Jakarta"),
        assets=ERROR_NAIK,
    ),
    start_date=pendulum.datetime(2026, 12, 1, tz="Asia/Jakarta"),
    catchup=False,
    max_active_runs=1,
    is_paused_upon_creation=False,
    on_failure_callback=notify_failure,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=10)},
    tags=["harga-pangan"],
):
    list_candidates = BashOperator(
        task_id="daftar_kandidat",
        bash_command=f"{TRAIN} daftar-kandidat",
        output_processor=json.loads,
    )
    train = BashOperator.partial(
        task_id="latih_kandidat",
        bash_command=f'{TRAIN} kandidat --nama "$KANDIDAT" --kelompok "{{{{ run_id }}}}"',
        append_env=True,
        # Dua sekaligus, supaya RAM dan prosesor komputer ini tidak habis.
        max_active_tis_per_dagrun=2,
        map_index_template="{{ task.env['KANDIDAT'] }}",
    ).expand(env=list_candidates.output)
    choose = BashOperator(
        task_id="pilih",
        bash_command=f'{TRAIN} pilih --kelompok "{{{{ run_id }}}}"',
        output_processor=json.loads,
        # Kalah dari "harga tetap" berarti tidak ada yang perlu disetujui.
        skip_on_exit_code=99,
        on_success_callback=notify_approval_needed,
    )
    approve = ApprovalOperator(
        task_id="setujui",
        subject=f"Pakai model versi {{{{ {RESULT}['version'] }}}}?",
        body=f"""
| | MAE di periode tes |
|---|---|
| Model baru ({{{{ {RESULT}['candidate'] }}}}) | Rp{{{{ {RESULT}['mae'] }}}} |
| Harga tetap | Rp{{{{ {RESULT}['baseline_mae'] }}}} |

Model yang dipakai sekarang: {{{{ {RESULT}['champion'] }}}}. Periode tesnya bisa berbeda.

Rincian per kota: http://localhost:55000
""",
        # Tanpa jawaban, model lama tetap dipakai.
        response_timeout=timedelta(days=3),
        defaults="Reject",
    )
    promote = BashOperator(
        task_id="pakai_model",
        bash_command=f"{TRAIN} pakai --versi {{{{ {RESULT}['version'] }}}}",
        outlets=[MODEL_BARU],
    )

    train >> choose >> approve >> promote
