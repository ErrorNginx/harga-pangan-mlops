import numpy as np
import pandas as pd
import pytest

from harga_pangan.evaluation import mean_absolute_error, predict_baseline
from harga_pangan.model import CATEGORIES, NUMERIC_FEATURES, make_inputs, predict_price, train_model


@pytest.fixture
def features():
    """Data buatan: harga minggu depan mengikuti setengah dari perubahan minggu lalu."""
    rng = np.random.default_rng(0)
    n = 3_000
    df = pd.DataFrame({name: rng.normal(0, 0.1, n) for name in NUMERIC_FEATURES})
    for column, values in CATEGORIES.items():
        df[column] = rng.choice(values, n)
    df["price"] = rng.integers(20_000, 90_000, n)
    df["target_price"] = df["price"] * np.exp(0.5 * df["change_7d"])
    return df


def test_model_belajar_pola_yang_ada(features):
    train, test = features[:2_000], features[2_000:]
    prediction = predict_price(train_model(train), test)

    baseline = mean_absolute_error(test, predict_baseline(test))
    assert mean_absolute_error(test, prediction) < 0.5 * baseline


def test_harga_masa_depan_bukan_masukan(features):
    assert not {"target_price", "target_date"} & set(make_inputs(features).columns)


def test_kode_kota_sama_walau_hanya_satu_kota(features):
    all_cities = make_inputs(features)["city"].cat.codes
    is_medan = features["city"] == "Medan"
    only_medan = make_inputs(features[is_medan])["city"].cat.codes

    assert only_medan.equals(all_cities[is_medan])


def test_fitur_kosong_tetap_bisa_diprediksi(features):
    model = train_model(features)
    row = features.head(1).assign(change_28d=None)

    assert predict_price(model, row).notna().all()
