"""Pembagian data berdasarkan waktu, pembanding "harga tetap", dan MAE."""

from dataclasses import dataclass
from datetime import timedelta

import pandas as pd
import psycopg

TEST_DAYS = 365
VALIDATION_YEARS = 2


@dataclass(frozen=True)
class Split:
    train: pd.DataFrame
    test: pd.DataFrame


def load_features(conn: psycopg.Connection) -> pd.DataFrame:
    cur = conn.execute("SELECT * FROM mart.features ORDER BY date, city, commodity")
    df = pd.DataFrame(cur.fetchall(), columns=[column.name for column in cur.description])
    for column in ("date", "target_date"):
        df[column] = pd.to_datetime(df[column])
    return df


def split_by_time(df: pd.DataFrame, test_days: int = TEST_DAYS) -> Split:
    """Tes memakai `test_days` terakhir. Baris tanpa target tidak dipakai.

    Data latih dibatasi lewat target_date, bukan date. Prediksi yang dibuat sebelum batas tetapi
    targetnya jatuh sesudahnya dibuang, karena jawabannya belum diketahui pada hari batas itu.
    """
    labeled = df[df["target_price"].notna()]
    boundary = labeled["target_date"].max() - timedelta(days=test_days)
    return Split(
        train=labeled[labeled["target_date"] <= boundary],
        test=labeled[labeled["date"] > boundary],
    )


def validation_splits(df: pd.DataFrame) -> list[Split]:
    """Dua tahun sebelum periode tes, masing-masing dengan data latih dari masa sebelumnya."""
    splits = []
    train = split_by_time(df).train
    for _ in range(VALIDATION_YEARS):
        splits.append(split_by_time(train))
        train = splits[-1].train
    return splits


def predict_baseline(df: pd.DataFrame) -> pd.Series:
    """Tebakan "harga tetap": harga 7 hari lagi sama dengan hari ini."""
    return df["price"].astype(float)


def mean_absolute_error(df: pd.DataFrame, prediction: pd.Series) -> float:
    return float((df["target_price"] - prediction).abs().mean())


def mae_by_group(df: pd.DataFrame, prediction: pd.Series) -> pd.Series:
    """MAE per kota dan komoditas, dalam rupiah per kg."""
    error = (df["target_price"] - prediction).abs()
    return error.groupby([df["city"], df["commodity"]]).mean()
