from datetime import date, timedelta

import pytest

from harga_pangan.config import CITIES
from harga_pangan.ingest import backfill, daily, year_ranges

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
