# Sumber data: PIHPS Bank Indonesia

Diperiksa 24 Desember 2026. Ini endpoint internal yang dipakai halaman [tabel harga PIHPS](https://www.bi.go.id/hargapangan/TabelHarga/PasarTradisionalDaerah), **bukan API resmi**, jadi bisa berubah tanpa pemberitahuan.

## Permintaan

`GET https://www.bi.go.id/hargapangan/WebSite/TabelHarga/GetGridDataDaerah`

| Parameter | Nilai | Arti |
|---|---|---|
| `price_type_id` | `1` | Pasar tradisional |
| `comcat_id` | `cat_7,cat_8` | Cabai merah, cabai rawit |
| `province_id` | mis. `13` | Kode provinsi |
| `regency_id` | mis. `34` | Kode kota |
| `market_id` | kosong | Semua pasar |
| `tipe_laporan` | `1` | Laporan harian |
| `start_date`, `end_date` | `2026-12-21` | Rentang tanggal |

Rentang dua tahun dalam satu permintaan berhasil saat diuji.

## Bentuk respons

Tiap baris adalah komoditas dan tiap tanggal menjadi kolom:

```json
{"data": [{"no": "I", "name": "Cabai Merah", "level": 1, "21/12/2026": "10,000", "22/12/2026": "-"}]}
```

(Harga di contoh ini buatan.)

- `level` 1 adalah kategori, `level` 2 adalah jenisnya (`com_13` merah besar, `com_14` merah keriting, `com_15` rawit hijau, `com_16` rawit merah).
- Tanggal berformat `DD/MM/YYYY`.
- Harga berupa teks dengan koma sebagai pemisah ribuan, dalam rupiah per kg.
- `-` berarti tidak ada data. Nama komoditas kadang diakhiri spasi.

## Kota

| Kota | `province_id` | `regency_id` | Data cabai pertama |
|---|---|---|---|
| Jakarta Pusat | 13 | 34 | 2017-07-10 |
| Bandung | 12 | 27 | 2017-08-16 |
| Semarang | 14 | 35 | 2017-04-12 |
| Surabaya | 16 | 42 | 2017-04-07 |
| Medan | 2 | 4 | 2017-03-31 |

Tanggal pertama dicari mulai 1 Januari 2017; data sebelum itu belum diperiksa. Kode lain tersedia di `GetRefProvince` dan `GetRefRegency?price_type_id=1&ref_prov_id=<kode>`.

## Jebakan

1. **Beberapa provinsi dalam satu permintaan digabung menjadi satu angka.** Ambil satu kota per permintaan.
2. **Hanya hari kerja.** Menurut [FAQ PIHPS](https://www.bi.go.id/hargapangan/Informasi/FAQ), data hari itu terbit sekitar pukul 13.00 WIB dan bisa direvisi sampai hari berikutnya. Ambil ulang beberapa hari terakhir setiap kali pipeline jalan.
3. **Harga sering tidak berubah.** Di DKI Jakarta (2 Des 2024 sampai 2 Des 2025), harga cabai sama dengan hari sebelumnya pada sekitar 40–55% hari. Tebakan "harga tetap" jadi pembanding yang kuat.
4. **Hari libur nasional kadang terisi `-`,** kadang harga terakhir diulang. Di Jakarta Pusat, hari libur mulai sering terisi sejak 2023.
5. **Ada celah panjang di Surabaya:** pada backfill 24 Desember 2026, jarak terpanjang antara dua tanggal berisi harga adalah 77 hari. Di empat kota lain paling lama 11 hari.

## Pemakaian

Situsnya mencantumkan "Semua Hak Dilindungi" dan halaman yang diperiksa tidak memuat izin penggunaan ulang. Simpan data hanya di komputer sendiri, jangan unggah data mentah ke repo, dan sebutkan sumbernya.
