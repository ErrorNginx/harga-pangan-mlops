"""Laporan pergeseran data dengan Evidently: python -m harga_pangan.drift.

Laporan ini untuk dibaca manusia, bukan pemicu latih ulang. Harga cabai memang bergeser setiap
musim, dan pergeseran belum tentu membuat prediksi lebih buruk. Pemicunya ada di monitor.py.
"""

import logging
import tempfile
from datetime import timedelta
from pathlib import Path

import mlflow
import pandas as pd
from evidently import Report
from evidently.presets import DataDriftPreset

from harga_pangan.config import Settings
from harga_pangan.db import connect
from harga_pangan.evaluation import load_features

logger = logging.getLogger(__name__)

EXPERIMENT = "pemantauan"
CURRENT_DAYS = 28
REFERENCE_DAYS = 365
# Fitur kalender tidak ikut: bulan dan jarak ke Lebaran pasti berbeda dari setahun sebelumnya.
COLUMNS = ["price", "change_7d", "change_28d", "change_from_avg_28d", "change_7d_all_cities"]


def split_windows(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """28 hari terakhir, dan 365 hari sebelumnya sebagai acuan."""
    current_start = df["date"].max() - timedelta(days=CURRENT_DAYS - 1)
    reference_start = current_start - timedelta(days=REFERENCE_DAYS)
    values = df[COLUMNS].astype(float)
    current = values[df["date"] >= current_start]
    reference = values[(df["date"] >= reference_start) & (df["date"] < current_start)]
    return current, reference


def create_report(df: pd.DataFrame, html_path: Path) -> float:
    """Tulis laporan HTML. Kembalikan bagian kolom yang bergeser, dari 0 sampai 1."""
    current, reference = split_windows(df)
    result = Report([DataDriftPreset(columns=COLUMNS)]).run(current, reference)
    result.save_html(str(html_path))
    metrics = {metric["config"]["type"]: metric["value"] for metric in result.dict()["metrics"]}
    return float(metrics["evidently:metric_v2:DriftedColumnsCount"]["share"])


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    mlflow.set_tracking_uri(Settings().mlflow_tracking_uri)
    mlflow.set_experiment(EXPERIMENT)
    with connect() as conn:
        df = load_features(conn)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "pergeseran-data.html"
        share = create_report(df, path)
        with mlflow.start_run(run_name="pergeseran-data"):
            mlflow.log_param("last_date", df["date"].max().date())
            mlflow.log_metric("drifted_share", share)
            mlflow.log_artifact(str(path))
    logger.info("%.0f%% kolom bergeser, laporan disimpan di MLflow", share * 100)


if __name__ == "__main__":
    main()
