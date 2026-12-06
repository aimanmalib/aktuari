<p align="center"><img src="brand/logo-512.png" width="112" height="112" alt="Aktuari"></p>

<h1 align="center">Aktuari</h1>

<p align="center"><a href="https://github.com/aimanmalib/aktuari/actions/workflows/ci.yml"><img src="https://github.com/aimanmalib/aktuari/actions/workflows/ci.yml/badge.svg" alt="CI"></a> <a href="https://github.com/aimanmalib/aktuari/blob/main/LICENSE"><img src="https://img.shields.io/github/license/aimanmalib/aktuari" alt="Lesen: MIT"></a></p>

<p align="center"><b>Mortality tables for every coin CoinMarketCap has ever tracked.</b> · <i>Jadual mortaliti untuk setiap syiling yang pernah dijejak CoinMarketCap.</i><br>
<a href="https://aktuari.sasateguh.com/ms/"><b>laman hidup</b></a> · <a href="#cuba-sendiri">cuba sendiri</a> · <a href="#had">had</a> · <a href="README.md">English</a><br>
Dibina di Malaysia oleh <a href="https://aimanmalib.com">Aiman Malib</a> · <a href="https://sasateguh.com">Sasa Teguh</a></p>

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

## Keadaan hari ini

Laman hidup memakai data CoinMarketCap (kunci yang bermula pada pelan Basic percuma dan menjawab sebagai pelan Startup
sejak 24 November 2026). Binaan sebenar pertama hidup pada 23 November 2026 dan disegarkan setiap malam pukul 03:00
waktu Malaysia, jadi angka di bawah berubah sedikit setiap hari. Angka ini dari snapshot 5 Disember 2026, 19:00 UTC,
snapshot yang sama dengan video demo.

- Banci: CoinMarketCap menyenaraikan 39,419 aset: 7,761 aktif, 1,751 tidak aktif dan 29,907 tidak dijejak. 7,761
  daripada 39,419 aktif hari ini: 19.7% (selang 95% 19.3–20.1%).
- Ikut tahun ditambah: bagi setiap tahun 2014 hingga 2023, antara 7.4% dan 17.3% aset yang ditambah tahun itu aktif
  hari ini. 911 daripada 7,963 aset yang ditambah pada 2021 aktif (11.4%); 1,798 daripada 3,542 yang ditambah pada
  2026 (50.8%).
- Tidak aktif atau tidak dijejak: log perubahan API memperkenalkan status tidak dijejak pada 10 Julai 2019 (v1.15.0).
  1,620 daripada 1,751 aset tidak aktif ditambah sebelum 2019; 28,475 daripada 29,907 aset tidak dijejak ditambah pada
  2019 atau selepasnya.
- Bahagian tidak aktif: antara aset yang aktif atau tidak aktif, 1,751 daripada 9,512 kini tidak aktif di
  CoinMarketCap: 18.4% (selang 95% 17.6–19.2%). Aset tidak dijejak tidak masuk bahagian ini.
- Dapatan: 5 pasangan lulus peraturan (dua kumpulan rantai atau tag yang ditambah dalam tahun yang sama, aktif
  daripada setiap aset tersenarai; ADR 0029). Daripada aset yang ditambah pada 2022, 14.2% di Ethereum aktif hari ini
  (169 daripada 1,189) berbanding 4.0% tanpa platform token (20 daripada 505). Empat yang lain membanding tag; tag
  ialah tag CoinMarketCap sendiri. Dua pasangan bahagian tidak aktif yang lama kini di bawah "Tidak aktif ialah label
  yang CoinMarketCap guna sebelum 2019". Satu dapatan lagi datang daripada jadual nasib (di bawah).
- Simbol: 18,364 daripada 39,419 aset tersenarai berkongsi simbol dengan aset lain; 9 aset aktif memakai BTC.
- Satu ambilan penuh: 407 panggilan, 396 kredit pada 5 Disember; segar semula malam itu, dari panggilan pertama
  hingga laman baharu, mengambil 15 minit.
- Nasib 100 teratas, dari 2014: `listings/historical` bagi 37 tarikh dari 2014-01-01 (24 tarikh lama: 24 panggilan,
  24 kredit pada 27 November). Dapatan nasib: daripada 100 teratas 2014-07-01, 100 teratas penuh yang tertua, 47 kini
  tidak aktif di CoinMarketCap, 23 tidak dijejak atau tidak lagi tersenarai dan 30 aktif; 6 masih dalam 100 teratas
  (katalog 2026-12-05). Daripada 100 teratas 2020-01-01, tiada yang tidak aktif hari ini dan 25 tidak dijejak atau
  tidak lagi tersenarai.

## Cuba sendiri

Perlu Docker sahaja. Tiada kunci API; laman dibina dari data sampel.

```sh
git clone https://github.com/aimanmalib/aktuari && cd aktuari
demo/run.sh            # mencetak URL tempatan; Ctrl-C menghentikan dan membuang kontena
demo/run.sh --check    # mula, semak /, /ms/ dan /api/bukti/24478, henti
```

## Ujian

`make check` (luar talian): 320 ujian lulus (5 Disember) dan laman sampel dibina. Laman hidup dengan data
CoinMarketCap: 113 semakan pelayar (Chromium, WebKit iPhone 13, WebKit 320 px), 0 gagal. Kiraan semula bebas dari
jawapan mentah (`tools/recompute.py`): 535 angka, 0 percanggahan; setiap angka pada halaman dapatan memaut resitnya. Angka penuh dalam
[`docs/TEST-RESULTS.md`](docs/TEST-RESULTS.md).

## Had

- Demo luar talian memakai **binaan sampel** (katalog sintetik 5,000 aset), dilabel pada setiap halaman; laman hidup
  memakai data CoinMarketCap.
- Tidak dijejak sejak 2019: kebanyakan aset yang ditambah sejak itu dan tidak lagi aktif berstatus tidak dijejak,
  bukan tidak aktif, jadi bahagian tidak aktif kelihatan rendah bagi suku tahun terkini. Banci mengira ketiga-tiga status.
- Bahagian, bukan jangka hayat: CoinMarketCap tidak memberi tarikh bila aset menjadi tidak aktif.
- Tidak aktif bukan bermakna mati; aset yang kembali aktif dikira dan dilapor.
- Sejarah `listings/historical` bergantung pada pelan API (Startup: dari 2013; Basic: 12 bulan). Tarikh lama diambil
  sekali semasa Startup dan disimpan. CoinMarketCap menyenaraikan 69 aset pada 2014-01-01, jadi dapatan nasib bermula
  pada 2014-07-01.

## Pendedahan AI

Claude Code menulis kebanyakan kod dan dokumentasi repo ini. Narasi video demo memakai
klon suara saya sendiri dari ElevenLabs. Produk ini tidak memakai model bahasa. Setiap alat dan kerjanya (Inggeris):
[`docs/AI_USAGE.md`](docs/AI_USAGE.md).

## Lesen

MIT, lihat [`LICENSE`](LICENSE). Data: [CoinMarketCap API](https://coinmarketcap.com/api/).
