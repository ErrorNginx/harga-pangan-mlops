"""API prediksi harga. Hanya membaca hasil prediksi batch, tidak menjalankan model."""

from datetime import date, datetime
from typing import Annotated

import psycopg
from fastapi import Depends, FastAPI, HTTPException
from psycopg.rows import class_row
from pydantic import BaseModel

from harga_pangan.config import CITIES, COMMODITIES
from harga_pangan.db import connect

app = FastAPI(title="Harga Pangan", description="Prediksi harga cabai 7 hari ke depan per kota.")


def to_slug(name: str) -> str:
    """Nama di alamat URL: "Jakarta Pusat" menjadi "jakarta-pusat"."""
    return name.lower().replace(" ", "-")


CITY_BY_SLUG = {to_slug(city.name): city.name for city in CITIES}
COMMODITY_BY_SLUG = {to_slug(name): name for name in COMMODITIES.values()}


class Prediction(BaseModel):
    city: str
    commodity: str
    date: date
    price: int
    target_date: date
    predicted_price: int
    model_version: str
    predicted_at: datetime


def get_connection():
    try:
        conn = connect()
    except psycopg.OperationalError as error:
        raise HTTPException(503, "Database tidak bisa dihubungi") from error
    with conn:
        yield conn


Connection = Annotated[psycopg.Connection, Depends(get_connection)]


def find_name(names: dict[str, str], slug: str) -> str:
    if slug not in names:
        raise HTTPException(404, f"{slug!r} tidak dikenal. Pilihan: {', '.join(names)}")
    return names[slug]


@app.get("/health")
def health(conn: Connection) -> dict[str, str]:
    conn.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/prediksi/{kota}/{komoditas}")
def latest_prediction(kota: str, komoditas: str, conn: Connection) -> Prediction:
    """Prediksi terbaru, misalnya /prediksi/jakarta-pusat/cabai-merah. Harga dalam rupiah per kg."""
    city = find_name(CITY_BY_SLUG, kota)
    commodity = find_name(COMMODITY_BY_SLUG, komoditas)
    with conn.cursor(row_factory=class_row(Prediction)) as cur:
        prediction = cur.execute(
            """
            SELECT city, commodity, date, price, target_date, predicted_price,
                   model_version, predicted_at
            FROM predictions.daily
            WHERE city = %s AND commodity = %s
            ORDER BY date DESC
            LIMIT 1
            """,
            (city, commodity),
        ).fetchone()
    if prediction is None:
        raise HTTPException(404, "Belum ada prediksi")
    return prediction
