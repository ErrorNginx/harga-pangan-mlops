# Harga Pangan MLOps

Portfolio MLOps milik seorang data engineer: prediksi harga cabai 7 hari ke depan untuk 5 kota di Indonesia.

## Cara bekerja

- Jawab dalam bahasa Indonesia. Nama fungsi dan variabel memakai bahasa Inggris; komentar memakai bahasa Indonesia.
- Kerjakan satu tugas dari `docs/ROADMAP.md` per sesi. Tunjukkan rencana singkat dulu, lalu tulis kode.
- Pemilik repo harus bisa menjelaskan kode ini saat wawancara. Setelah selesai, jelaskan keputusan penting dan alternatifnya. Pilih solusi yang sederhana.
- Centang tugas di roadmap hanya setelah syarat "Selesai kalau" terpenuhi dan sudah dijalankan.
- Jangan menulis angka hasil model di README kalau angkanya tidak berasal dari run yang benar-benar dijalankan.

## Perintah

- `make up`, `make down`, `make ps`: layanan Docker
- `make lint`, `make format`: ruff
- `make test`: tes cepat tanpa Docker
- `make test-integration`: butuh `make up`
- Tambah paket dengan `uv add <paket>`, bukan `pip install`. Python host versi 3.14 tidak dipakai; proyek memakai 3.12 lewat uv.

## Struktur

- `src/harga_pangan/`: kode utama. Kota, komoditas, dan koneksi ada di `config.py`.
- `dags/`: DAG Airflow. Isinya tipis dan hanya memanggil kode di `src/`.
- `docker/`, `monitoring/`: konfigurasi layanan
- `docs/DATA_SOURCE.md`: wajib dibaca sebelum menyentuh pengambilan data

## Aturan penting

- Data PIHPS berasal dari endpoint internal, bukan API resmi. Beri jeda antar permintaan, simpan respons mentah, dan jangan mengambil ulang data yang sudah ada tanpa alasan.
- Tes tidak boleh memanggil situs BI. Pakai contoh respons kecil buatan sendiri.
- Data mentah, `.env`, dan kata sandi tidak boleh masuk Git.
- Data dibagi train/test berdasarkan waktu, tidak pernah acak. Fitur hanya boleh memakai data yang sudah tersedia pada tanggal prediksi.
- Setiap model dibandingkan dengan tebakan "harga tetap" pada periode yang sama.
- Komputer ini juga menjalankan proyek lain di Docker. Jangan jalankan `docker system prune`, `docker volume prune`, atau menghentikan container di luar proyek `harga-pangan`. Tanya dulu sebelum `docker compose down -v`, karena itu menghapus database.
