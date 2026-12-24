# Harga Pangan MLOps

Prediksi harga cabai merah dan cabai rawit **7 hari ke depan per kota** di Indonesia, dari pengambilan data harian sampai pemantauan model.

> Status: **Tahap 2 (olah data) selesai**. Model belum ada. Lihat [docs/ROADMAP.md](docs/ROADMAP.md).

## Masalah

Harga cabai bisa berubah tajam dalam hitungan hari. Proyek ini memprediksi harganya di lima kota (Jakarta Pusat, Bandung, Semarang, Surabaya, Medan) dan terus mengecek apakah prediksinya masih lebih baik daripada tebakan sederhana "harga minggu depan sama dengan hari ini".

## Rancangan

```mermaid
flowchart LR
  A[PIHPS Bank Indonesia] --> B[(PostgreSQL raw)]
  B --> C[dbt: staging dan mart]
  C --> D[Latih model]
  D --> E[MLflow registry]
  E --> F[Prediksi batch]
  C --> F
  F --> G[FastAPI]
  F --> H[Evidently dan Grafana]
  H -- error naik --> D
```

Airflow menjalankan alurnya setiap hari kerja.

## Menjalankan di komputer sendiri

Kebutuhan: Linux, Docker dengan Compose, Git, `make`, dan [uv](https://docs.astral.sh/uv/). uv mengunduh Python 3.12 sendiri kalau belum ada.

```bash
make setup             # pasang paket dan buat .env
# ganti kata sandi di .env, huruf dan angka saja
make up                # nyalakan semua layanan
make test
make test-integration
make backfill          # ambil data dari 2017, sekitar 4 menit
make harian            # ambil ulang 7 hari terakhir
make dbt               # bangun tabel fitur dan jalankan tes kualitas data
```

| Layanan | Alamat | Login |
|---|---|---|
| Airflow | http://localhost:58080 | tanpa login |
| MLflow | http://localhost:55000 | tanpa login |
| Grafana | http://localhost:53000 | `admin` dan kata sandi di `.env` |
| PostgreSQL | `localhost:55432` | dari `.env` |

Semua port hanya bisa dibuka dari komputer itu sendiri. `make down` mematikan layanan tanpa menghapus data.

Kata sandi PostgreSQL di `.env` hanya dibaca saat database pertama kali dibuat. Mengubahnya setelah itu tidak mengubah kata sandi di database.

## Sumber data

Data berasal dari [PIHPS Nasional, Bank Indonesia](https://www.bi.go.id/hargapangan). Data mentah tidak disertakan di repo ini. Detailnya ada di [docs/DATA_SOURCE.md](docs/DATA_SOURCE.md).

## Kredit

Struktur belajarnya terinspirasi [MLOps Zoomcamp](https://github.com/DataTalksClub/mlops-zoomcamp) dari DataTalks.Club. Masalah, data, dan kode di repo ini dibuat sendiri.
