from datetime import date, timedelta

import pytest

from harga_pangan import monitor
from harga_pangan.monitor import RELATIVE_ERROR, STALE_DATA, failed_checks, run_checks

pytestmark = pytest.mark.integration

# Jumat, tanpa libur di minggu itu.
LAST_DATE = date(2026, 11, 20)


@pytest.fixture
def warehouse(conn, run_dbt):
    """40 hari harga tetap 10.000 di dua kota, lalu mart dibangun."""
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO raw.prices (city, commodity, date, price) VALUES (%s, %s, %s, 10000)",
            [
                (city, commodity, LAST_DATE - timedelta(days=i))
                for city in ("Bandung", "Medan")
                for commodity in ("Cabai Merah", "Cabai Rawit")
                for i in range(40)
            ],
        )
    conn.commit()
    result = run_dbt("build")
    assert result.returncode == 0, result.stdout
    return conn


def insert_predictions(conn, predicted_price, days, version="1", first_day=8):
    """Harga saat prediksi 9.000 dan harga sebenarnya 10.000, jadi error harga tetap 1.000."""
    with conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO predictions.daily
                (city, commodity, date, target_date, price, predicted_price, model_version)
            VALUES (%s, %s, %s, %s, 9000, %s, %s)
            """,
            [
                (city, commodity, day, day + timedelta(days=7), predicted_price, version)
                for city in ("Bandung", "Medan")
                for commodity in ("Cabai Merah", "Cabai Rawit")
                for day in (LAST_DATE - timedelta(days=first_day + i) for i in range(days))
            ],
        )
    conn.commit()


def values(checks):
    return {check.name: check.value for check in checks}


def exit_code(monkeypatch, settings, command):
    connect = monitor.connect
    monkeypatch.setattr(monitor, "connect", lambda: connect(settings))
    monkeypatch.setattr("sys.argv", ["monitor", command])
    code = monitor.main()
    monkeypatch.undo()
    return code


def test_kondisi_normal(warehouse, test_settings, monkeypatch):
    insert_predictions(warehouse, predicted_price=9_500, days=15)
    checks = run_checks(warehouse, today=LAST_DATE + timedelta(days=3))
    warehouse.commit()

    assert values(checks) == {STALE_DATA: 1, RELATIVE_ERROR: 0.5}
    assert failed_checks(warehouse) == []
    warehouse.commit()
    assert exit_code(monkeypatch, test_settings, "peringatan") == 0
    assert exit_code(monkeypatch, test_settings, "perlu-latih") == 99


def test_data_terlambat_memicu_peringatan_tanpa_latih_ulang(warehouse, test_settings, monkeypatch):
    # Senin sampai Rabu tanpa data: tiga hari kerja. Akhir pekan tidak dihitung.
    checks = run_checks(warehouse, today=LAST_DATE + timedelta(days=5))
    warehouse.commit()

    assert values(checks)[STALE_DATA] == 3
    assert exit_code(monkeypatch, test_settings, "peringatan") == 1
    assert exit_code(monkeypatch, test_settings, "perlu-latih") == 99


def test_error_tinggi_memicu_latih_ulang(warehouse, test_settings, monkeypatch):
    insert_predictions(warehouse, predicted_price=8_000, days=15)
    checks = run_checks(warehouse, today=LAST_DATE)
    warehouse.commit()

    assert values(checks)[RELATIVE_ERROR] == 2
    assert exit_code(monkeypatch, test_settings, "peringatan") == 1
    assert exit_code(monkeypatch, test_settings, "perlu-latih") == 0


def test_model_baru_tidak_dinilai_dari_prediksi_model_lama(warehouse):
    insert_predictions(warehouse, predicted_price=8_000, days=15)
    insert_predictions(warehouse, predicted_price=8_000, days=1, version="2", first_day=0)
    checks = run_checks(warehouse, today=LAST_DATE)

    assert values(checks)[RELATIVE_ERROR] is None
    assert failed_checks(warehouse) == []
