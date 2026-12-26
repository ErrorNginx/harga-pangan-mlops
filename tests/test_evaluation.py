import pandas as pd
import pytest

from harga_pangan.evaluation import (
    mae_by_group,
    mean_absolute_error,
    predict_baseline,
    split_by_time,
    validation_splits,
)


def make_features(days=30):
    dates = pd.date_range("2026-01-01", periods=days)
    df = pd.DataFrame({"date": dates, "target_date": dates + pd.Timedelta(days=7)})
    df["city"], df["commodity"] = "Bandung", "Cabai Merah"
    df["price"] = 10_000
    df["target_price"] = 11_000.0
    return df


def test_target_latih_tidak_menyentuh_periode_tes():
    split = split_by_time(make_features(), test_days=10)

    assert len(split.train) > 0
    assert len(split.test) == 10 - 7
    assert split.train["target_date"].max() < split.test["date"].min()


def test_baris_tanpa_target_dibuang():
    df = make_features()
    df.loc[df.index[-5:], "target_price"] = None
    split = split_by_time(df, test_days=10)

    assert split.test["target_price"].notna().all()
    assert split.test["date"].max() == df["date"].iloc[-6]


def test_mae_pembanding():
    df = make_features(days=4)
    df["city"] = ["Bandung", "Bandung", "Medan", "Medan"]
    df["target_price"] = [11_000, 9_000, 13_000, 10_000]
    prediction = predict_baseline(df)

    assert mean_absolute_error(df, prediction) == pytest.approx(1_250)
    assert mae_by_group(df, prediction).to_dict() == {
        ("Bandung", "Cabai Merah"): 1_000,
        ("Medan", "Cabai Merah"): 1_500,
    }


def test_validasi_selalu_sebelum_periode_tes():
    df = make_features(days=5 * 365)
    test_start = split_by_time(df).test["date"].min()
    later, earlier = validation_splits(df)

    # Jawaban di periode validasi sudah diketahui sebelum periode tes dimulai.
    assert later.test["target_date"].max() < test_start
    assert earlier.test["target_date"].max() < later.test["date"].min()
    for split in (later, earlier):
        assert split.train["target_date"].max() < split.test["date"].min()
