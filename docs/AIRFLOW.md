# Masalah yang diselesaikan Airflow di proyek ini

Ada lima DAG. Panah berarti "memulai", lewat asset dan bukan lewat jam.

```mermaid
flowchart LR
  harian -- data_siap --> prediksi
  prediksi -- error_naik --> latih_ulang
  latih_ulang -- model_baru --> prediksi
  olah_ulang
  pergeseran_data
```

| DAG | Kapan jalan |
|---|---|
| `harian` | Hari kerja pukul 15.00 WIB |
| `prediksi` | Setelah data siap atau model baru dipakai |
| `latih_ulang` | Tanggal 1 pukul 09.00, atau saat error melewati batas |
| `olah_ulang` | Setiap awal bulan untuk bulan sebelumnya, atau lewat Backfill |
| `pergeseran_data` | Senin pukul 10.00 |

## Tujuh kasus

### 1. Satu kota gagal, semua ikut diulang

- **Solusi:** *dynamic task mapping*. `daftar_kota` membaca kota dari `config.py`, lalu Airflow membuat satu task `ambil_data` per kota. Menambah kota tidak perlu mengubah DAG.
- **Bukti:** server tiruan menolak Medan dua kali. Empat kota lain diminta sekali saja, Medan tiga kali, lalu run-nya sukses.
- **Alternatif:** perulangan di satu task. Lebih sederhana, tetapi satu kegagalan mengulang semuanya.
- **Kekurangan:** kalau satu kota tetap gagal, `olah_data` tidak jalan untuk semua kota.

### 2. Terlalu banyak permintaan ke satu sumber

- **Solusi:** *pool* `pihps` dengan satu slot. Semua task yang memanggil BI memakainya, di DAG mana pun.
- **Bukti:** lima task siap bersamaan, tetapi server tiruan tidak pernah menerima dua permintaan sekaligus.
- **Alternatif:** `max_active_tis_per_dag`. Hanya membatasi satu task yang sama, bukan semua yang memakai sumber itu.

### 3. Data sumber terlambat terbit

- **Solusi:** *sensor* `tunggu_harga` mengecek satu kota tiap 30 menit, paling lama 3 jam. Dengan `mode="reschedule"`, slotnya dilepas selama menunggu. Kalau waktunya habis, sensor dilewati dan pipeline tetap mengambil revisi hari sebelumnya, karena hari libur memang sering kosong.
- **Bukti:** harga yang "terbit" di tengah penantian langsung diambil. Saat tidak pernah terbit, sensor dilewati dan lima kota tetap diambil.
- **Alternatif:** memundurkan jadwal ke sore hari. Tetap menebak, dan prediksi selalu terlambat.

### 4. Pipeline B harus jalan setelah data A siap

- **Solusi:** *asset*. `data_siap` hanya terbit kalau semua tes dbt lolos.
- **Bukti:** `prediksi` jalan sendiri setelah `harian` selesai, dan sekali lagi setelah model baru disetujui.
- **Alternatif:** dua jadwal yang diberi jeda. Kalau A terlambat, B memakai data lama tanpa ada yang tahu.

### 5. Mengolah ulang data periode lama

- **Solusi:** *backfill* di DAG `olah_ulang`. Satu run mewakili satu bulan, dan harganya dibangun ulang dari respons BI yang tersimpan, **tanpa memanggil BI**.
- **Bukti:** harga tahun 2020 (2.426 baris) sengaja dirusak, lalu dipulihkan dengan 12 run. Sidik jari datanya sama persis dengan sebelum dirusak.
- **Alternatif:** skrip sekali pakai. Tidak ada catatan bulan mana yang sudah selesai atau gagal.

### 6. Memilih model terbaik

- **Solusi:** tiga kandidat dilatih berdampingan, paling banyak dua sekaligus supaya RAM cukup. Pemenangnya dipilih dari MAE dua tahun **validasi**, baru diuji di periode tes. Kalau dipilih dari periode tes, angka akhirnya terlalu bagus.
- **Hasil:** latihan 26 Desember 2026 dengan data sampai 24 Desember 2026.

| Kandidat | MAE validasi |
|---|---:|
| `boosting-kecil` (dipakai) | 4.579 |
| `boosting-besar` | 4.651 |
| `random-forest` | 4.663 |

- **Kekurangan:** kandidatnya sedikit dan semuanya dari LightGBM. Selisihnya di bawah 2%.

### 7. Model baru perlu izin manusia

- **Solusi:** *human-in-the-loop*. Task `setujui` menampilkan MAE model baru, MAE "harga tetap", dan model yang sedang dipakai. Tanpa jawaban dalam 3 hari, model lama tetap dipakai.
- **Bukti:** setelah disetujui, versi baru dipakai dan prediksi diperbarui. Setelah ditolak, versi lama tetap dipakai.
- **Kekurangan:** saat error naik, model lama bisa terpakai sampai 3 hari lagi. Airflow di sini juga tanpa login, jadi siapa yang menyetujui tidak tercatat.

Semua kegagalan di atas diuji pada 26 Desember 2026 di salinan database dengan server BI tiruan. Jeda tunggunya dipendekkan menjadi hitungan detik. Data asli tidak dipakai untuk uji ini.

## Mencoba sendiri

- **Persetujuan:** buka DAG `latih_ulang`, tekan Trigger, tunggu sampai task `setujui` menunggu, lalu pilih Approve atau Reject.
- **Backfill:** buka DAG `olah_ulang`, tekan Trigger, pilih Backfill, lalu isi rentang tanggal. Atau lewat terminal:

  ```bash
  docker compose exec airflow airflow backfill create --dag-id olah_ulang \
    --from-date 2020-01-01 --to-date 2020-12-31 --reprocess-behavior completed
  ```

  DAG-nya harus aktif. Kalau dijeda, run backfill hanya mengantre. Setelah selesai, jalankan `make dbt`.

## Yang tidak dikerjakan Airflow di sini

- **Kubernetes, banyak worker, dan server cadangan:** baru berarti kalau ada beberapa mesin.
- **Data per detik:** itu tugas alat streaming seperti Kafka. Harga BI terbit sekali sehari.
- **Melayani permintaan prediksi:** itu tugas API.
- **Mengolah data di dalam Airflow:** Airflow hanya memanggil perintah. Kodenya ada di `src/` dan dbt, jadi bisa diuji tanpa Airflow.
