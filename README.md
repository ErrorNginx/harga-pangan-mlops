# Harga Pangan MLOps

Prediksi harga cabai merah dan cabai rawit **7 hari ke depan per kota** di Indonesia, dari pengambilan data harian sampai pemantauan model.

> Status: **Tahap 6 (monitoring)**. Pipeline harian, API, dan pemantauan jalan di komputer sendiri dengan Docker. Proyek ini sengaja tidak memakai layanan cloud. Lihat [docs/ROADMAP.md](docs/ROADMAP.md).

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

Airflow menjalankan alurnya setiap hari kerja pukul 15.00 WIB, dan melatih ulang model setiap tanggal 1.

## Hasil

Rata-rata kesalahan (MAE) dalam rupiah per kg, untuk prediksi 7 hari ke depan yang dibuat antara 24 Desember 2025 dan 16 Desember 2026. Data ini tidak dipakai saat melatih atau memilih konfigurasi model. Sumbernya run MLflow pada 24 Desember 2026.

| Kota | Komoditas | Harga tetap | LightGBM | Selisih |
|---|---|---:|---:|---:|
| Bandung | Cabai Merah | 4.620 | 3.698 | −20,0% |
| Bandung | Cabai Rawit | 4.113 | 3.779 | −8,1% |
| Jakarta Pusat | Cabai Merah | 4.666 | 3.726 | −20,1% |
| Jakarta Pusat | Cabai Rawit | 4.262 | 4.195 | −1,6% |
| Medan | Cabai Merah | 5.845 | 5.842 | −0,1% |
| Medan | Cabai Rawit | 4.719 | 4.614 | −2,2% |
| Semarang | Cabai Merah | 4.411 | 4.036 | −8,5% |
| Semarang | Cabai Rawit | 4.646 | 4.453 | −4,2% |
| Surabaya | Cabai Merah | 4.706 | 4.183 | −11,1% |
| Surabaya | Cabai Rawit | 5.367 | 5.200 | −3,1% |
| **Semua** | | **4.738** | **4.377** | **−7,6%** |

Cara membacanya:

- Model paling membantu untuk cabai merah di Jakarta Pusat dan Bandung.
- **Di Medan model praktis seri dengan tebakan sederhana.** Untuk cabai rawit di Jakarta Pusat dan Surabaya keunggulannya juga tipis.
- Kesalahan Rp4.377 masih besar untuk keputusan belanja harian. Lonjakan harga mendadak tetap sulit ditebak.
- Hasil ini berasal dari satu periode tes, jadi keunggulan yang kecil bisa saja kebetulan.
- Tes memakai harga setelah revisi BI. Pada pemakaian nyata, harga terbaru mungkin belum direvisi.

## Pemantauan

DAG `harian` memeriksa hasilnya sendiri setelah membuat prediksi:

| Masalah | Batas | Akibat |
|---|---|---|
| Data rusak | Tes dbt gagal, misalnya harga di luar 5.000–300.000 | Prediksi tidak dibuat, DAG gagal |
| Data terlambat | Lebih dari 2 hari kerja tanpa harga baru | DAG gagal |
| Prediksi memburuk | Error 28 hari terakhir lebih dari 1,15 kali error "harga tetap" | DAG gagal dan latih ulang dipicu |

DAG yang gagal mengirim pesan Telegram kalau tokennya diisi. Batas 1,15 dipilih karena selama dua tahun backtest rasionya paling tinggi 1,138. Error baru dinilai setelah ada 50 prediksi yang harga sebenarnya sudah diketahui.

Dasbor Grafana menampilkan kesegaran data, prediksi, dan error. Laporan pergeseran data mingguan dari Evidently ada di MLflow, eksperimen `pemantauan`.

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
make latih             # latih model, hasilnya ada di MLflow
```

| Layanan | Alamat | Login |
|---|---|---|
| Airflow | http://localhost:58080 | tanpa login |
| MLflow | http://localhost:55000 | tanpa login |
| API | http://localhost:58000/docs | tanpa login |
| Grafana | http://localhost:53000 | `admin` dan kata sandi di `.env` |
| PostgreSQL | `localhost:55432` | dari `.env` |

Semua port hanya bisa dibuka dari komputer itu sendiri. `make down` mematikan layanan tanpa menghapus data.

Kata sandi PostgreSQL di `.env` hanya dibaca saat database pertama kali dibuat. Mengubahnya setelah itu tidak mengubah kata sandi di database.

Kalau DAG tidak muncul di Airflow setelah pindah branch Git, jalankan `docker compose restart airflow`. Git bisa mengganti folder `dags/`, sehingga container masih melihat folder yang lama.

Untuk menerima pemberitahuan Telegram saat DAG gagal, isi `TELEGRAM_BOT_TOKEN` dan `TELEGRAM_CHAT_ID` di `.env`, lalu jalankan `make up` lagi.

## Sumber data

Data berasal dari [PIHPS Nasional, Bank Indonesia](https://www.bi.go.id/hargapangan). Data mentah tidak disertakan di repo ini. Detailnya ada di [docs/DATA_SOURCE.md](docs/DATA_SOURCE.md).

## Kredit

Struktur belajarnya terinspirasi [MLOps Zoomcamp](https://github.com/DataTalksClub/mlops-zoomcamp) dari DataTalks.Club. Masalah, data, dan kode di repo ini dibuat sendiri.
