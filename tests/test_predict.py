import pandas as pd
import pytest
from mlflow.exceptions import MlflowException
from mlflow.protos.databricks_pb2 import INTERNAL_ERROR, RESOURCE_DOES_NOT_EXIST

from harga_pangan import predict


def make_rows(price=10_000):
    dates = pd.to_datetime(["2026-12-02", "2026-12-03"])
    df = pd.DataFrame({"date": dates, "target_date": dates + pd.Timedelta(days=7)})
    df["city"], df["commodity"], df["price"] = "Bandung", "Cabai Merah", price
    return df


def fake_registry(monkeypatch, code):
    """Ganti MlflowClient dengan yang selalu gagal, tanpa menghubungi server."""

    class FakeClient:
        def get_model_version_by_alias(self, *_):
            raise MlflowException("x", error_code=code)

    monkeypatch.setattr(predict.mlflow, "MlflowClient", FakeClient)


def test_tanpa_champion_memakai_harga_tetap(monkeypatch):
    fake_registry(monkeypatch, RESOURCE_DOES_NOT_EXIST)

    assert predict.load_champion() == (None, "harga-tetap")


def test_mlflow_bermasalah_tetap_error(monkeypatch):
    fake_registry(monkeypatch, INTERNAL_ERROR)

    with pytest.raises(MlflowException):
        predict.load_champion()


@pytest.mark.integration
def test_prediksi_terbaru_disimpan_sekali(conn, monkeypatch):
    monkeypatch.setattr(predict, "load_champion", lambda: (None, "harga-tetap"))
    for price in (10_000, 12_000):
        monkeypatch.setattr(predict, "load_features", lambda _, p=price: make_rows(p))
        assert predict.predict_latest(conn) == 1

    rows = conn.execute(
        "SELECT date::text, target_date::text, predicted_price, model_version"
        " FROM predictions.daily"
    ).fetchall()
    assert rows == [("2026-12-03", "2026-12-10", 12_000, "harga-tetap")]
