"""Prediksi batch dari harga terbaru: python -m harga_pangan.predict."""

import logging

import lightgbm as lgb
import mlflow
import mlflow.lightgbm
import pandas as pd
import psycopg
from mlflow.exceptions import MlflowException

from harga_pangan.config import CHAMPION, MODEL_NAME, Settings
from harga_pangan.db import connect
from harga_pangan.evaluation import load_features, predict_baseline
from harga_pangan.model import predict_price
from harga_pangan.storage import create_tables

logger = logging.getLogger(__name__)

BASELINE_VERSION = "harga-tetap"


def load_champion() -> tuple[lgb.Booster | None, str]:
    """Model yang dipakai beserta versinya. Tanpa champion, pakai tebakan "harga tetap"."""
    # Di luar try, supaya alamat MLflow yang salah tidak terbaca sebagai "belum ada model".
    client = mlflow.MlflowClient()
    try:
        version = client.get_model_version_by_alias(MODEL_NAME, CHAMPION).version
    except MlflowException as error:
        # Model belum terdaftar, atau alias champion belum ada. Error lain diteruskan.
        if error.error_code not in ("RESOURCE_DOES_NOT_EXIST", "INVALID_PARAMETER_VALUE"):
            raise
        logger.warning("Belum ada model champion, memakai harga tetap")
        return None, BASELINE_VERSION
    return mlflow.lightgbm.load_model(f"models:/{MODEL_NAME}/{version}"), str(version)


def latest_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Baris terbaru untuk setiap kota dan komoditas."""
    return df.sort_values("date").groupby(["city", "commodity"]).tail(1)


def save_predictions(
    conn: psycopg.Connection, df: pd.DataFrame, predicted: pd.Series, version: str
) -> None:
    rows = [
        (
            row.city,
            row.commodity,
            row.date.date(),
            row.target_date.date(),
            int(row.price),
            round(value),
            version,
        )
        for row, value in zip(df.itertuples(), predicted, strict=True)
    ]
    with conn.transaction(), conn.cursor() as cur:
        # Dijalankan ulang pada hari yang sama berarti prediksinya diperbarui.
        cur.executemany(
            """
            INSERT INTO predictions.daily
                (city, commodity, date, target_date, price, predicted_price, model_version)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (city, commodity, date) DO UPDATE SET
                price = excluded.price,
                predicted_price = excluded.predicted_price,
                model_version = excluded.model_version,
                predicted_at = now()
            """,
            rows,
        )


def predict_latest(conn: psycopg.Connection) -> int:
    latest = latest_rows(load_features(conn))
    model, version = load_champion()
    predicted = predict_baseline(latest) if model is None else predict_price(model, latest)
    save_predictions(conn, latest, predicted, version)
    logger.info("%d prediksi disimpan, model versi %s", len(latest), version)
    return len(latest)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    mlflow.set_tracking_uri(Settings().mlflow_tracking_uri)
    with connect() as conn:
        create_tables(conn)
        predict_latest(conn)


if __name__ == "__main__":
    main()
