"""Latih dan evaluasi model, lalu catat ke MLflow: python -m harga_pangan.train."""

import logging

import mlflow
import mlflow.lightgbm
import pandas as pd
import psycopg

from harga_pangan.config import CHAMPION, MODEL_NAME, Settings
from harga_pangan.db import connect
from harga_pangan.evaluation import (
    Split,
    load_features,
    mae_by_group,
    mean_absolute_error,
    predict_baseline,
    split_by_time,
)
from harga_pangan.model import NUM_TREES, PARAMS, predict_price, train_model
from harga_pangan.storage import create_tables, save_backtest

logger = logging.getLogger(__name__)

EXPERIMENT = "harga-cabai-7-hari"


def log_evaluation(split: Split, prediction: pd.Series) -> float:
    """Catat periode tes dan MAE ke run yang sedang aktif. Kembalikan MAE keseluruhan."""
    mae = mean_absolute_error(split.test, prediction)
    mlflow.log_params(
        {
            "train_rows": len(split.train),
            "test_rows": len(split.test),
            "test_start": split.test["date"].min().date(),
            "test_end": split.test["target_date"].max().date(),
        }
    )
    mlflow.log_metric("mae", mae)
    for (city, commodity), value in mae_by_group(split.test, prediction).items():
        mlflow.log_metric(f"mae {city} {commodity}", value)
    return mae


def beats_baseline(model_mae: float, baseline_mae: float) -> bool:
    return model_mae < baseline_mae


def register_champion(df: pd.DataFrame, model_mae: float, baseline_mae: float) -> str:
    """Latih ulang dengan semua data, simpan ke registry, dan jadikan model yang dipakai."""
    # Yang dievaluasi tadi tidak melihat setahun terakhir. Model yang dipakai perlu data terbaru.
    final_model = train_model(df[df["target_price"].notna()])
    info = mlflow.lightgbm.log_model(
        final_model, name="model", registered_model_name=MODEL_NAME, pip_requirements=["lightgbm"]
    )
    version = str(info.registered_model_version)
    client = mlflow.MlflowClient()
    client.set_model_version_tag(MODEL_NAME, version, "test_mae", f"{model_mae:.0f}")
    client.set_model_version_tag(MODEL_NAME, version, "test_mae_baseline", f"{baseline_mae:.0f}")
    client.set_registered_model_alias(MODEL_NAME, CHAMPION, version)
    return version


def run_training(conn: psycopg.Connection, df: pd.DataFrame) -> str | None:
    """Catat model dan pembanding sebagai dua run. Kembalikan versi baru kalau model menang."""
    split = split_by_time(df)

    with mlflow.start_run(run_name="harga-tetap"):
        baseline_mae = log_evaluation(split, predict_baseline(split.test))

    with mlflow.start_run(run_name="lightgbm"):
        mlflow.log_params(PARAMS | {"num_trees": NUM_TREES})
        model = train_model(split.train)
        prediction = predict_price(model, split.test)
        model_mae = log_evaluation(split, prediction)
        mlflow.log_metric("mae_baseline", baseline_mae)
        logger.info("MAE model %.0f, harga tetap %.0f", model_mae, baseline_mae)

        if not beats_baseline(model_mae, baseline_mae):
            logger.warning("Model kalah dari harga tetap, jadi tidak masuk registry")
            return None
        version = register_champion(df, model_mae, baseline_mae)
        save_backtest(conn, split.test, prediction)
    logger.info("Model %s versi %s dipakai untuk prediksi", MODEL_NAME, version)
    return version


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    mlflow.set_tracking_uri(Settings().mlflow_tracking_uri)
    mlflow.set_experiment(EXPERIMENT)
    with connect() as conn:
        create_tables(conn)
        run_training(conn, load_features(conn))


if __name__ == "__main__":
    main()
