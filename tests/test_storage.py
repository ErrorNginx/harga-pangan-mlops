from datetime import date

import pytest

from harga_pangan.config import City
from harga_pangan.storage import create_tables, save_response

pytestmark = pytest.mark.integration

BANDUNG = City("Bandung", province_id=12, regency_id=27)
MEDAN = City("Medan", province_id=2, regency_id=4)
START, END = date(2026, 12, 3), date(2026, 12, 4)


def make_payload(day_3="10,000", day_4="12,000"):
    dates = {"03/12/2026": day_3, "04/12/2026": day_4}
    return {
        "data": [
            {"no": "I", "name": "Cabai Merah", "level": 1} | dates,
            {"no": "II", "name": "Cabai Rawit", "level": 1} | dates,
        ]
    }


def count(conn, table):
    return conn.execute(f"SELECT count(*) FROM raw.{table}").fetchone()[0]


def prices(conn, city):
    query = (
        "SELECT price FROM raw.prices WHERE city = %s AND commodity = 'Cabai Merah' ORDER BY date"
    )
    return [row[0] for row in conn.execute(query, (city.name,))]


def test_simpan_dua_kali_tidak_menambah_baris(conn):
    for _ in range(2):
        create_tables(conn)
        assert save_response(conn, BANDUNG, START, END, make_payload()) == 4

    assert (count(conn, "prices"), count(conn, "pihps_responses")) == (4, 1)


def test_revisi_mengganti_harga_dan_respons_lama_tetap_ada(conn):
    save_response(conn, BANDUNG, START, END, make_payload())
    save_response(conn, BANDUNG, START, END, make_payload(day_3="-", day_4="13,000"))

    assert prices(conn, BANDUNG) == [13_000]
    assert count(conn, "pihps_responses") == 2


def test_kota_dan_tanggal_lain_tidak_ikut_terhapus(conn):
    save_response(conn, BANDUNG, START, END, make_payload())
    save_response(conn, MEDAN, START, END, make_payload())
    only_day_4 = {
        "data": [
            {"name": "Cabai Merah", "level": 1, "04/12/2026": "15,000"},
            {"name": "Cabai Rawit", "level": 1, "04/12/2026": "15,000"},
        ]
    }
    save_response(conn, BANDUNG, END, END, only_day_4)

    assert prices(conn, BANDUNG) == [10_000, 15_000]
    assert prices(conn, MEDAN) == [10_000, 12_000]


def test_respons_rusak_tidak_menghapus_harga(conn):
    save_response(conn, BANDUNG, START, END, make_payload())
    with pytest.raises(ValueError):
        save_response(conn, BANDUNG, START, END, {"data": []})

    assert prices(conn, BANDUNG) == [10_000, 12_000]
