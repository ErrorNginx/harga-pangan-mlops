import pandas as pd
import pytest

from harga_pangan import train


@pytest.fixture
def training(monkeypatch):
    """run_training tanpa MLflow dan tanpa melatih model. MAE diatur lewat daftar `maes`."""
    maes, registered = [], []
    df = pd.DataFrame({"price": [1], "target_price": [1.0]})
    monkeypatch.setattr(train, "mlflow", FakeMlflow())
    monkeypatch.setattr(train, "split_by_time", lambda df: train.Split(train=df, test=df))
    monkeypatch.setattr(train, "train_model", lambda df: None)
    monkeypatch.setattr(train, "predict_price", lambda model, df: df["price"])
    monkeypatch.setattr(train, "log_evaluation", lambda split, prediction: maes.pop(0))
    monkeypatch.setattr(train, "register_champion", lambda *args: registered.append(args) or "1")

    monkeypatch.setattr(train, "save_backtest", lambda *args: None)

    def run(baseline_mae, model_mae):
        maes.extend([baseline_mae, model_mae])
        return train.run_training(None, df), len(registered)

    return run


class FakeMlflow:
    def start_run(self, **_):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def log_params(self, _):
        pass

    def log_metric(self, *_):
        pass


def test_model_menang_masuk_registry(training):
    assert training(baseline_mae=100, model_mae=90) == ("1", 1)


@pytest.mark.parametrize("model_mae", [100, 110], ids=["seri", "kalah"])
def test_model_tidak_menang_ditolak(training, model_mae):
    assert training(baseline_mae=100, model_mae=model_mae) == (None, 0)
