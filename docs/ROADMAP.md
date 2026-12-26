# Roadmap

Kerjakan dari atas ke bawah, satu tugas per sesi dan satu pull request per tugas. Tahap 0–3 cukup untuk versi pertama.

## Tahap 0: Fondasi

- [x] Struktur repo, Docker Compose, linter, dan tes
- [x] `make up` dan semua tes lolos di komputer sendiri
- [x] CI hijau di GitHub

## Tahap 1: Ambil data

- [x] 1.1 Parser: ubah respons PIHPS (tanggal sebagai kolom) menjadi baris `kota, komoditas, tanggal, harga`. Tes untuk `-`, koma ribuan, dan nama berspasi.
- [x] 1.2 Klien HTTP: satu kota per permintaan, timeout, coba ulang, dan jeda. Tes tanpa memanggil situs BI.
- [x] 1.3 Tabel di schema `raw`: simpan respons asli, lalu hapus dan isi ulang baris harga per kota dan rentang tanggal.
- [x] 1.4 Perintah `backfill` dari 2017 dan `harian` yang mengambil ulang 7 hari terakhir.

**Selesai kalau** perintah yang sama dijalankan dua kali dan jumlah baris tidak berubah.

## Tahap 2: Olah data

- [x] 2.1 Proyek dbt dengan model staging dan tes `not_null`, `unique`, serta batas harga wajar
- [x] 2.2 Kalender hari kerja dan hari libur nasional, termasuk Ramadan dan Lebaran
- [x] 2.3 Mart fitur: lag, rata-rata bergerak, perubahan harga, dan target 7 hari kalender ke depan
- [x] 2.4 Tes yang membuktikan fitur tidak memakai data masa depan

**Selesai kalau** `dbt build` lolos dari database kosong yang sudah di-backfill.

## Tahap 3: Model

- [x] 3.1 Pembanding "harga tetap" dan evaluasi berbasis waktu (MAE per kota dan komoditas)
- [x] 3.2 LightGBM dengan pencatatan ke MLflow
- [x] 3.3 Model terbaik masuk registry hanya kalau mengalahkan pembanding
- [x] 3.4 Tulis hasil apa adanya di README, termasuk kota yang modelnya kalah

**Selesai kalau** hasil model dan pembanding bisa dilihat berdampingan di MLflow.

## Tahap 4: Orkestrasi

- [x] 4.1 Image Airflow yang memuat kode proyek
- [x] 4.2 DAG harian: ambil data, dbt, prediksi
- [x] 4.3 DAG latih ulang berkala
- [ ] 4.4 Pemberitahuan saat DAG gagal lewat bot Telegram. Kode dan callback sudah diuji; tinggal mengisi token di `.env` dan memastikan pesannya sampai.

**Selesai kalau** DAG harian sukses 5 hari kerja berturut-turut.

## Tahap 5: Penyajian

- [x] 5.1 Simpan prediksi batch beserta versi modelnya
- [x] 5.2 FastAPI: `/health` dan `/prediksi/{kota}/{komoditas}`
- [x] 5.3 Image Docker dan tes integrasi API

**Selesai kalau** API mengembalikan prediksi terbaru dan versi model yang dipakai.

## Tahap 6: Monitoring

- [x] 6.1 Dasbor Grafana: kesegaran data, harga, prediksi, dan error sebenarnya
- [x] 6.2 Laporan pergeseran data dengan Evidently
- [x] 6.3 Peringatan, lalu latih ulang saat error melewati batas

**Selesai kalau** data rusak yang sengaja dimasukkan memicu peringatan.

## Tahap 7: Etalase

Proyek ini sengaja hanya jalan lokal dengan Docker, tanpa layanan cloud.

- [x] 7.1 Uji README dari clone baru: proyek menyala tanpa langkah yang tidak tertulis
- [ ] 7.2 README akhir, demo, dan cerita keputusan teknis
- [x] 7.3 Pastikan tidak ada data mentah atau rahasia di riwayat Git

**Selesai kalau** orang lain bisa menjalankan proyek hanya dari README.

## Tahap 8: Kasus nyata Airflow

- [x] 8.1 Satu task per kota (*dynamic task mapping*)
- [x] 8.2 Pool untuk membatasi permintaan ke BI
- [x] 8.3 Sensor untuk harga yang terlambat terbit
- [x] 8.4 Asset sebagai penghubung antar DAG
- [x] 8.5 Backfill per bulan dari respons yang tersimpan
- [x] 8.6 Beberapa kandidat model dilatih berdampingan
- [x] 8.7 Persetujuan manusia sebelum model baru dipakai

**Selesai kalau** setiap kasus diuji dengan kegagalan buatan dan hasilnya ditulis di [AIRFLOW.md](AIRFLOW.md).
