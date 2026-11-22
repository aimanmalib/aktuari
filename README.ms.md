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

Aktuari membaca katalog itu melalui API CoinMarketCap dan menjadikannya jadual kemandirian. Setiap aset "lahir" pada
data pertamanya dan "mati" bila CoinMarketCap menandanya tidak aktif, pada data terakhirnya. Laman melukis lengkung
Kaplan–Meier dengan jalur keyakinan 95% ikut suku tahun lahir, tag dan rantai, membandingkan kumpulan dengan ujian
log-rank, dan menunjukkan nasib 100 teratas setiap tahun. Setiap angka memaut ke panggilan API di belakangnya.

> **Bukan nasihat kewangan.** Tiada ramalan harga, tiada isyarat beli atau jual. "Tidak aktif di CoinMarketCap" ialah
> bendera status CoinMarketCap, bukan dakwaan bahawa projek itu sudah tamat.

## Cuba sendiri

Perlu Docker sahaja. Tiada kunci API; laman dibina dari data sampel.

```sh
git clone https://github.com/aimanmalib/aktuari && cd aktuari
demo/run.sh            # mencetak URL tempatan; Ctrl-C menghentikan dan membuang kontena
demo/run.sh --check    # mula, semak /, /ms/ dan /api/bukti/24478, henti
```

## Ujian

`make check` (luar talian): 172 ujian lulus dan laman sampel dibina. Angka penuh dalam
[`docs/TEST-RESULTS.md`](docs/TEST-RESULTS.md).

## Had

- Hari ini laman hidup dan demo memakai **binaan sampel** (katalog sintetik 5,000 aset), dilabel pada setiap halaman,
  sehingga kunci API sampai ke pelayan.
- Tidak aktif bukan bermakna mati; aset yang kembali aktif dikira dan dilapor.
- Sejarah `listings/historical` bergantung pada pelan API (Startup: dari 2013; Basic: satu tahun).

## Pendedahan AI

Claude Code menulis kebanyakan kod dan dokumentasi repo ini di bawah arahan dan semakan saya. Narasi video demo memakai
klon suara saya sendiri dari ElevenLabs. Produk ini tidak memakai model bahasa.

## Lesen

MIT, lihat [`LICENSE`](LICENSE). Data: [CoinMarketCap API](https://coinmarketcap.com/api/).
