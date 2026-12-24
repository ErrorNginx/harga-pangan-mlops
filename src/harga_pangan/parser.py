"""Mengubah respons PIHPS (tanggal sebagai kolom) menjadi baris harga."""

import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from harga_pangan.config import COMMODITIES, City

# Kolom selain ini dianggap tanggal.
METADATA_KEYS = {"no", "name", "level"}
CATEGORY_LEVEL = 1
NO_DATA = "-"
PRICE_PATTERN = re.compile(r"\d{1,3}(,\d{3})*")


@dataclass(frozen=True)
class PriceRow:
    """Harga satu komoditas di satu kota pada satu tanggal, dalam rupiah per kg."""

    city: str
    commodity: str
    date: date
    price: int


def parse_price(text: str) -> int | None:
    """Ubah "45,500" menjadi 45500. Tanda "-" berarti tidak ada data."""
    text = text.strip()
    if text == NO_DATA:
        return None
    # Format harus persis. "45.500" lebih baik gagal daripada terbaca sebagai angka yang salah.
    if not PRICE_PATTERN.fullmatch(text):
        raise ValueError(f"Format harga tidak dikenal: {text!r}")
    return int(text.replace(",", ""))


def parse_prices(payload: dict[str, Any], city: City) -> list[PriceRow]:
    """Ambil harga tingkat kategori. Tanggal tanpa data tidak menghasilkan baris."""
    if "data" not in payload:
        raise ValueError("Respons PIHPS tidak punya kunci 'data'")

    rows = []
    found = set()
    for item in payload["data"]:
        # Level 2 adalah rincian jenis, misalnya cabai merah keriting.
        if item["level"] != CATEGORY_LEVEL:
            continue

        commodity = item["name"].strip()
        if commodity not in COMMODITIES.values():
            raise ValueError(f"Komoditas tidak dikenal: {commodity!r}")
        found.add(commodity)

        for key, value in item.items():
            if key in METADATA_KEYS:
                continue
            day = datetime.strptime(key, "%d/%m/%Y").date()
            price = parse_price(value)
            if price is not None:
                rows.append(PriceRow(city.name, commodity, day, price))

    # Respons kosong atau tidak lengkap tidak boleh dianggap "memang tidak ada harga".
    if missing := set(COMMODITIES.values()) - found:
        raise ValueError(f"Komoditas hilang dari respons: {sorted(missing)}")
    return rows
