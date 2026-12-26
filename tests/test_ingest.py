from datetime import date, timedelta
from unittest.mock import Mock

import pytest

from harga_pangan.config import CITIES
from harga_pangan.ingest import backfill, daily, is_published, year_ranges

TODAY = date(2018, 3, 5)


class FakeClient:
    """Pengganti PihpsClient: harga buatan untuk setiap hari di rentang yang diminta."""

    def __init__(self):
        self.calls = []

    def fetch(self, city, start, end):
        self.calls.append((city.name, start, end))
        days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
        prices = {day.strftime("%d/%m/%Y"): "10,000" for day in days}
        return {
            "data": [{"name": name, "level": 1} | prices for name in ("Cabai Merah", "Cabai Rawit")]
        }


def count_prices(conn):
    return conn.execute("SELECT count(*) FROM raw.prices").fetchone()[0]


def test_rentang_per_tahun():
    assert year_ranges(TODAY) == [
        (date(2017, 1, 1), date(2017, 12, 31)),
        (date(2018, 1, 1), TODAY),
    ]


@pytest.mark.integration
def test_perintah_diulang_tidak_menambah_baris(conn):
    client = FakeClient()
    backfill(conn, client, TODAY)
    total = count_prices(conn)
    calls = len(client.calls)

    backfill(conn, client, TODAY)
    assert len(client.calls) == calls == 2 * len(CITIES)

    daily(conn, client, TODAY)
    daily(conn, client, TODAY)
    assert count_prices(conn) == total


@pytest.mark.integration
def test_harian_menutup_celah_setelah_komputer_mati(conn):
    client = FakeClient()
    backfill(conn, client, TODAY)
    later = TODAY + timedelta(days=30)
    daily(conn, client, later)

    assert client.calls[-1] == (CITIES[-1].name, TODAY, later)


@pytest.mark.integration
def test_harian_menolak_database_kosong(conn):
    with pytest.raises(RuntimeError, match="backfill"):
        daily(conn, FakeClient(), TODAY)


@pytest.mark.integration
def test_harian_satu_kota_tidak_memanggil_kota_lain(conn):
    client = FakeClient()
    backfill(conn, client, TODAY)
    client.calls.clear()
    daily(conn, client, TODAY, [CITIES[2]])

    assert [name for name, *_ in client.calls] == [CITIES[2].name]


@pytest.mark.integration
def test_harga_terbit_disimpan_dan_tidak_diminta_lagi(conn):
    client = FakeClient()
    backfill(conn, client, TODAY)
    client.calls.clear()
    tomorrow = TODAY + timedelta(days=1)

    assert is_published(conn, client, tomorrow, tomorrow)
    assert is_published(conn, client, tomorrow, tomorrow)
    assert client.calls == [(CITIES[0].name, tomorrow, tomorrow)]


@pytest.mark.integration
def test_harga_belum_terbit(conn):
    backfill(conn, FakeClient(), TODAY)
    tomorrow = TODAY + timedelta(days=1)
    empty = {"data": [{"name": name, "level": 1} for name in ("Cabai Merah", "Cabai Rawit")]}

    assert not is_published(conn, Mock(fetch=lambda *_: empty), tomorrow, tomorrow)


@pytest.mark.parametrize(
    ("day", "today"),
    [(TODAY, TODAY + timedelta(days=1)), (date(2018, 3, 10), date(2018, 3, 10))],
    ids=["sudah-lewat", "sabtu"],
)
def test_tanggal_yang_tidak_perlu_ditunggu(day, today):
    # Tanpa koneksi dan klien: tidak boleh ada yang dipanggil.
    assert is_published(None, None, day, today)
