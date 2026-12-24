import psycopg
import pytest
from fastapi.testclient import TestClient

from harga_pangan import api


@pytest.fixture
def client(conn):
    api.app.dependency_overrides[api.get_connection] = lambda: conn
    yield TestClient(api.app)
    api.app.dependency_overrides.clear()


def insert_prediction(conn, day, predicted_price, version):
    conn.execute(
        """
        INSERT INTO predictions.daily
            (city, commodity, date, target_date, price, predicted_price, model_version)
        VALUES ('Jakarta Pusat', 'Cabai Merah', %s, %s::date + 7, 50000, %s, %s)
        """,
        (day, day, predicted_price, version),
    )


@pytest.mark.integration
def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


@pytest.mark.integration
def test_prediksi_terbaru_dan_versi_model(client, conn):
    insert_prediction(conn, "2026-12-03", 52_000, "2")
    insert_prediction(conn, "2026-12-02", 51_000, "1")
    response = client.get("/prediksi/jakarta-pusat/cabai-merah")

    assert response.status_code == 200
    body = response.json()
    assert body.pop("predicted_at")
    assert body == {
        "city": "Jakarta Pusat",
        "commodity": "Cabai Merah",
        "date": "2026-12-03",
        "price": 50_000,
        "target_date": "2026-12-10",
        "predicted_price": 52_000,
        "model_version": "2",
    }


@pytest.mark.integration
def test_belum_ada_prediksi(client):
    response = client.get("/prediksi/medan/cabai-rawit")

    assert (response.status_code, response.json()["detail"]) == (404, "Belum ada prediksi")


@pytest.mark.integration
@pytest.mark.parametrize("path", ["/prediksi/bogor/cabai-merah", "/prediksi/medan/bawang"])
def test_nama_tidak_dikenal(client, path):
    response = client.get(path)

    assert response.status_code == 404
    assert "Pilihan" in response.json()["detail"]


def test_database_mati_menjadi_503(monkeypatch):
    def fail():
        raise psycopg.OperationalError("rincian koneksi")

    monkeypatch.setattr(api, "connect", fail)
    response = TestClient(api.app).get("/health")

    assert response.status_code == 503
    assert "rincian" not in response.text
