<p align="center"><img src="brand/logo-512.png" width="112" height="112" alt="Aktuari"></p>

<h1 align="center">Aktuari</h1>

<p align="center"><a href="https://github.com/aimanmalib/aktuari/actions/workflows/ci.yml"><img src="https://github.com/aimanmalib/aktuari/actions/workflows/ci.yml/badge.svg" alt="CI"></a> <a href="https://github.com/aimanmalib/aktuari/blob/main/LICENSE"><img src="https://img.shields.io/github/license/aimanmalib/aktuari" alt="Lesen: MIT"></a></p>

<p align="center"><b>Mortality tables for every coin CoinMarketCap has ever tracked.</b> · <i>Jadual mortaliti untuk setiap syiling yang pernah dijejak CoinMarketCap.</i><br>
<a href="https://aktuari.sasateguh.com/ms/"><b>laman hidup</b></a> · <a href="https://youtu.be/jm8VGsyH4g4"><b>▶ video demo, 80 s</b></a> · <a href="docs/deck.pdf"><b>dek (PDF, 10 slaid)</b></a> · <a href="#cuba-sendiri">cuba sendiri</a> · <a href="#had">had</a> · <a href="README.md">English</a><br>
Dibina di Malaysia oleh <a href="https://aimanmalib.com">Aiman Malib</a> · <a href="https://sasateguh.com">Sasa Teguh</a></p>

Daripada setiap 1,000 aset yang memasuki kedudukan bulanan CoinMarketCap sejak 2013, 398 masih berkedudukan dua
tahun kemudian; bagi aset yang masuk pada 2023, 256.

<p align="center"><img src="docs/images/screenshot-desktop.png" width="640" alt="Laman utama Aktuari di desktop"> <img src="docs/images/screenshot-mobile.png" width="180" alt="Laman utama Aktuari di iPhone"></p>

Dibina untuk **Build with CMC: API Hackathon Round 2** (DoraHacks, #BuildwithCMC), trek Data and Visualisation.
README penuh untuk juri ialah [README.md](README.md) (bahasa Inggeris); fail ini ringkasannya.

Syiling baharu disenaraikan setiap hari. Pembeli melihat carta harga, bukan kadar asas: berapa lama syiling seperti
ini biasanya kekal aktif? Katalog CoinMarketCap sudah memegang jawapannya, tetapi berselerak sebagai bendera status dan
tarikh. Simbol pun tidak membantu: 33 aset berbeza dalam katalog memakai simbol PEPE.

Aktuari membaca katalog itu melalui API CoinMarketCap dan menjadikannya jadual. Setiap aset dikumpul ikut suku tahun
CoinMarketCap menambahnya, tag utamanya dan rantainya. Bagi setiap kumpulan, laman menunjukkan bahagian yang kini tidak
aktif di CoinMarketCap dengan selang Wilson 95%, dan melaporkan dapatan hanya bila dua kumpulan yang masing-masing
sekurang-kurangnya 500 aset berbeza 10 mata atau lebih dengan selang yang tidak bertindih. Setiap angka memaut ke
panggilan API di belakangnya.

> **Bukan nasihat kewangan.** Tiada ramalan harga, tiada isyarat beli atau jual. "Tidak aktif di CoinMarketCap" ialah
> bendera status CoinMarketCap, bukan dakwaan bahawa projek itu sudah tamat.

## Untuk juri: semak dalam 60 saat

1. Baca angka tajuk di [laman utama](https://aktuari.sasateguh.com/ms/). Setiap angka memaut ke panggilan di belakangnya.
2. Buka [halaman kaedah](https://aktuari.sasateguh.com/ms/kaedah/): setiap takrif dicetak dari `config/aktuari.json`.
3. Buka [halaman resit](https://aktuari.sasateguh.com/ms/resit/): titik akhir, parameter, masa, kredit dan SHA-256
   setiap jawapan.
4. [Cari](https://aktuari.sasateguh.com/ms/cari/) satu simbol, buka halaman aset dan tekan butang panggilan
   CoinMarketCap hidup. Pelayan memanggil `GET /v2/cryptocurrency/info` dan memulangkan permintaan (dengan
   `$CMC_API_KEY`, bukan kunci), status HTTP, `credit_count`, masa dan medan yang dibaca.

## Keadaan hari ini

Laman hidup memakai data CoinMarketCap (kunci yang bermula pada pelan Basic percuma dan menjawab sebagai pelan Startup
sejak 24 November 2026). Binaan sebenar pertama hidup pada 23 November 2026 dan disegarkan setiap malam pukul 03:00
waktu Malaysia, jadi angka di bawah berubah sedikit setiap hari. Angka ini dari snapshot 7 Disember 2026, 19:00 UTC.

- Jadual hayat: daripada setiap 1,000 aset yang memasuki kedudukan bulanan CoinMarketCap, 398 masih berkedudukan dua
  tahun kemudian (selang 95% 393–404). 34,314 aset masuk antara Jun 2013 dan Disember 2026; separuh sudah keluar
  dalam 18 bulan. Dari 164 snapshot bulanan `listings/historical`, 2013-05-01 hingga 2026-12-01, dibaca sepenuhnya
  (ADR 0028, ADR 0031).
- Bias survivorship, diukur: dikira atas 7,736 aset yang aktif di CoinMarketCap hari ini sahaja, jadual hayat yang
  sama memberi 999 per 1,000 masih berkedudukan dua tahun kemudian; dikira atas setiap aset, termasuk 25,779 yang
  sudah keluar, 398 (`/jadual-hayat/#survivorship`, ADR 0042).
- Ikut tahun masuk: daripada aset yang masuk pada 2018, 760 setiap 1,000 masih berkedudukan dua tahun kemudian;
  bagi yang masuk pada 2023, 256. Antara aset yang masuk pada 2021, 473 setiap 1,000 di Ethereum berbanding 278 di
  BNB (log-rank p < 0.0001); pada 2022, 410 berbanding 228.
- Ikut kedudukan dan umur: daripada aset berkedudukan #1–#100 pada tahun pertama dalam kedudukan, 4.8% keluar dalam
  12 bulan berikutnya (selang 95% 3.6–6.4%); bagi yang berkedudukan #5,001 atau lebih rendah, 57%. Ujian ke hadapan,
  2015 hingga 2025, meletakkan 20 daripada 148 kadar tahunan dalam selang 95% ramalan; 117 lebih rendah (ADR 0038).
  Setiap halaman aset bermula dengan kadar bagi kedudukan dan umurnya sendiri, atau sebab tiada kadar, di sebelah dua
  kadar rujukan (ADR 0041).
- Banci: CoinMarketCap menyenaraikan 39,422 aset: 7,754 aktif, 1,751 tidak aktif dan 29,917 tidak dijejak. 7,754
  daripada 39,422 aktif hari ini: 19.7% (selang 95% 19.3–20.1%).
- Ikut tahun ditambah: bagi setiap tahun 2014 hingga 2023, antara 7.4% dan 17.3% aset yang ditambah tahun itu aktif
  hari ini. 910 daripada 7,963 aset yang ditambah pada 2021 aktif (11.4%); 1,800 daripada 3,544 yang ditambah pada
  2026 (50.8%).
- Tidak aktif atau tidak dijejak: log perubahan API memperkenalkan status tidak dijejak pada 10 Julai 2019 (v1.15.0).
  1,620 daripada 1,751 aset tidak aktif ditambah sebelum 2019; 28,485 daripada 29,917 aset tidak dijejak ditambah pada
  2019 atau selepasnya. Daripada 29,917 aset tidak dijejak, 24,680 pernah berada dalam kedudukan bulanan dan 5,237
  tidak pernah.
- Bahagian tidak aktif: antara aset yang aktif atau tidak aktif, 1,751 daripada 9,505 kini tidak aktif di
  CoinMarketCap: 18.4% (selang 95% 17.7–19.2%). Aset tidak dijejak tidak masuk bahagian ini.
- Dapatan: dua dapatan rantai jadual hayat (di atas) dan dapatan jadual nasib (di bawah) didahulukan. Tiga pasangan
  lulus peraturan tahun sama (dua kumpulan rantai atau tag yang ditambah dalam tahun yang sama, aktif daripada setiap
  aset tersenarai; ADR 0029). Daripada aset yang ditambah pada 2022, 14.0% di Ethereum aktif hari ini (167 daripada
  1,189) berbanding 4.0% tanpa platform token (20 daripada 505). Dua yang lain membanding tag dan diletak di bawah "Tag
  kebanyakannya menanda aset yang dijejak": 89.5% aset aktif membawa salah satu daripada 12 tag yang kaedah ini
  kumpulkan, berbanding 33.0% aset tidak dijejak dan 1.8% aset tidak aktif, jadi pasangan dengan kumpulan "Tiada tag
  tersenarai" tidak dimasukkan (ADR 0037). Pasangan bahagian tidak aktif yang lama di bawah "Tidak aktif ialah label
  yang CoinMarketCap guna sebelum 2019".
- Simbol: 18,366 daripada 39,422 aset tersenarai berkongsi simbol dengan aset lain; 9 aset aktif memakai BTC.
- Satu ambilan penuh: 407 panggilan, 396 kredit pada 7 Disember; segar semula malam itu, dari panggilan pertama
  hingga laman baharu, mengambil 16 minit. Kedudukan bulanan diambil sekali: 243 panggilan, 7,445 kredit.
- Nasib 100 teratas, dari 2014: `listings/historical` bagi 37 tarikh dari 2014-01-01 (24 tarikh lama: 24 panggilan,
  24 kredit pada 27 November). Dapatan nasib: daripada 100 teratas 2014-07-01, 100 teratas penuh yang tertua, 47 kini
  tidak aktif di CoinMarketCap, 23 tidak dijejak atau tidak lagi tersenarai dan 30 aktif; 6 masih dalam 100 teratas
  (katalog 2026-12-07). Daripada 100 teratas 2020-01-01, tiada yang tidak aktif hari ini dan 25 tidak dijejak atau
  tidak lagi tersenarai.

## Cuba sendiri

Perlu Docker sahaja. Tiada kunci API; laman dibina dari data sampel.

```sh
git clone https://github.com/aimanmalib/aktuari && cd aktuari
demo/run.sh            # mencetak URL tempatan; Ctrl-C menghentikan dan membuang kontena
demo/run.sh --check    # mula, semak /, /ms/ dan /api/bukti/24478, henti
```

## Ujian

`make check` (luar talian): 487 ujian lulus (8 Disember) dan laman sampel dibina. Laman hidup dengan data
CoinMarketCap: 113 semakan pelayar (Chromium, WebKit iPhone 13, WebKit 320 px), 0 gagal. Kiraan semula bebas dari
jawapan mentah (`tools/recompute.py`, `tools/recompute_lifetable.py`): 1,861 angka dan 175 angka jadual hayat, 0 percanggahan; setiap angka pada halaman dapatan memaut resitnya. Angka penuh dalam
[`docs/TEST-RESULTS.md`](docs/TEST-RESULTS.md).

## Had

- Demo luar talian memakai **binaan sampel** (katalog sintetik 5,000 aset), dilabel pada setiap halaman; laman hidup
  memakai data CoinMarketCap.
- Tidak dijejak sejak 2019: kebanyakan aset yang ditambah sejak itu dan tidak lagi aktif berstatus tidak dijejak,
  bukan tidak aktif, jadi bahagian tidak aktif kelihatan rendah bagi suku tahun terkini. Banci mengira ketiga-tiga status.
- Masa berkedudukan, bukan jangka hayat: CoinMarketCap tidak memberi tarikh bila aset menjadi tidak aktif. Jadual
  hayat mengukur bulan dalam kedudukan bulanan; aset yang keluar dari kedudukan mungkin masih aktif, dan satu snapshot
  sebulan terlepas tempoh yang lebih pendek.
- Tidak aktif bukan bermakna mati; aset yang kembali aktif dikira dan dilapor.
- Sejarah `listings/historical` bergantung pada pelan API (Startup: dari 2013; Basic: 12 bulan). Tarikh lama diambil
  sekali semasa Startup dan disimpan; segar semula malam tidak mengambil kedudukan bulanan, jadi jadual hayat berakhir pada 2026-12-01. CoinMarketCap menyenaraikan 69 aset pada 2014-01-01, jadi dapatan nasib bermula
  pada 2014-07-01.

## Lesen

MIT, lihat [`LICENSE`](LICENSE). Data: [CoinMarketCap API](https://coinmarketcap.com/api/).
