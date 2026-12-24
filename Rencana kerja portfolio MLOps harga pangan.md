# Rencana kerja portfolio MLOps harga pangan

24 Des 2026 · @mas mas jawa

## Hasil akhir

Sistem ini mengambil harga cabai harian, memprediksi harga 7 hari ke depan per kota, lalu memantau apakah prediksinya masih akurat. Semuanya jalan di PC sendiri dengan Docker dulu; cloud menyusul di tahap terakhir.

- **Cakupan awal:** cabai merah dan cabai rawit di 5 kota.
- **Sumber data:** [PIHPS Bank Indonesia](https://www.bi.go.id/hargapangan/Informasi/FAQ), yang terbit tiap hari kerja. Jalur datanya bukan API resmi, jadi pipeline harus tahan perubahan.
- **Data mentah tidak masuk repo publik**, karena situs BI mencantumkan “Semua Hak Dilindungi”.
- **Ukuran berhasil:** error model lebih kecil daripada tebakan “harga tetap”.

## Daftar pekerjaan

Ada 8 tahap, dikerjakan berurutan. Tahap 0–3 sudah cukup untuk versi pertama yang bisa ditunjukkan.

| Tahap | Yang dikerjakan | Selesai kalau |
| --- | --- | --- |
| 0. Fondasi | Repo, struktur folder, Docker Compose, linter, tes, CI di GitHub Actions | Semua layanan menyala dengan satu perintah dan CI hijau |
| 1. Ambil data | Skrip pengambil data PIHPS per kota, simpan mentah ke PostgreSQL, backfill dari 2017 | Skrip bisa diulang tanpa data ganda |
| 2. Olah data | Model dbt (staging lalu mart), tes kualitas data, fitur lag, rata-rata bergerak, dan hari raya | Semua tes dbt lolos |
| 3. Model | Tebakan “harga tetap” sebagai pembanding, lalu LightGBM; eksperimen dan registry di MLflow | Hasil model dan pembanding tercatat, diuji pada periode waktu yang belum dilihat model |
| 4. Orkestrasi | DAG Airflow untuk ambil data harian, prediksi, dan latih ulang berkala | Pipeline jalan otomatis 5 hari kerja berturut-turut |
| 5. Penyajian | Prediksi batch ke PostgreSQL dan API dengan FastAPI | API mengembalikan prediksi 7 hari untuk kota yang dipilih |
| 6. Monitoring | Evidently dan Grafana: data terlambat, pergeseran data, error prediksi; latih ulang saat error melewati batas | Peringatan muncul saat diuji dengan data rusak |
| 7. Cloud dan etalase | Terraform ke Azure, deployment otomatis, README, diagram arsitektur, dan demo | Orang lain bisa menjalankan proyek hanya dari README |

Tahap 7 bisa menimbulkan biaya Azure, jadi pilihan layanan dan perkiraan biayanya dibahas dulu sebelum ada yang dibuat.

## Persiapan VS Code dan Claude Code

PC yang dipakai menjalankan Ubuntu 26.04 dengan RAM 16 GB, jadi proyek bisa langsung jalan tanpa WSL. Saat diuji tanpa beban kerja, keempat layanan memakai sekitar 1,7 GB RAM.

### Dipasang di PC

- [x] Docker Engine 29 dan Compose 5
- [x] Git 2.53
- [ ] `make` (cek dengan `make --version`)
- [ ] [uv](https://docs.astral.sh/uv/). Python 3.14 di PC tidak dipakai; uv menyiapkan Python 3.12 khusus proyek ini.
- [ ] VS Code [versi 1.94.0 atau lebih baru](https://code.claude.com/docs/en/vs-code.md)
- [ ] Akun Claude berbayar (Pro, Max, Ultra, Team, atau Enterprise) atau akun Claude Console. [Paket gratis tidak mencakup Claude Code](https://code.claude.com/docs/en/setup).

Terraform dan Azure CLI baru diperlukan di tahap 7.

### Ekstensi VS Code

VS Code menawarkan semuanya saat folder proyek dibuka.

- [ ] Claude Code. Ekstensi ini sudah membawa Claude Code sendiri, jadi cukup masuk dengan akun Claude.
- [ ] Python dan Jupyter
- [ ] Ruff
- [ ] Container Tools (Docker)
- [ ] YAML

### File yang disiapkan Claude di repo

| File | Gunanya |
| --- | --- |
| `CLAUDE.md` | Konteks proyek, aturan kode, dan perintah penting yang dibaca Claude Code tiap sesi |
| `docs/ROADMAP.md` | Tahap di atas dalam bentuk tugas kecil, supaya tiap sesi mengerjakan satu tugas |
| `docs/DATA_SOURCE.md` | Catatan jalur data PIHPS, parameternya, dan batasannya |
| `.vscode/extensions.json`, `.vscode/settings.json` | VS Code menawarkan ekstensi yang tepat dan memakai format kode yang sama |
| `docker-compose.yml`, `.env.example` | PostgreSQL, MLflow, Airflow, dan Grafana, tanpa kata sandi di repo |
| `pyproject.toml`, `Makefile`, `.pre-commit-config.yaml` | Versi paket, perintah singkat, dan pemeriksaan sebelum commit |

### Cara kerja per tugas

1. Buka folder proyek di VS Code, lalu buka panel Claude Code.
2. Minta Claude membuat rencana untuk satu tugas dari `docs/ROADMAP.md`, dan baca rencananya sebelum disetujui.
3. Setelah kode selesai, jalankan tes dan minta penjelasan bagian yang belum jelas. Ini penting karena isi portfolio bisa ditanyakan saat wawancara.
4. Commit satu tugas dalam satu pull request.

## Yang sudah dipastikan

- **Komputer:** Ubuntu 26.04, Intel i3-10100, RAM 16 GB, RTX 2060 SUPER. Model proyek ini tidak butuh GPU.
- **Kota awal:** Jakarta Pusat, Bandung, Semarang, Surabaya, dan Medan.
- **Repo:** `harga-pangan-mlops`, privat dulu.
