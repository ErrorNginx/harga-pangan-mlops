"""Latih, bandingkan, dan pilih model: python -m harga_pangan.train <perintah>.

semua                              seluruh langkah berurutan, model pemenang langsung dipakai
daftar-kandidat                    cetak daftar kandidat sebagai JSON
kandidat --nama N --kelompok K     latih satu kandidat dan catat MAE validasinya
pilih --kelompok K                 uji kandidat terbaik, kode 99 kalau kalah dari harga tetap
pakai --versi V                    jadikan versi itu model yang dipakai untuk prediksi

`kelompok` menandai kandidat yang dilatih bersama, supaya tidak tercampur dengan latihan lain.
"""

import argparse
import io
import json
import logging
import sys
import uuid
from dataclasses import asdict, dataclass

import mlflow
import mlflow.lightgbm
import pandas as pd
import psycopg
from mlflow.exceptions import MlflowException

from harga_pangan.config import CHAMPION, MODEL_NAME, Settings
from harga_pangan.db import connect
from harga_pangan.evaluation import (
    Split,
    load_features,
    mae_by_group,
    mean_absolute_error,
    predict_baseline,
    split_by_time,
    validation_splits,
)
from harga_pangan.model import CANDIDATES, predict_price, train_model
from harga_pangan.storage import BACKTEST_COLUMNS, create_tables, save_backtest

logger = logging.getLogger(__name__)

EXPERIMENT = "harga-cabai-7-hari"
VALIDATION_MAE = "mae_validasi"
BACKTEST_FILE = "backtest.csv"

# BashOperator menganggap kode ini "dilewati", bukan "gagal".
SKIP_EXIT_CODE = 99


@dataclass(frozen=True)
class Challenger:
    """Model baru di registry yang belum dipakai, beserta angka untuk memutuskannya."""

    version: str
    candidate: str
    mae: int
    baseline_mae: int
    champion: str


def evaluate_candidate(df: pd.DataFrame, name: str, group: str) -> float:
    """Rata-rata MAE di dua tahun validasi. Periode tes tidak disentuh."""
    maes = []
    for split in validation_splits(df):
        model = train_model(split.train, CANDIDATES[name])
        maes.append(mean_absolute_error(split.test, predict_price(model, split.test)))
    mae = sum(maes) / len(maes)

    with mlflow.start_run(run_name=f"kandidat {name}"):
        mlflow.set_tags({"kelompok": group, "kandidat": name})
        mlflow.log_params(CANDIDATES[name])
        mlflow.log_metric(VALIDATION_MAE, mae)
    logger.info("Kandidat %s: MAE validasi %.0f", name, mae)
    return mae


def best_candidate(group: str) -> str:
    """Kandidat dengan MAE validasi terkecil. Gagal kalau ada kandidat yang belum selesai."""
    experiment = mlflow.get_experiment_by_name(EXPERIMENT)
    runs = mlflow.MlflowClient().search_runs(
        [experiment.experiment_id],
        f"tags.kelompok = '{group}' AND attributes.status = 'FINISHED'",
    )
    maes = {run.data.tags["kandidat"]: run.data.metrics[VALIDATION_MAE] for run in runs}
    if missing := set(CANDIDATES) - set(maes):
        raise RuntimeError(f"Kandidat belum selesai dilatih: {sorted(missing)}")
    return min(maes, key=maes.get)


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


def describe_champion() -> str:
    """Model yang sekarang dipakai, untuk dibandingkan sebelum menyetujui model baru."""
    try:
        champion = mlflow.MlflowClient().get_model_version_by_alias(MODEL_NAME, CHAMPION)
    except MlflowException as error:
        if error.error_code not in ("RESOURCE_DOES_NOT_EXIST", "INVALID_PARAMETER_VALUE"):
            raise
        return "belum ada, masih memakai harga tetap"
    return f"versi {champion.version}, MAE Rp{champion.tags.get('test_mae', '?')}"


def register(df: pd.DataFrame, name: str, model_mae: float, baseline_mae: float) -> str:
    """Latih ulang dengan semua data dan simpan ke registry. Belum dipakai untuk prediksi."""
    # Yang dievaluasi tadi tidak melihat setahun terakhir. Model yang dipakai perlu data terbaru.
    final_model = train_model(df[df["target_price"].notna()], CANDIDATES[name])
    info = mlflow.lightgbm.log_model(
        final_model, name="model", registered_model_name=MODEL_NAME, pip_requirements=["lightgbm"]
    )
    version = str(info.registered_model_version)
    client = mlflow.MlflowClient()
    client.set_model_version_tag(MODEL_NAME, version, "kandidat", name)
    client.set_model_version_tag(MODEL_NAME, version, "test_mae", f"{model_mae:.0f}")
    client.set_model_version_tag(MODEL_NAME, version, "test_mae_baseline", f"{baseline_mae:.0f}")
    return version


def run_test(df: pd.DataFrame, name: str) -> Challenger | None:
    """Uji satu kandidat di periode tes. Masuk registry hanya kalau mengalahkan harga tetap."""
    split = split_by_time(df)

    with mlflow.start_run(run_name="harga-tetap"):
        baseline_mae = log_evaluation(split, predict_baseline(split.test))

    with mlflow.start_run(run_name="lightgbm"):
        mlflow.set_tag("pemenang", name)
        mlflow.log_params(CANDIDATES[name])
        model = train_model(split.train, CANDIDATES[name])
        prediction = predict_price(model, split.test)
        model_mae = log_evaluation(split, prediction)
        mlflow.log_metric("mae_baseline", baseline_mae)
        logger.info("MAE %s %.0f, harga tetap %.0f", name, model_mae, baseline_mae)

        if not beats_baseline(model_mae, baseline_mae):
            logger.warning("Model kalah dari harga tetap, jadi tidak masuk registry")
            return None
        # Disimpan di MLflow, karena baru masuk database kalau modelnya jadi dipakai.
        backtest = split.test.assign(predicted_price=prediction.round().astype(int))
        mlflow.log_text(backtest[BACKTEST_COLUMNS].to_csv(index=False), BACKTEST_FILE)
        champion = describe_champion()
        version = register(df, name, model_mae, baseline_mae)
    return Challenger(version, name, round(model_mae), round(baseline_mae), champion)


def promote(conn: psycopg.Connection, version: str) -> None:
    """Jadikan versi ini model yang dipakai, dan tampilkan backtest-nya di dasbor."""
    client = mlflow.MlflowClient()
    run_id = client.get_model_version(MODEL_NAME, version).run_id
    backtest = mlflow.artifacts.load_text(f"runs:/{run_id}/{BACKTEST_FILE}")
    save_backtest(conn, pd.read_csv(io.StringIO(backtest)))
    client.set_registered_model_alias(MODEL_NAME, CHAMPION, version)
    logger.info("Model %s versi %s dipakai untuk prediksi", MODEL_NAME, version)


def main() -> int:
    parser = argparse.ArgumentParser(description="Latih dan pilih model")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("semua")
    commands.add_parser("daftar-kandidat")
    candidate_parser = commands.add_parser("kandidat")
    candidate_parser.add_argument("--nama", choices=list(CANDIDATES), required=True)
    candidate_parser.add_argument("--kelompok", required=True)
    choose_parser = commands.add_parser("pilih")
    choose_parser.add_argument("--kelompok", required=True)
    promote_parser = commands.add_parser("pakai")
    promote_parser.add_argument("--versi", required=True)
    args = parser.parse_args()

    if args.command == "daftar-kandidat":
        # Dibaca Airflow: satu task latih_kandidat untuk setiap isi daftar.
        print(json.dumps([{"KANDIDAT": name} for name in CANDIDATES]))
        return 0

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    mlflow.set_tracking_uri(Settings().mlflow_tracking_uri)
    mlflow.set_experiment(EXPERIMENT)
    with connect() as conn:
        if args.command == "kandidat":
            evaluate_candidate(load_features(conn), args.nama, args.kelompok)
        elif args.command == "pilih":
            challenger = run_test(load_features(conn), best_candidate(args.kelompok))
            if challenger is None:
                return SKIP_EXIT_CODE
            # Baris terakhir dibaca Airflow untuk halaman persetujuan.
            print(json.dumps(asdict(challenger)), flush=True)
        elif args.command == "pakai":
            create_tables(conn)
            promote(conn, args.versi)
        elif args.command == "semua":
            create_tables(conn)
            df = load_features(conn)
            group = str(uuid.uuid4())
            for name in CANDIDATES:
                evaluate_candidate(df, name, group)
            challenger = run_test(df, best_candidate(group))
            if challenger:
                promote(conn, challenger.version)
    return 0


if __name__ == "__main__":
    sys.exit(main())
