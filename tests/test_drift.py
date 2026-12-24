import numpy as np
import pandas as pd
import pytest

from harga_pangan.drift import COLUMNS, CURRENT_DAYS, REFERENCE_DAYS, create_report, split_windows


@pytest.fixture
def features():
    rng = np.random.default_rng(0)
    df = pd.DataFrame({"date": pd.date_range("2025-01-01", periods=500)})
    for column in COLUMNS:
        df[column] = rng.normal(1, 0.1, len(df))
    return df


def test_jendela_tidak_tumpang_tindih(features):
    current, reference = split_windows(features)

    assert (len(current), len(reference)) == (CURRENT_DAYS, REFERENCE_DAYS)
    assert reference.index.max() < current.index.min()


def test_pergeseran_terdeteksi(features, tmp_path):
    path = tmp_path / "laporan.html"
    assert create_report(features, path) == 0
    assert path.stat().st_size > 0

    features.loc[features.index[-CURRENT_DAYS:], "price"] += 1
    assert create_report(features, path) == pytest.approx(1 / len(COLUMNS))
