import pandas as pd
import pytest

from harga_pangan import train
from harga_pangan.model import CANDIDATES


@pytest.fixture
def testing(monkeypatch):
    """run_test tanpa MLflow dan tanpa melatih model. MAE diatur lewat daftar `maes`."""
    maes, registered = [], []
    day = pd.Timestamp("2026-12-01")
    row = {"city": "Medan", "commodity": "Cabai Merah", "date": day, "target_date": day}
    df = pd.DataFrame([row | {"price": 1, "target_price": 1.0}])
    monkeypatch.setattr(train, "mlflow", FakeMlflow())
    monkeypatch.setattr(train, "split_by_time", lambda df: train.Split(train=df, test=df))
    monkeypatch.setattr(train, "train_model", lambda df, params: None)
    monkeypatch.setattr(train, "predict_price", lambda model, df: df["price"])
    monkeypatch.setattr(train, "log_evaluation", lambda split, prediction: maes.pop(0))
    monkeypatch.setattr(train, "describe_champion", lambda: "versi 1")
    monkeypatch.setattr(train, "register", lambda *args: registered.append(args) or "2")

    def run(baseline_mae, model_mae):
        maes.extend([baseline_mae, model_mae])
        return train.run_test(df, "random-forest"), len(registered)

    return run


class FakeMlflow:
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def __getattr__(self, _):
        return lambda *args, **kwargs: self


def test_model_menang_masuk_registry(testing):
    challenger, registered = testing(baseline_mae=100, model_mae=90)

    assert challenger == train.Challenger("2", "random-forest", 90, 100, "versi 1")
    assert registered == 1


@pytest.mark.parametrize("model_mae", [100, 110], ids=["seri", "kalah"])
def test_model_tidak_menang_ditolak(testing, model_mae):
    assert testing(baseline_mae=100, model_mae=model_mae) == (None, 0)


@pytest.fixture
def finished_runs(monkeypatch):
    """best_candidate dengan daftar run buatan: nama kandidat dan MAE validasinya."""

    class Run:
        def __init__(self, name, mae):
            self.data = self
            self.tags, self.metrics = {"kandidat": name}, {train.VALIDATION_MAE: mae}

    def best_of(maes):
        runs = [Run(name, mae) for name, mae in maes.items()]
        fake = FakeMlflow()
        fake.search_runs = lambda *args: runs
        monkeypatch.setattr(train, "mlflow", fake)
        return train.best_candidate("kelompok-1")

    return best_of


def test_kandidat_dengan_mae_validasi_terkecil_dipilih(finished_runs):
    maes = dict.fromkeys(CANDIDATES, 100) | {"random-forest": 90}

    assert finished_runs(maes) == "random-forest"


def test_kandidat_yang_belum_selesai_menggagalkan_pemilihan(finished_runs):
    with pytest.raises(RuntimeError, match="boosting"):
        finished_runs({"random-forest": 90})
