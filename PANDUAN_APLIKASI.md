# Panduan Aplikasi SOROT

Panduan ini menjelaskan cara kerja aplikasi SOROT dari sisi pengguna: alur data dari awal sampai akhir,
fungsi setiap halaman dashboard, dan cara membaca hasilnya. Detail teknis untuk pengembang ada di
`README.md`.

> **Penafian.** Skor dan label di SOROT adalah indikator statistik dari data publik untuk riset dan
> pengawasan. SOROT tidak menuduh siapa pun melakukan manipulasi dan tidak memberi rekomendasi jual/beli
> saham. Label "Tinggi" berarti emiten itu layak diperiksa lebih lanjut, bukan bukti pelanggaran.

## Daftar isi

1. [Gambaran singkat](#1-gambaran-singkat)
2. [Menyiapkan dan membuka aplikasi](#2-menyiapkan-dan-membuka-aplikasi)
3. [Alur aplikasi](#3-alur-aplikasi)
4. [Navigasi dan elemen umum](#4-navigasi-dan-elemen-umum)
5. [Fungsi setiap halaman](#5-fungsi-setiap-halaman)
6. [Cara kerja analisis di balik angka](#6-cara-kerja-analisis-di-balik-angka)
7. [Padanan perintah terminal](#7-padanan-perintah-terminal)
8. [Berkas masukan dan keluaran](#8-berkas-masukan-dan-keluaran)
9. [Pemecahan masalah](#9-pemecahan-masalah)
10. [Etika dan keamanan data](#10-etika-dan-keamanan-data)

---

## 1. Gambaran singkat

SOROT mendeteksi dini risiko manipulasi saham di Bursa Efek Indonesia dari dua sumber data publik.

| Sumber | Yang dicari | Hasil di dashboard |
|---|---|---|
| Pesan kanal Telegram publik tentang saham | Pesan hampir identik di banyak kanal, kanal yang menyebut saham yang sama dalam waktu berdekatan, lonjakan sebutan per jam, dan volume perdagangan sesudahnya | Ringkasan, Jelajah saham, Jaringan & kanal |
| Daftar pemegang saham di atas 1% (KSEI) yang diterbitkan BEI | Free float yang sebenarnya lebih kecil dari kelihatannya, pemegang yang menghilang tepat di bawah ambang 1% | Free float efektif, Ambang 1% |

Kedua kelompok sinyal itu digabung menjadi **label risiko** 0 sampai 100 per emiten. Setiap poin disertai
alasan tertulis. Setiap label dicatat di **transparency log** berbasis Merkle tree, jadi perubahan diam-diam
pada label lama akan ketahuan saat audit.

Aplikasi berjalan sebagai dashboard Streamlit di komputer sendiri (http://localhost:8501) dan hanya bisa
dibuka dari komputer itu.

---

## 2. Menyiapkan dan membuka aplikasi

### 2.1 Kebutuhan

- Python 3.10 atau lebih baru.
- Untuk mengumpulkan pesan baru: akun Telegram serta `TG_API_ID` dan `TG_API_HASH` dari
  https://my.telegram.org.
- Internet, untuk mengambil pesan Telegram dan harga saham dari Yahoo Finance.

### 2.2 Pemasangan (sekali saja)

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```

```powershell
.venv\Scripts\python -m pytest -q
```

Perintah terakhir menjalankan 138 tes tanpa jaringan dan tanpa login, untuk memastikan pemasangan benar.

### 2.3 Mengisi kredensial Telegram (`.env`)

1. Buka https://my.telegram.org, masuk, lalu pilih menu **API development tools** untuk mendapatkan
   `api_id` dan `api_hash`.
2. Salin `.env.example` menjadi `.env`, lalu isi `TG_API_ID` (angka) dan `TG_API_HASH`.
3. `TG_SESSION` boleh dibiarkan kosong. Kosong berarti nama session bawaan `sorot` (berkas `sorot.session`).

Ini satu-satunya langkah setup yang harus dilakukan di luar dashboard selain pemasangan (2.2) dan
menjalankan dashboard (2.4). Login Telegram dan pengunggahan PDF KSEI dilakukan dari dashboard.

### 2.4 Membuka dashboard

```powershell
.venv\Scripts\streamlit run app.py
```

Buka http://localhost:8501 di browser. Server hanya mendengarkan `localhost` (diatur di
`.streamlit/config.toml`) karena data berisi pesan hasil pengumpulan.

### 2.5 Login Telegram (sekali saja, dari dashboard)

Buka halaman **Jalankan pipeline**. Bila `.env` sudah lengkap tetapi belum ada session, panel
**Login Telegram** muncul di bawah metrik status.

1. Isi **Nomor HP**, boleh `081234567890` atau `+6281234567890`, lalu klik **Kirim kode**.
2. Telegram mengirim kode OTP ke aplikasi Telegram (atau lewat SMS). Isi **Kode OTP**, lalu klik **Masuk**.
3. Bila akun memakai verifikasi dua langkah, muncul kolom **Sandi verifikasi dua langkah**. Isi sandinya,
   lalu klik **Masuk** lagi.
4. Bila login berhasil, muncul pesan hijau dan metrik "Session Telegram" menjadi "sudah login". Tombol
   **Kumpulkan pesan** sekarang aktif.

Bila salah langkah atau kode kedaluwarsa, klik **Ulangi dari awal**. Kesalahan ditampilkan dalam Bahasa
Indonesia, misalnya kode salah atau kedaluwarsa, terlalu sering mencoba (dengan lama tunggu), API ID salah,
nomor belum terdaftar, atau tidak bisa terhubung ke Telegram.

Cara kerjanya:

- Selama login, dashboard memakai session sementara `sorot.login.session`. Berkas itu baru diganti nama
  menjadi `sorot.session` setelah login benar-benar berhasil. Membatalkan atau mengulang login menghapus
  session sementara, tetapi tidak menyentuh session utama.
- Nomor HP, kode OTP, dan sandi tidak disimpan. Yang tersimpan hanya berkas session di folder proyek.
- Login hanya untuk membaca kanal publik: tidak join kanal dan tidak mengirim pesan.

Bila `.env` belum ada atau belum lengkap, panel login tidak muncul. Yang muncul adalah peringatan berisi
petunjuk my.telegram.org, dan metrik "Kredensial (.env)" bernilai "belum ada" atau "belum lengkap".

Alternatif lewat terminal: jalankan pengambilan kecil, lalu masukkan nomor HP dan kode OTP saat diminta.

```powershell
.venv\Scripts\python collect.py --channel wigunainvestment --limit 5
```

Tanpa `.env` dan `sorot.session`, dashboard dan analisis tetap jalan dari data di folder `data/`. Hanya
pengumpulan pesan baru yang butuh login.

---

## 3. Alur aplikasi

### 3.1 Alur data dari sumber sampai dashboard

```mermaid
flowchart LR
    TG[Kanal Telegram publik] -->|collect.py| DB[(data/messages.db)]
    YF[Yahoo Finance] -->|fetch_prices.py| PX[inputs/prices.csv]
    DB -->|analyze.py| AN[Tabel analisis:<br/>mentions, dup, graf, burst, volume]
    PX --> AN
    PDF[PDF KSEI pemegang di atas 1%] -->|ownership.py all| OW[(data/ownership.db)]
    AN -->|sinyal promosi| OW
    OW --> TL[Transparency log<br/>Merkle tree]
    AN --> DASH[Dashboard Streamlit]
    OW --> DASH
    TL --> DASH
```

Urutannya dalam kata-kata:

| No | Tahap | Skrip | Masukan | Keluaran |
|---|---|---|---|---|
| 1 | Kumpulkan pesan | `collect.py` | `inputs/channels.txt`, `.env`, `sorot.session` | Tabel `messages` di `data/messages.db`, salinan mentah di `data/raw/` |
| 2 | Perbarui harga | `fetch_prices.py` | `inputs/idx_tickers.csv` | `inputs/prices.csv` (harga dan volume harian) |
| 3 | Analisis promosi | `analyze.py` | `messages`, `idx_tickers.csv`, `prices.csv`, `config.yaml` | Tabel `mentions`, `dup_clusters`, `dup_members`, `graph_edges`, `bursts` (plus rasio volume) |
| 4 | Laporan riset (opsional) | `research/*.py` | Hasil tahap 3 | `reports/laporan_riset_sorot.html` |
| 5 | Kepemilikan dan risiko | `ownership.py all` | PDF KSEI di `data/shareholders/pdf/` (diunggah lewat dashboard atau disalin manual), hasil tahap 3 | `data/ownership.db` (kepemilikan bitemporal, entitas, free float, kejadian ambang, label risiko) dan entri baru di transparency log |
| 6 | Baca hasil | `app.py` | Semua di atas | Delapan halaman dashboard |

Tahap 5 memakai hasil tahap 3 untuk sinyal promosi Telegram. Bila tahap 3 dijalankan ulang (misalnya
setelah pesan baru masuk), jalankan juga **Hitung ulang label risiko** supaya label ikut diperbarui.

### 3.2 Pemakaian pertama (belum ada data)

Saat `data/messages.db` belum ada, halaman analisis menampilkan peringatan "Belum ada data" dan tautan
**Ke Jalankan pipeline**. Langkahnya:

1. Isi `.env` (bagian 2.3) dan buka dashboard (bagian 2.4).
2. Di **Jalankan pipeline**, login Telegram lewat panel **Login Telegram** (bagian 2.5).
3. Buka **Kelola & ekspor > Kanal**, periksa daftar kanal, lalu simpan.
4. Unduh pengumuman **Pemegang Saham di atas 1% (KSEI)** dari situs BEI: lampiran data dan surat
   pengantarnya.
5. Kembali ke **Jalankan pipeline**, lalu jalankan tab-tabnya berurutan:
   1. **1 · Kumpulkan pesan**: pilih tanggal "Sejak", biarkan batas 0 untuk tanpa batas.
   2. **2 · Perbarui harga**: mulai minimal 20 hari bursa sebelum pesan pertama supaya baseline volume
      terbentuk.
   3. **3 · Analisis**: biarkan kelima langkah terpilih.
   4. **5 · Kepemilikan & risiko**: buka panel **Unggah PDF KSEI dari komputer** (terbuka otomatis saat
      folder PDF masih kosong), unggah PDF dari langkah 4, periksa tabel tebakan, klik **Simpan ke folder**,
      lalu klik **Impor + hitung semua**.
   5. **4 · Laporan riset**, bila perlu laporan HTML.
6. Buka **Ringkasan**. Semua halaman sekarang berisi data.

Semua langkah di atas berjalan di dashboard. Terminal hanya dibutuhkan untuk pemasangan, mengisi `.env`, dan
menjalankan `streamlit run app.py`.

### 3.3 Pemakaian rutin (pembaruan berkala)

| Kapan | Yang dijalankan di Jalankan pipeline |
|---|---|
| Ingin pesan terbaru | Tab 1 (hanya pesan baru yang diambil), lalu tab 3, lalu **Hitung ulang label risiko** di tab 5 |
| Harga sudah lama | Tab 2, lalu tab 3 dengan langkah `prices` saja |
| BEI menerbitkan daftar pemegang 1% baru atau koreksinya | Unggah PDF baru lewat panel **Unggah PDF KSEI dari komputer** di tab 5 (atau salin ke folder PDF), lalu **Impor + hitung semua** |
| Mengubah daftar ticker | Simpan di Kelola & ekspor, lalu tab 3 (minimal `mentions` dan langkah sesudahnya) |
| Mengubah parameter `config.yaml` | Simpan di Kelola & ekspor, lalu tab 3 dan tab 5 |
| Ingin memastikan log label tidak diubah | **Audit transparency log** di tab 5, atau tampilan Audit log di Label risiko |

Setelah proses selesai, dashboard membuang cache dan memuat ulang dengan sendirinya.

### 3.4 Alur investigasi (dari temuan ke bukti)

Contoh urutan kerja saat memeriksa satu saham:

1. **Ringkasan**: lihat tabel "Burst lintas kanal terbaru", naikkan "Minimal kanal" ke 3. Klik baris yang
   mencurigakan.
2. **Jelajah saham** terbuka untuk ticker itu. Lihat grafik pesan, harga, dan volume. Di tab **Burst**, klik
   jam burst untuk membaca pesan-pesannya. Di tab **Near-duplicate**, periksa pesan yang disalin ke banyak
   kanal.
3. Bila ada spanduk label risiko, klik **Lihat alasan** untuk membuka **Label risiko** dan membaca setiap
   poinnya beserta bukti di transparency log.
4. Dari Label risiko, klik **Kepemilikan** untuk membuka **Free float efektif** emiten itu, atau
   **Telegram** untuk kembali ke Jelajah saham.
5. Periksa kanal yang terlibat di **Jaringan & kanal > Profil kanal**: dari mana pesannya diteruskan dan
   dengan kanal mana ia sering menyebut saham yang sama.
6. Periksa **Ambang 1%** untuk melihat apakah ada pemegang yang menghilang tepat di bawah 1%.
7. Unduh buktinya dari tab **Ringkasan & unduh** di Jelajah saham atau dari **Kelola & ekspor > Ekspor**.

### 3.5 Tautan antarhalaman

Banyak tabel bisa diklik untuk berpindah halaman. Pilihan dibawa lewat `session_state`, jadi halaman
tujuan langsung terbuka pada saham atau kanal yang dipilih.

| Dari | Aksi | Membuka |
|---|---|---|
| Ringkasan | Klik baris burst | Jelajah saham, ticker itu |
| Jelajah saham | Tombol **Lihat alasan** | Label risiko, tampilan Per emiten |
| Jaringan & kanal > Profil kanal | Klik baris "Ticker teratas" | Jelajah saham, ticker itu |
| Jaringan & kanal > Semua kanal | Klik baris kanal | Profil kanal itu |
| Label risiko > Peringkat | Klik baris | Label risiko, tampilan Per emiten |
| Label risiko > Per emiten | Tombol **Kepemilikan** | Free float efektif, tampilan Per emiten |
| Label risiko > Per emiten | Tombol **Telegram** | Jelajah saham, ticker itu |
| Free float efektif > Peringkat | Klik baris | Free float efektif, tampilan Per emiten |
| Ambang 1% > Kejadian | Klik baris | Ambang 1%, tampilan Riwayat emiten |
| Halaman mana pun tanpa data | Tautan **Ke Jalankan pipeline** | Jalankan pipeline |

Jelajah saham juga menyimpan ticker di alamat URL (`?ticker=BUMI`), jadi alamat itu bisa disimpan sebagai
penanda.

### 3.6 Halaman dan data yang dibutuhkannya

| Halaman | Butuh | Bila belum ada |
|---|---|---|
| Ringkasan | `messages.db`; tabel `mentions` dan `bursts` untuk grafik ticker dan tabel burst | Peringatan dan tautan ke pipeline; bagian yang kurang diganti pesan info |
| Jelajah saham | Tabel `mentions`; `bursts`, `dup_clusters`, `prices.csv` untuk isi lengkap | Info "Tabel analisis belum ada" |
| Jaringan & kanal | `messages.db`; `graph_edges` untuk graf | Info tabel belum ada |
| Label risiko | Tabel `risk_labels` di `ownership.db` | Info dan tautan ke pipeline |
| Free float efektif | Tabel `ff_summary` di `ownership.db` | Info dan tautan ke pipeline |
| Ambang 1% | Tabel `holdings` dan `threshold_events` | Info dan tautan ke pipeline |
| Jalankan pipeline | Tidak ada | Menampilkan status kredensial dan session |
| Kelola & ekspor | Tidak ada (tab Ekspor butuh `messages.db`) | Tab Ekspor menampilkan "Belum ada data" |

---

## 4. Navigasi dan elemen umum

- **Sidebar kiri** berisi deskripsi singkat SOROT, penafian, dan menu halaman dalam tiga kelompok:
  - **Analisis**: Ringkasan, Jelajah saham, Jaringan & kanal.
  - **Kepemilikan & risiko**: Label risiko, Free float efektif, Ambang 1%.
  - **Operasional**: Jalankan pipeline, Kelola & ekspor.
- **Ringkasan** adalah halaman pembuka.
- **Waktu** selalu ditampilkan dalam WIB. Database menyimpan UTC.
- **Angka** memakai titik sebagai pemisah ribuan (12.345). Rasio volume ditulis dengan tanda ×
  (2,35× berarti 2,35 kali rata-rata).
- **Tombol tampilan** (segmented control) di bawah judul beberapa halaman mengganti isi halaman, misalnya
  Peringkat, Per emiten, dan Audit log di Label risiko.
- **Tabel yang bisa diklik** punya keterangan "Pilih baris untuk ..." di bawahnya. Klik satu baris untuk
  membuka rinciannya.
- **Ikon tanda tanya** di samping metrik berisi penjelasan singkat.
- **Grafik** Plotly bisa di-zoom, digeser, dan diarahkan kursor untuk melihat angka.

---

## 5. Fungsi setiap halaman

### 5.1 Ringkasan

**Tujuan:** gambaran umum seluruh data Telegram dan daftar lonjakan terbaru yang patut diperiksa.

**Keterangan di bawah judul:** rentang tanggal pesan dan waktu pengambilan terakhir (WIB).

**Metrik:**

| Metrik | Arti |
|---|---|
| Pesan | Jumlah semua pesan di `messages.db` |
| Kanal | Jumlah kanal yang punya pesan tersimpan |
| Mention ticker | Jumlah sebutan kode saham (satu pesan yang menyebut satu ticker berkali-kali dihitung sekali). Ikon bantuan menunjukkan jumlah ticker berbeda |
| Cluster lintas kanal | Kelompok pesan hampir identik yang muncul di 2 kanal atau lebih |
| Jam burst | Jumlah jam lonjakan sebutan. Ikon bantuan menunjukkan berapa yang melibatkan 3 kanal atau lebih |

**Grafik:**

- **Volume pesan per minggu**: jumlah pesan per minggu, untuk melihat aktivitas kanal dari waktu ke waktu.
- **Ticker paling sering disebut**: peringkat ticker menurut jumlah sebutan.

**Tabel "Burst lintas kanal terbaru":**

- Tombol **Minimal kanal** (2, 3, atau 4) menyaring burst menurut jumlah kanal yang terlibat. Burst yang
  melibatkan lebih banyak kanal lebih menarik karena lebih sulit terjadi kebetulan.
- Kolom: Jam (WIB), Ticker, Emiten, Pesan (jumlah pesan di jam itu), Kanal, z-score (seberapa jauh di atas
  kebiasaan, lihat 6.4), Volume H+1 (volume hari bursa berikutnya dibagi rata-rata 20 hari).
- Klik satu baris untuk membuka saham itu di **Jelajah saham**.

### 5.2 Jelajah saham

**Tujuan:** memeriksa satu saham secara mendalam, dari pesan Telegram sampai volume perdagangan.

**Pilihan di atas:**

- **Ticker**: diurutkan dari yang paling sering disebut. Ketik untuk mencari.
- **Periode (WIB)**: rentang tanggal. Semua angka, grafik, dan tabel di bawahnya mengikuti periode ini.

**Spanduk label risiko** (muncul bila emiten sudah punya label): label, skor dari 100, dan alasan dengan
poin terbesar. Tombol **Lihat alasan** membuka halaman Label risiko untuk emiten itu.

**Metrik:**

| Metrik | Arti |
|---|---|
| Pesan | Pesan yang menyebut ticker ini dalam periode |
| Kanal | Jumlah kanal berbeda yang menyebutnya |
| Jam burst | Semua jam lonjakan, termasuk yang hanya dari satu kanal |
| Burst ≥2 kanal | Jam lonjakan yang melibatkan minimal dua kanal |
| Porsi ajakan | Persentase pesan berjenis ajakan/rekomendasi (lihat 6.2) |

**Grafik linimasa** (dua baris, sumbu waktu sama):

- Baris atas: batang jumlah pesan per hari, garis harga penutupan (sumbu kanan), dan segitiga penanda burst.
  Warna segitiga: abu untuk 1 kanal, oranye untuk 2 kanal, merah untuk 3 kanal atau lebih. Arahkan kursor
  ke segitiga untuk melihat jam, jumlah pesan, jumlah kanal, z-score, dan volume H+1.
- Baris bawah: volume harian dan garis putus-putus rata-rata 20 hari bursa.
- Bila harga belum ada, muncul keterangan untuk menjalankan **Perbarui harga**.

**Tab:**

| Tab | Fungsi |
|---|---|
| **Pesan** | Semua pesan yang menyebut ticker. Saring menurut **Kanal**, **Jenis pesan** (laporan rutin, berita, ajakan/rekomendasi, lainnya), dan sakelar **Hanya jam burst**. Kolom: waktu, kanal, views, jenis, centang $/# (ticker ditulis dengan `$` atau `#`), dan teks. Nomor telepon dan email sudah disamarkan |
| **Burst** | Daftar jam burst: Jam (WIB), Pesan, Kanal, Baseline/jam (rata-rata kebiasaan), z, tanggal H+1, Volume H+1. Klik satu baris untuk membaca semua pesan di jam itu, lengkap dengan kanal, views, dan jenisnya |
| **Near-duplicate** | Kelompok pesan hampir identik yang memuat ticker ini. Sakelar **Hanya lintas kanal** (aktif secara bawaan) menyembunyikan salinan di kanal yang sama. Setiap kelompok ditampilkan sebagai panel lipat berisi ukuran, jumlah kanal, rentang waktu dalam menit, waktu mulai, contoh teks, dan daftar anggotanya. Maksimal 30 kelompok |
| **Co-posting** | Pasangan kanal yang menyebut ticker ini dalam jendela 30 menit satu sama lain (`coposting.window_minutes`), diurutkan dari yang paling sering |
| **Ringkasan & unduh** | Ringkasan teks dari `report.py` (sebutan per kanal, burst dan rasio volume, cluster, pasangan co-posting). Tombol **Unduh CSV per pesan** dan **Unduh ringkasan (.txt)**. Catatan: `report.py` membaca tanggal sebagai UTC, jadi batas hari bisa bergeser 7 jam dari tampilan WIB |

### 5.3 Jaringan & kanal

**Tujuan:** melihat hubungan antarkanal dan profil setiap kanal.

Tombol tampilan di bawah judul: **Graf jaringan**, **Profil kanal**, **Semua kanal**.

#### Graf jaringan

- **Jenis edge**: pilih Co-posting, Forward, atau keduanya.
  - Co-posting: dua kanal menyebut ticker yang sama dalam jendela waktu berdekatan.
  - Forward: kanal meneruskan pesan dari kanal atau grup lain.
- **Bobot minimum (ternormalisasi)**: geser untuk menyembunyikan hubungan lemah supaya struktur utama terlihat.
- **Sumber luar**: tampilkan grup premium atau privat yang pesannya diteruskan ke kanal (belah ketupat abu).
- Cara membaca graf:
  - ukuran titik = jumlah pesan kanal;
  - warna = komunitas (kelompok kanal yang saling terhubung rapat);
  - tebal garis = kuantil bobot hubungan.
- Di bawah graf ada dua tabel:
  - **Co-posting terkuat**: 15 pasangan kanal dengan bobot tertinggi (kolom Kejadian dan Bobot).
  - **Forward terbanyak**: 15 pasangan sumber ke kanal penerus dengan pesan terbanyak.

#### Profil kanal

- Pilih **Kanal** (jumlah pesan tampil di daftar). Ada tautan ke pratinjau publik `t.me/s/<kanal>`.
- Metrik: Pesan, Rata-rata views, Forward masuk, Mention ticker, Ticker berbeda.
- Grafik aktivitas harian kanal.
- Kolom kiri:
  - **Jenis pesan yang menyebut ticker**: komposisi laporan rutin, berita, ajakan/rekomendasi, dan lainnya.
  - **Ticker teratas**: klik satu baris untuk membuka ticker itu di Jelajah saham.
- Kolom kanan:
  - **Sumber forward**: kanal atau grup asal pesan yang diteruskan ke kanal ini.
  - **Mitra co-posting**: 15 kanal yang paling sering menyebut saham yang sama dalam waktu berdekatan.
- **Pesan terbaru**: 200 pesan terakhir dengan waktu, views, jumlah diteruskan, asal forward, dan teks.

#### Semua kanal

Tabel semua kanal: tanggal pesan pertama dan terakhir, jumlah pesan, rata-rata views, forward masuk,
mention, dan jumlah ticker. Klik satu baris untuk membuka profil kanal itu.

### 5.4 Label risiko

**Tujuan:** peringkat emiten menurut skor risiko gabungan, alasan setiap poin, dan bukti bahwa label tidak
diubah diam-diam.

Tombol tampilan: **Peringkat**, **Per emiten**, **Audit log**.

#### Peringkat

- Metrik: jumlah emiten berlabel Tinggi, Sedang, dan Rendah, serta waktu perhitungan (WIB).
- Saringan **Label** (bawaan: Tinggi dan Sedang).
- Tabel: Ticker, Emiten, Skor (batang 0 sampai 100), Label, FF efektif, dan Alasan utama (alasan dengan poin
  terbesar).
- Klik satu baris untuk membuka tampilan Per emiten.

#### Per emiten

- Pilih **Emiten**.
- Kiri:
  - skor besar berwarna (merah Tinggi, oranye Sedang, teal Rendah);
  - metrik Free float efektif (ikon bantuan menunjukkan nilai proksinya);
  - tombol **Kepemilikan** (ke Free float efektif) dan **Telegram** (ke Jelajah saham).
- Kanan, **Mengapa skor ini**: satu kartu per alasan, berisi poin, kode alasan, dan kalimat penjelasan.
  Daftar kode ada di bagian 6.8.
- Grafik batang horizontal sumbangan poin setiap alasan.
- **Bukti di transparency log**:
  - Kotak hijau berarti entri label ini tercatat di pohon Merkle dan skornya sama dengan isi database.
  - Kotak merah berarti bukti inklusi gagal atau skor di database berbeda dari log.
  - Panel **Rincian kriptografis** berisi leaf hash, indeks, ukuran pohon, root, daftar hash bukti
    (audit path), dan isi entri JSON. Semua itu bisa diverifikasi ulang secara independen.

#### Audit log

- Memeriksa ulang seluruh log dari awal: leaf hash setiap entri, root setiap tree head, dan consistency proof
  antar head. Hasilnya "Log utuh" (hijau) atau "Log TIDAK utuh" (merah) beserta daftar masalahnya.
- Tabel tree head: Waktu, Ukuran, Ukuran sebelumnya, Root, dan Bukti konsistensi.
- Tree head disimpan di `transparency/heads.jsonl` yang ikut di-commit ke git. Root yang sudah pernah
  dipublikasikan menjadi jangkar: log yang diubah tidak akan menghasilkan root yang sama.
- Padanan terminal: `python ownership.py verify`.

### 5.5 Free float efektif

**Tujuan:** membandingkan free float yang tampak dengan free float yang sebenarnya, setelah nama-nama berbeda
milik kelompok yang sama digabung.

- **Free float proksi** = 100% dikurangi pemegang langsung dengan porsi ≥5%.
- **Free float efektif** = 100% dikurangi semua kelompok yang menguasai ≥5%. Satu kelompok mencakup nama
  berbeda untuk entitas yang sama, ditambah perusahaan tercatat yang dikendalikan pengendali yang sama.
  Akun nominee/kustodian dianggap publik.

Tombol tampilan: **Peringkat**, **Per emiten**, **Entitas**. Pilihan **Posisi per** menentukan tanggal data
KSEI yang dipakai (bawaan: terbaru).

#### Peringkat

- Metrik:
  - jumlah emiten;
  - jumlah emiten dengan free float efektif di bawah 7,5% (batas minimum BEI, `ownership.ff_min_pct`);
  - jumlah emiten dengan selisih proksi dan efektif ≥5 poin;
  - median free float efektif.
- **Urutkan**: Selisih terbesar, atau Efektif terendah.
- Tabel:
  - FF proksi, FF efektif (batang), Selisih;
  - Total ≥1% (jumlah semua pemegang yang terlihat);
  - Pengendali akhir dan Porsi terintegrasi;
  - Kelompok terpecah.
- Klik satu baris untuk membuka tampilan Per emiten.

#### Per emiten

- Metrik:
  - FF proksi dan FF efektif (dengan selisihnya);
  - Total pemegang ≥1% (sisanya di bawah 1% tidak terlihat di data KSEI);
  - Porsi pengendali terintegrasi dan jumlah pemegang ≥1%.
- **Pengendali akhir**: pemilik dengan kepemilikan terintegrasi minimal 25% (`ownership.control_min`), atau
  keterangan bahwa tidak ada.
- **Peringatan kuning** per kelompok terpecah, menjelaskan nama-nama mana yang ternyata satu kelompok.
- **Komposisi kepemilikan**: satu batang bertumpuk 0 sampai 100%.
  - Merah: kelompok ≥5% yang tersembunyi karena dipecah ke beberapa nama.
  - Oranye: pemegang atau kelompok ≥5%.
  - Teal: kelompok di bawah 5% (dihitung sebagai free float).
  - Abu: kepemilikan di bawah 1%.
- **Kelompok pemegang**: total porsi, jumlah nama, centang ≥5%, centang Terpecah, dan daftar anggota beserta
  porsinya.
- **Pemilik akhir (kepemilikan terintegrasi)**: porsi langsung dan porsi terintegrasi. Terintegrasi berarti
  porsi langsung ditambah porsi lewat semua rantai perusahaan tercatat.
- **Grafik riwayat** proksi vs efektif (bila ada lebih dari satu tanggal), dengan garis merah batas 7,5%.
- **Daftar pemegang ≥1% (KSEI)**: nama asli di KSEI, entitas hasil penggabungan, klasifikasi, lokal/asing,
  domisili, jumlah saham, persentase, serta kolom Berlaku sejak dan Digantikan (sumbu waktu transaksi).
  - Sakelar **Lihat versi yang diketahui pada tanggal tertentu** memunculkan penggeser waktu terbit BEI.
    Dengan itu terlihat isi data seperti yang diketahui publik saat itu, sebelum koreksi berikutnya.

#### Entitas

- Hasil entity resolution: nama-nama di KSEI yang digabung menjadi satu entitas, dan entitas korporat yang
  dikenali sebagai emiten tercatat.
- Metrik: jumlah entitas, jumlah yang digabung dari lebih dari satu nama, dan jumlah yang terhubung ke emiten.
- **Cari nama** (misalnya SAMATOR, THOHIR, DANANTARA) dan sakelar **Hanya yang digabung atau terhubung ke
  emiten**.
- Klik satu entitas untuk melihat **portofolionya** di semua emiten (versi terbaru setiap tanggal).
- Penggabungan yang keliru bisa diperbaiki lewat `inputs/entity_aliases.csv` (kolom `alias,canonical`), lalu
  jalankan ulang tahap kepemilikan.

### 5.6 Ambang 1%

**Tujuan:** menemukan pemegang saham yang menghilang dari daftar KSEI tepat di bawah ambang publikasi 1%.
Pola ini bisa menandakan upaya menyembunyikan kepemilikan dengan memecah akun.

Tombol tampilan: **Kejadian**, **Riwayat emiten**, **Koreksi data (bitemporal)**.

#### Kejadian

- Metrik:
  - Pemegang keluar dari daftar;
  - Tepat di bawah ambang (porsi sebelumnya di bawah 1,5%);
  - Dengan pola penguat (skor kejadian ≥2);
  - Terjelaskan dilusi.
- Saringan **Status** (bawaan: `tepat_di_bawah_ambang`) dan kotak **Cari ticker/nama**. Status yang mungkin:
  - `tepat_di_bawah_ambang`: hilang dari daftar padahal porsi terakhirnya di bawah 1,5%, tidak bisa
    dijelaskan dilusi, dan sahamnya tidak pindah utuh ke nama lain. Hanya status ini yang diberi skor.
  - `terjelaskan_dilusi`: saham beredar naik lebih dari 2% sehingga porsi yang sama turun di bawah 1% tanpa
    menjual.
  - `keluar`: keluar dari daftar dengan porsi terakhir 1,5% atau lebih (bukan "tepat di bawah ambang").
  - `pindah_utuh`: seluruh sahamnya kini tercatat atas nama lain dengan jumlah yang sama (pengalihan utuh,
    ganti nama, atau pindah kustodian).
  - Kosongkan saringan Status untuk melihat semua kejadian sekaligus.
- Akun nominee/kustodian tidak dihitung sebagai kejadian.
- Tabel kolomnya: Ticker, Pemegang, Jenis, Terakhir tercatat, Hilang per, Porsi terakhir, Skor, Pola, dan
  Penjelasan. Diurutkan dari skor tertinggi. Skor kejadian = 1 ditambah jumlah pola penguat.
- **Pola penguat**:
  - `muncul_kembali`: keluar lalu masuk lagi di sekitar ambang;
  - `serentak`: beberapa pemegang keluar dari emiten yang sama pada saat yang sama;
  - `pemegang_baru_dekat_ambang`: muncul pemegang baru dengan porsi kecil dekat ambang.
- Klik satu baris untuk membuka Riwayat emiten.
- Panel lipat **pemegang berulang kali "parkir" tepat di atas 1%**: pemegang yang berkali-kali tercatat di
  1,00 sampai 1,10%.

#### Riwayat emiten

- Grafik porsi setiap pemegang per tanggal (skala log) dengan garis merah ambang 1%. Garis yang berhenti
  sebelum tanggal terakhir berarti pemegang itu tidak lagi tercatat.
- Tabel kejadian ambang untuk emiten itu.
- Tabel pivot: pemegang (baris), tanggal posisi (kolom), dan porsi.

#### Koreksi data (bitemporal)

- **Dokumen sumber**: satu baris per versi yang diterbitkan BEI. Kolomnya: posisi per, waktu terbit, nomor
  pengumuman, nomor yang dikoreksi, jumlah baris, nama berkas, dan catatan.
- Versi lama tidak pernah dihapus, hanya diberi waktu berakhir.
- Bila ada tanggal posisi yang dikoreksi lebih dari sekali, pilih tanggalnya untuk melihat **perubahan antar
  versi**: baris yang muncul, hilang, atau berubah jumlah saham dan persentasenya.

### 5.7 Jalankan pipeline

**Tujuan:** login Telegram, memasukkan PDF KSEI, dan menjalankan semua skrip pengolahan dari dashboard
tanpa membuka terminal.

**Status di atas:**

- Kredensial (.env): ada, belum lengkap (berkas ada tetapi `TG_API_ID`/`TG_API_HASH` kosong atau salah
  format), atau belum ada.
- Session Telegram: sudah login atau belum login.
- Pesan tersimpan.
- Pengambilan terakhir (WIB).

**Di bawah status**, tergantung keadaan:

| Keadaan | Yang muncul |
|---|---|
| `.env` belum ada atau belum lengkap | Peringatan berisi penyebabnya dan petunjuk mengisi `.env` dari my.telegram.org (menu *API development tools*), lalu muat ulang halaman |
| `.env` lengkap, belum ada session | Panel **Login Telegram** (langkahnya di bagian 2.5), ditambah keterangan alternatif lewat terminal |
| Login baru saja berhasil | Pesan hijau "Login Telegram berhasil" |
| `.env` dan session lengkap | Tidak ada panel tambahan |

Panel **Login Telegram** berjalan bertahap:
1. **Nomor HP** lalu **Kirim kode**;
2. **Kode OTP** lalu **Masuk**;
3. bila diminta, **Sandi verifikasi dua langkah** lalu **Masuk**.

Tombol **Ulangi dari awal** membatalkan login dan kembali ke langkah nomor HP. Kesalahan tampil sebagai kotak
merah di dalam panel.

**Panel Proses:**

- Menampilkan proses yang sedang atau terakhir berjalan: nama, langkah ke berapa, lama berjalan, lokasi log
  (`logs/dashboard_<nama>.log`), dan 120 baris log terakhir.
- Diperbarui setiap 2 detik.
- Tombol **Hentikan proses** menghentikan proses yang sedang jalan.
- Hanya satu proses yang bisa berjalan pada satu waktu. Selama proses berjalan, tombol lain dinonaktifkan.
- Setelah selesai, cache dibuang dan halaman dimuat ulang supaya data baru langsung tampil.

**Tab aksi:**

| Tab | Isian | Tombol | Yang dijalankan |
|---|---|---|---|
| **1 · Kumpulkan pesan** | Sejak (untuk kanal yang belum pernah diambil), Batas pesan per kanal (0 = tanpa batas), Hanya kanal tertentu (kosong = semua) | **Kumpulkan pesan** (aktif hanya bila `.env` dan session ada) | `collect.py --since ... [--limit ...] [--channel ...]` |
| **2 · Perbarui harga** | Mulai (beri jarak ≥20 hari bursa sebelum pesan pertama). Perkiraan durasi ditampilkan | **Perbarui harga** | `fetch_prices.py --from ...`, menimpa `inputs/prices.csv` |
| | Panel lipat "Bangun ulang daftar ticker dari pesan" | **Validasi ticker** (sekitar 15 menit) | `research/validate_tickers.py`: memeriksa setiap token 4 huruf kapital yang sering muncul ke Yahoo Finance, lalu menulis ulang `idx_tickers.csv` dan `prices.csv` |
| **3 · Analisis** | Langkah: `mentions`, `dedup`, `graph`, `bursts`, `prices` (bawaan: semua) | **Jalankan analisis** | `analyze.py --steps ...` |
| **4 · Laporan riset** | Tidak ada | **Bangun laporan riset** (butuh tabel `bursts` dan `graph_edges`), lalu **Unduh laporan HTML** | `research_data.py`, `research_kinds.py`, `build_report.py` |
| **5 · Kepemilikan & risiko** | Panel lipat **Unggah PDF KSEI dari komputer** (rincian di bawah) | **Simpan ke folder** | Menyimpan PDF ke `data/shareholders/pdf/` dengan nama standar |
| | Jumlah PDF di folder dan dokumen yang sudah diimpor ditampilkan | **Impor + hitung semua** | `ownership.py all` |
| | | **Hitung ulang label risiko** (memakai data kepemilikan yang ada dan hasil analisis Telegram terbaru) | `ownership.py risk` |
| | | **Audit transparency log** | `ownership.py verify` |

**Panel "Unggah PDF KSEI dari komputer" (tab 5):**

Panel ini terbuka otomatis bila folder PDF masih kosong.

1. Unduh pengumuman **Pemegang Saham di atas 1% (KSEI)** dari situs BEI. Unggah lampiran data dan surat
   pengantarnya sekaligus; boleh lebih dari satu pengumuman.
2. SOROT menebak jenis dan tanggal terbit setiap berkas, lalu menampilkannya di tabel yang bisa dikoreksi
   (kolom File diunggah, Jenis, Tanggal terbit).
   - **Jenis**: dari kata di nama berkas ("pengantar", "surat", atau "cover" berarti surat pengantar;
     "lamp" atau "data" berarti lampiran data). Bila nama berkas tidak membantu, dari jumlah halaman: 3
     halaman atau kurang dianggap surat pengantar.
   - **Tanggal terbit**: dari tanggal 8 digit di nama berkas (misalnya `20260415`), atau dari isi surat
     pengantar. Bila hanya ada satu surat pengantar bertanggal, lampiran yang belum bertanggal diberi
     tanggal yang sama supaya berpasangan.
3. Periksa baris **Akan disimpan sebagai**, misalnya `20260415_lamp1_data.pdf` dan `20260415_pengantar.pdf`.
   YYYYMMDD adalah tanggal terbit pengumuman.
4. Klik **Simpan ke folder**. Berkas ditulis ke `data/shareholders/pdf/`, pengunggah dikosongkan, dan muncul
   pesan berapa berkas yang disimpan.
5. Klik **Impor + hitung semua** untuk memprosesnya.

Aturan penyimpanan:

- Semua berkas diperiksa dulu. Bila ada satu saja kesalahan, **tidak ada berkas yang ditulis**. Kesalahan yang
  dicek:
  - jenis belum dipilih;
  - tanggal terbit kosong;
  - berkas bukan PDF;
  - dua berkas akan disimpan dengan nama yang sama;
  - nama tujuan sudah dipakai berkas lain yang isinya berbeda. Koreksi dari BEI terbit di tanggal lain, jadi
    periksa lagi tanggal terbitnya.
- Berkas yang isinya identik dengan yang sudah ada di folder dilewati.
- Lampiran data tanpa surat pengantar tetap disimpan, tetapi muncul peringatan: waktu terbitnya akan diambil
  dari tanggal di nama berkas.
- Nama berkas asli hanya dipakai untuk menebak, tidak pernah dipakai sebagai lokasi penyimpanan.

Cara lain: salin PDF langsung ke `data/shareholders/pdf/` dengan nama `YYYYMMDD_lamp1_data.pdf` dan
`YYYYMMDD_pengantar.pdf`.

Impor pertama membaca setiap PDF sekitar 80 detik per berkas. Impor berikutnya memakai cache per sha256,
jadi PDF yang sama tidak dibaca dua kali.

Di bagian bawah ada panel lipat **Log pengumpulan** berisi 80 baris terakhir `logs/collect.log`.

### 5.8 Kelola & ekspor

**Tujuan:** mengubah masukan dan parameter tanpa menyunting berkas secara manual, serta mengunduh hasil.

Setiap kali menyimpan, versi lama disalin dulu ke berkas `.bak` di sebelahnya.

| Tab | Fungsi |
|---|---|
| **Kanal** | Tabel yang bisa disunting untuk `inputs/channels.txt`. Kolom Username (tanpa @; `t.me/nama` juga diterima) dan Aktif. Kolom Pesan tersimpan dan Pesan terakhir hanya dibaca. Baris bisa ditambah atau dihapus. Kanal nonaktif disimpan sebagai komentar `# nama`, jadi tidak diambil tetapi tetap tercatat. Tautan undangan privat ditolak. Tombol **Simpan channels.txt** |
| **Ticker** | Tabel yang bisa disunting untuk `inputs/idx_tickers.csv`: Kode (4 huruf), Nama emiten, Ambigu, dan Mention (hanya dibaca). Kotak **Cari** menyaring tabel; baris di luar saringan tidak berubah saat disimpan. Centang **Ambigu** untuk kode yang juga kata umum (lihat 6.1). Tombol **Simpan idx_tickers.csv**, lalu jalankan ulang analisis `mentions` |
| **Parameter** | Penyunting teks `config.yaml` (komentar tetap terjaga). **Periksa saja** memvalidasi tanpa menyimpan; **Simpan** memvalidasi lalu menyimpan. Validasi memeriksa kunci wajib, `dedup.threshold` di antara 0 dan 1, `coposting.normalization` bernilai `sqrt` atau `min`, serta beberapa angka harus positif. Setelah menyimpan, jalankan ulang analisis |
| **Ekspor** | Pilih **Periode (WIB)** dan opsional **Batasi ke ticker**, lalu pilih dataset (bawaan: mentions dan bursts). Dataset yang tersedia: Mention ticker per pesan, Burst + rasio volume, Cluster near-duplicate, Anggota cluster, Edge graf kanal (seluruh periode), dan Semua pesan. Jumlah baris setiap dataset ditampilkan. Satu dataset diunduh sebagai CSV; lebih dari satu sebagai ZIP. Bagian **File lain** berisi graf GEXF untuk Gephi, laporan riset HTML, dan kandidat kanal (CSV) |

CSV ditulis dalam UTF-8 dengan BOM supaya langsung terbaca benar di Excel. Teks pesan yang diekspor sudah
disamarkan (nomor telepon dan email).

---

## 6. Cara kerja analisis di balik angka

Bagian ini menjelaskan asal setiap angka di dashboard. Semua parameter bisa diubah di `config.yaml`.

### 6.1 Ekstraksi ticker (`mentions`)

- Kandidat ticker adalah token 4 huruf yang ada di `inputs/idx_tickers.csv` (831 emiten).
- Token huruf kapital dihitung. Huruf kecil hanya dihitung bila diawali `$` atau `#` (misalnya `$bbca`).
- Kode yang juga kata umum (BUMI, EMAS, BANK, CUAN, dan lainnya di `tickers.common_words`, plus kode yang
  dicentang Ambigu) hanya dihitung bila:
  - diawali `$` atau `#`; atau
  - ada kata konteks dalam jarak 5 kata, seperti tp, target, entry, sl, buy, sell, beli, jual, avg, cutloss,
    tbk, atau emiten.

### 6.2 Jenis pesan

Klasifikasi kata kunci dengan urutan prioritas:

1. **laporan rutin**: rekap pasar, top gainer/loser, sesi 1/2, jadwal dividen, RUPS.
2. **berita**: nama media, tautan, OJK, laporan keuangan.
3. **ajakan/rekomendasi**: rekom, TP, target, entry, buy, beli, VIP, premium, cuan, sinyal, swing.
4. **lainnya**: selain ketiga jenis di atas.

Klasifikasi ini kasar. Gunakan untuk melihat kecenderungan, bukan untuk menilai satu pesan.

### 6.3 Near-duplicate (`dedup`)

- Teks dinormalisasi: huruf kecil, tanpa URL, tanda baca, dan emoji.
- Pesan yang lebih pendek dari 40 karakter diabaikan (misalnya "selamat pagi").
- Teks dipecah menjadi shingle 5 karakter, lalu dibandingkan dengan MinHash-LSH (128 permutasi).
- Pesan dengan kemiripan Jaccard minimal 0,8 dikelompokkan menjadi satu cluster.
- Cluster yang anggotanya tersebar di beberapa kanal menandakan pesan yang disebar serentak.

### 6.4 Burst (`bursts`)

- Sebutan setiap ticker dihitung per jam.
- Baseline = rata-rata dan simpangan baku 7 hari sebelumnya (jam berjalan tidak ikut).
- z-score = (jumlah jam ini dikurangi rata-rata) dibagi simpangan baku. Simpangan baku minimal 1 supaya z
  tidak meledak saat baseline nol.
- Satu jam ditandai burst bila memenuhi semua syarat berikut:
  - z lebih dari 3;
  - minimal 3 sebutan di jam itu;
  - riwayat minimal 24 jam.
- Ticker dengan total sebutan kurang dari 5 tidak dianalisis.

### 6.5 Co-posting dan forward (`graph`)

- **Co-posting**: dua pesan dari kanal berbeda menyebut ticker yang sama dalam 30 menit.
  - Bobot mentah = jumlah kejadian.
  - Bobot ternormalisasi = bobot mentah dibagi akar (pesan kanal A kali pesan kanal B). Dengan begitu kanal
    yang sangat aktif tidak otomatis tampak terhubung ke semua kanal.
- **Forward**: pesan yang diteruskan dari kanal atau grup lain, dibaca dari metadata pesan.
- Komunitas ditentukan dengan greedy modularity.
- Graf juga disimpan sebagai `data/analysis/coposting.gexf` untuk dibuka di Gephi.

### 6.6 Volume H+1 (`prices`)

- H+1 = hari bursa pertama setelah tanggal burst (tanggal dihitung dalam WIB).
- Rasio = volume H+1 dibagi rata-rata volume 20 hari bursa sebelum tanggal burst.
- Rasio 2× atau lebih setelah burst lintas kanal dihitung sebagai sinyal lonjakan volume di label risiko.

### 6.7 Kepemilikan

- **Impor bitemporal**: setiap PDF KSEI diparse dan disimpan dengan dua sumbu waktu:
  - tanggal posisi (valid time);
  - waktu terbit atau koreksi BEI (transaction time).

  Baris tidak pernah diubah atau dihapus; koreksi menambah versi baru.
- **Entity resolution**: nama yang ditulis berbeda ("PT SAMATOR", "SAMATOR, PT", "PT. Samator Tbk")
  digabung lewat beberapa tahap:
  1. normalisasi;
  2. cocok persis;
  3. cocok kabur RapidFuzz (minimal 93 untuk korporat, 97 untuk perorangan);
  4. alias manual.

  Entitas korporat yang namanya sama dengan emiten tercatat dihubungkan ke ticker-nya.
- **Kepemilikan terintegrasi**: porsi lewat semua rantai perusahaan tercatat dihitung dengan matriks
  W(I−W)⁻¹.
- **Ambang 1%**: setiap pasangan tanggal berurutan dibandingkan.
  - Pemegang yang hilang dengan porsi terakhir di bawah 1,5%, tidak terjelaskan dilusi, dan sahamnya tidak
    pindah utuh ke nama lain ditandai.
  - Tandanya diperkuat oleh pola penguat (5.6).

### 6.8 Skor dan label risiko

Skor = jumlah poin dari sinyal yang terpenuhi, maksimal 100. Label **Sedang** mulai skor 25, **Tinggi**
mulai skor 50.

| Kode alasan | Poin | Syarat |
|---|---|---|
| `ff_below_min` | 35 | Free float efektif di bawah 7,5% |
| `ff_below_warn` | 15 | Free float efektif di bawah 15% (bila tidak kena `ff_below_min`) |
| `ff_gap` | 15 | Selisih free float proksi dan efektif ≥5 poin |
| `threshold_event` | 10 per kejadian, maks 3 | Pemegang hilang tepat di bawah 1% tanpa dilusi |
| `threshold_pattern` | 10 | Ada pola muncul kembali, keluar serentak, atau diganti pemegang baru dekat ambang |
| `burst_cross` | 5 per burst, maks 3 | Disebut serentak oleh ≥3 kanal dalam satu jam |
| `burst_promo` | 15 | Ada burst lintas kanal yang didominasi ajakan/rekomendasi |
| `volume_spike` | 10 | Volume H+1 ≥2× rata-rata 20 hari setelah burst lintas kanal |
| `dup_cross` | 5 | Ada pesan hampir identik di ≥3 kanal |
| `none` | 0 | Tidak ada sinyal yang terdeteksi |

Setiap label dipublikasikan ke transparency log (`data/transparency/log.jsonl`) bersama sidik jari inputnya.
Log memakai algoritma RFC 6962 (seperti Certificate Transparency):

- leaf hash = SHA256(0x00 ‖ entri JSON kanonis);
- node hash = SHA256(0x01 ‖ kiri ‖ kanan);
- setiap publikasi menambah tree head baru ke `transparency/heads.jsonl`.

---

## 7. Padanan perintah terminal

Semua tombol di Jalankan pipeline punya padanan di terminal (jalankan dari folder proyek):

```powershell
.venv\Scripts\python collect.py --since 2026-04-01 --limit 500
```

```powershell
.venv\Scripts\python fetch_prices.py --from 2026-01-01
```

```powershell
.venv\Scripts\python analyze.py --steps mentions,dedup,graph,bursts,prices
```

```powershell
.venv\Scripts\python ownership.py all
```

```powershell
.venv\Scripts\python ownership.py verify
```

```powershell
.venv\Scripts\python report.py --ticker BUMI --from 2026-04-01 --to 2026-06-30
```

Opsi `collect.py` lainnya:

- `--channel nama`: hanya kanal itu; boleh diulang.
- `--channels berkas.txt`: daftar kanal lain.
- `--delay 10`: jeda antarkanal dalam detik, ditambah jitter acak.
- `--include-groups`: ikut mengambil supergroup publik; bawaannya hanya kanal broadcast.

`ownership.py` juga bisa dijalankan per langkah: `import`, `freefloat`, `threshold`, `risk`.
`ownership.py risk --no-publish` menghitung label tanpa menulis ke transparency log.

---

## 8. Berkas masukan dan keluaran

| Lokasi | Isi | Ikut git |
|---|---|---|
| `inputs/channels.txt` | Daftar kanal publik | Ya |
| `inputs/idx_tickers.csv` | Kode saham, nama emiten, tanda ambigu | Ya |
| `inputs/prices.csv` | Harga dan volume harian | Ya |
| `inputs/entity_aliases.csv` | Penggabungan nama manual | Ya |
| `config.yaml` | Semua parameter analisis | Ya |
| `transparency/heads.jsonl` | Tree head Merkle (jangkar publik) | Ya |
| `.env`, `sorot.session` | Kredensial dan sesi Telegram | **Tidak, rahasia** |
| `sorot.login.session` | Session sementara selama login dari dashboard; hilang setelah login berhasil atau diulang | **Tidak, rahasia** |
| `data/messages.db` | Pesan (sudah disamarkan) dan tabel analisis | Tidak |
| `data/raw/` | Salinan mentah pesan per kanal, **tanpa penyamaran** | Tidak, jangan dibagikan |
| `data/ownership.db` | Kepemilikan, entitas, free float, ambang, label | Tidak |
| `data/shareholders/pdf/` | PDF KSEI dari BEI | Tidak |
| `data/transparency/log.jsonl` | Entri label risiko (append-only) | Tidak |
| `data/analysis/` | Graf GEXF dan `research.json` | Tidak |
| `reports/` | Laporan per ticker (`.txt`, `.csv`) dan laporan riset HTML | Tidak |
| `logs/` | `collect.log` dan log setiap proses dashboard | Tidak |

---

## 9. Pemecahan masalah

| Gejala | Penyebab | Yang dilakukan |
|---|---|---|
| Semua halaman analisis menampilkan "Belum ada data" | `data/messages.db` belum ada | Jalankan tab 1 di Jalankan pipeline, atau salin folder `data/` dari komputer lama |
| Tombol **Kumpulkan pesan** abu-abu | `.env` atau `sorot.session` belum ada, atau ada proses lain berjalan | Isi `.env` (bagian 2.3) dan login (bagian 2.5), atau tunggu proses selesai |
| Panel Login Telegram tidak muncul | `.env` belum ada atau belum lengkap, atau session sudah ada | Baca peringatan di bawah metrik; lengkapi `.env` lalu muat ulang halaman |
| "Kode OTP salah" atau "kedaluwarsa" | Kode keliru atau terlalu lama dimasukkan | Masukkan ulang, atau klik **Ulangi dari awal** untuk meminta kode baru |
| "Terlalu sering mencoba. Tunggu ... detik" | Batas permintaan Telegram (flood wait) | Tunggu sesuai lama yang disebut, lalu ulangi |
| "`TG_API_ID`/`TG_API_HASH` tidak dikenali Telegram" | Isi `.env` salah | Salin ulang dari my.telegram.org, lalu muat ulang halaman |
| "Tidak ada file yang disimpan" saat unggah PDF | Ada berkas tanpa jenis atau tanggal, bukan PDF, atau nama tujuannya bentrok | Perbaiki baris yang disebut di pesan, lalu klik **Simpan ke folder** lagi |
| "Tabel analisis belum ada (...)" | Langkah analisis itu belum dijalankan | Tab 3 di Jalankan pipeline |
| Grafik Jelajah saham tanpa harga | Harga ticker itu belum ada di `prices.csv` | Tab 2, lalu tab 3 langkah `prices` |
| Kolom Volume H+1 kosong | Tanggal H+1 belum ada di data harga, atau baseline 20 hari belum terpenuhi | Perbarui harga dengan tanggal mulai lebih awal |
| Label risiko tidak berubah setelah pesan baru | Label dihitung terpisah dari analisis | **Hitung ulang label risiko** di tab 5 |
| Halaman Label risiko kosong | `ownership.py` belum dijalankan atau folder PDF kosong | Unggah PDF KSEI lewat panel **Unggah PDF KSEI dari komputer** di tab 5, lalu **Impor + hitung semua** |
| Kotak merah di Bukti transparency log | Log terhapus, tidak lengkap, atau skor di database berbeda dari log | Jalankan **Audit transparency log**; jangan menyunting `log.jsonl` atau `heads.jsonl` secara manual |
| Ticker yang jelas kata umum ikut terhitung | Kode belum ditandai ambigu | Centang Ambigu di Kelola & ekspor > Ticker, lalu analisis ulang `mentions` |
| Dua pemegang berbeda tergabung keliru | Kecocokan nama kabur | Tambahkan pasangan di `inputs/entity_aliases.csv`, lalu jalankan ulang kepemilikan |
| Proses gagal | Lihat log | Panel Proses menampilkan 120 baris terakhir; log lengkap di `logs/dashboard_<nama>.log` |

---

## 10. Etika dan keamanan data

- SOROT hanya **membaca** kanal Telegram publik. Aplikasi tidak pernah join kanal atau grup dan tidak pernah
  mengirim pesan. Tautan undangan privat ditolak, dan grup dilewati kecuali diminta dengan
  `--include-groups`.
- Identitas pengirim tidak disimpan. Nomor telepon dan email di teks pesan disamarkan saat pengumpulan.
- Kredensial tidak pernah dicetak atau ditulis ke log. `.env` dan `*.session` tidak boleh dibagikan atau
  di-commit; berkas session setara dengan akses penuh ke akun Telegram.
- Saat login dari dashboard, nomor HP, kode OTP, dan sandi verifikasi dua langkah tidak disimpan. Pesan
  kesalahan login tidak pernah menampilkan isi kredensial.
- `data/raw/` berisi teks pesan tanpa penyamaran. Jangan unggah ke tempat publik.
- Data kepemilikan berasal dari pengumuman resmi BEI. Di materi publik, samarkan nama pemegang perorangan.
- Dashboard hanya bisa dibuka dari komputer sendiri (`localhost`).
- Semua skor dan label adalah indikator untuk pemeriksaan lanjutan, bukan kesimpulan hukum dan bukan saran
  investasi.
