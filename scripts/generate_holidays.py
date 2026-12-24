"""Buat dbt/seeds/holidays.csv. Jalankan ulang dengan versi terbaru saat libur tahun baru diumumkan:

uv run --no-project --with holidays==0.111 python scripts/generate_holidays.py
"""

import csv
from pathlib import Path

import holidays

# Sampai 2028, supaya jarak ke Lebaran berikutnya tersedia untuk seluruh 2027.
YEARS = range(2017, 2029)
OUTPUT = Path(__file__).parent.parent / "dbt" / "seeds" / "holidays.csv"

# "public" adalah libur nasional, "government" adalah cuti bersama.
days = holidays.country_holidays(
    "ID", years=YEARS, categories=("public", "government"), language="id"
)
with OUTPUT.open("w", newline="") as file:
    writer = csv.writer(file, lineterminator="\n")
    writer.writerow(["date", "name"])
    writer.writerows(sorted(days.items()))
