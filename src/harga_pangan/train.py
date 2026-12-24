"""Latih dan evaluasi model, lalu catat ke MLflow: python -m harga_pangan.train."""

import logging

import mlflow
import pandas as pd

from harga_pangan.config import Settings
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


def run_training(df: pd.DataFrame) -> None:
    """Dua run dengan nama metrik yang sama, supaya bisa dibandingkan berdampingan di MLflow."""
    split = split_by_time(df)

    with mlflow.start_run(run_name="harga-tetap"):
        baseline_mae = log_evaluation(split, predict_baseline(split.test))

    with mlflow.start_run(run_name="lightgbm"):
        mlflow.log_params(PARAMS | {"num_trees": NUM_TREES})
        model = train_model(split.train)
        model_mae = log_evaluation(split, predict_price(model, split.test))
        mlflow.log_metric("mae_baseline", baseline_mae)
    logger.info("MAE model %.0f, harga tetap %.0f", model_mae, baseline_mae)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    mlflow.set_tracking_uri(Settings().mlflow_tracking_uri)
    mlflow.set_experiment(EXPERIMENT)
    with connect() as conn:
        df = load_features(conn)
    run_training(df)


if __name__ == "__main__":
    main()
