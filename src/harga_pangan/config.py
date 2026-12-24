"""Pengaturan proyek: koneksi database, kota, dan komoditas."""

from dataclasses import dataclass

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Dibaca dari environment variable, lalu dari file .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    postgres_host: str = "127.0.0.1"
    postgres_port: int = 55432
    postgres_user: str
    postgres_password: SecretStr
    postgres_db: str = "warehouse"
    mlflow_tracking_uri: str = "http://127.0.0.1:55000"


@dataclass(frozen=True)
class City:
    """Kota dengan kode provinsi dan kode kota milik PIHPS."""

    name: str
    province_id: int
    regency_id: int


CITIES = (
    City("Jakarta Pusat", province_id=13, regency_id=34),
    City("Bandung", province_id=12, regency_id=27),
    City("Semarang", province_id=14, regency_id=35),
    City("Surabaya", province_id=16, regency_id=42),
    City("Medan", province_id=2, regency_id=4),
)

# Kode kategori PIHPS.
COMMODITIES = {"cat_7": "Cabai Merah", "cat_8": "Cabai Rawit"}

# Nama model di registry MLflow, dan alias versi yang dipakai untuk prediksi.
MODEL_NAME = "harga-cabai"
CHAMPION = "champion"
