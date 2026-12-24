from datetime import date

import pytest

from harga_pangan.config import City
from harga_pangan.parser import PriceRow, parse_price, parse_prices

BANDUNG = City("Bandung", province_id=12, regency_id=27)


def make_item(**overrides):
    """Satu baris respons buatan. Harganya bukan data asli."""
    return {"no": "I", "name": "Cabai Merah", "level": 1, "03/12/2026": "10,000"} | overrides


def test_tanggal_kolom_menjadi_baris():
    payload = {
        "data": [
            make_item(**{"04/12/2026": "12,500"}),
            make_item(no="II", name="Cabai Rawit", **{"03/12/2026": "101,000"}),
        ]
    }

    # 03/12 harus terbaca 3 Desember, bukan 12 Maret.
    assert parse_prices(payload, BANDUNG) == [
        PriceRow("Bandung", "Cabai Merah", date(2026, 12, 3), 10_000),
        PriceRow("Bandung", "Cabai Merah", date(2026, 12, 4), 12_500),
        PriceRow("Bandung", "Cabai Rawit", date(2026, 12, 3), 101_000),
    ]


def test_tanda_strip_tidak_menghasilkan_baris():
    payload = {"data": [make_item(**{"04/12/2026": "-"})]}

    assert [row.date for row in parse_prices(payload, BANDUNG)] == [date(2026, 12, 3)]


def test_spasi_di_nama_komoditas_dibuang():
    rows = parse_prices({"data": [make_item(name="Cabai Merah ")]}, BANDUNG)

    assert rows[0].commodity == "Cabai Merah"


def test_level_2_dilewati():
    payload = {"data": [make_item(name="Cabai Merah Keriting ", level=2)]}

    assert parse_prices(payload, BANDUNG) == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [("950", 950), ("45,500", 45_500), ("1,234,500", 1_234_500), (" 45,500 ", 45_500), ("-", None)],
)
def test_parse_price(text, expected):
    assert parse_price(text) == expected


@pytest.mark.parametrize("text", ["", "45.500", "45,50", "-45,500", "abc"])
def test_format_harga_asing_ditolak(text):
    with pytest.raises(ValueError, match="Format harga"):
        parse_price(text)


@pytest.mark.parametrize(
    "payload",
    [
        {"error": "x"},
        {"data": [make_item(name="Bawang Merah")]},
        {"data": [make_item(**{"2026-12-04": "10,000"})]},
    ],
    ids=["tanpa-data", "komoditas-asing", "format-tanggal-asing"],
)
def test_bentuk_respons_asing_ditolak(payload):
    with pytest.raises(ValueError):
        parse_prices(payload, BANDUNG)
