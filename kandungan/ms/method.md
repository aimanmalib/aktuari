## Apa yang diukur

Aktuari mengira setiap aset yang CoinMarketCap senaraikan di bawah setiap satu daripada tiga status penyenaraiannya: aktif, tidak aktif dan tidak dijejak. CoinMarketCap menambah status tidak dijejak dalam API v1.15.0 pada 10 Julai 2019, sebagai keadaan antara aktif dan tidak aktif. Banci ini memberi bahagian aktif daripada semua aset tersenarai, untuk seluruh katalog dan untuk setiap tahun kalendar ditambah. Ia dipapar di halaman utama dan halaman kohort.

Bahagian tidak aktif ialah pandangan kedua. Bagi setiap aset yang CoinMarketCap senaraikan sebagai aktif atau tidak aktif, Aktuari membaca tarikh CoinMarketCap menambahnya dan status penyenaraiannya pada masa petikan. Bahagian ialah bilangan aset tidak aktif dibahagi bilangan aset dalam kumpulan. Ia dikira untuk seluruh katalog dan untuk setiap suku tahun ditambah, tag utama dan rantai.

Carta suku tahun dibaca sebagai profil umur katalog: aset yang ditambah pada 2014 sudah dua belas tahun berpeluang menjadi tidak aktif, aset yang ditambah tahun ini baru beberapa bulan. Ia bukan ramalan untuk mana-mana aset.

## Kenapa bahagian dan bukan jangka hayat

Rancangan asal ialah jadual hayat Kaplan–Meier: berapa lama aset kekal aktif, dari titik data pertama hingga hari ia menjadi tidak aktif. Titik akhir map tidak memberi tarikh bila sesuatu aset menjadi tidak aktif: ia tidak memulangkan titik data pertama atau terakhir untuk mana-mana aset tidak aktif, dan titik akhir info tiada medan untuknya (lihat halaman maklum balas API). Jadi bahagian tidak aktif diukur pada satu tarikh. Titik akhir senarai sejarah memang memberi bulan setiap aset berada dalam kedudukan CoinMarketCap, dan itu cukup untuk jadual hayat masa berkedudukan; jadual itu belum dibina di sini. Kod Kaplan–Meier dan ujiannya kekal dalam repositori untuknya.

## Dapatan dalam satu tahun ditambah

Bahagian tidak aktif kebanyakannya mengukur bila sesuatu aset ditambah: CoinMarketCap memberi status tidak aktif kepada kebanyakan aset yang ditambah sebelum 2019 dan menyenaraikan aset baharu yang tidak dijejaknya sebagai tidak dijejak. Oleh itu membanding kumpulan merentas tahun bermakna membanding era label. Dapatan di laman ini membandingkan dua kumpulan rantai, atau dua kumpulan tag, yang ditambah dalam tahun kalendar yang sama, pada bahagian aktif daripada setiap aset tersenarai tahun dan kumpulan itu, termasuk yang tidak dijejak. Ambangnya ada dalam takrif di atas dan dalam satu fail config; ia ditetapkan sebelum perbandingan dan tidak diubah untuk mencapai bilangan dapatan. Tag ialah tag CoinMarketCap sendiri, dan tag ekosistem mungkin ditambah apabila CoinMarketCap mula menjejak sesuatu aset, jadi dapatan tag boleh sebahagiannya mencerminkan cara tag diberi. Tahun semasa dikecualikan kerana senarai yang ditambah beberapa bulan lalu mungkin belum ada data pasaran.

## Kumpulan tanpa platform token

Aset tanpa `platform` berada dalam kumpulan "Tiada platform token", bukan "syiling asli": pada 2026 CoinMarketCap menambah ratusan senarai bernama "… (Derivatives)" (senarai niaga hadapan dan pra-pasaran) tanpa platform. Senarai itu menjadi kumpulan rantai tersendiri; bilangannya ada dalam takrif di atas.

## Simbol yang dikongsi

CoinMarketCap mengenal pasti aset dengan id. Simbol tidak unik, jadi Aktuari memakai id di mana-mana dan halaman simbol mengira berapa aset tersenarai berkongsi simbol dengan aset lain.

## Selang

Setiap bahagian membawa selang skor Wilson 95%. Tidak seperti selang normal biasa, ia kekal antara 0% dan 100% dan mengekalkan liputannya untuk kumpulan yang bahagiannya hampir 0% atau 100%, iaitu kebanyakan suku tahun terkini. Kumpulan dengan aset kurang daripada minimum di halaman ini tidak diberi bahagian, hanya kiraannya.

## Maksud "tidak aktif"

Tidak aktif di CoinMarketCap bermaksud CoinMarketCap tidak lagi menjejak pasaran untuk aset itu. Sesuatu projek boleh terus berjalan, berpindah ke rantai lain atau menukar nama. Aset tidak dijejak, yang CoinMarketCap senaraikan tanpa menjejaknya, dikira berasingan dan dikecualikan daripada setiap bahagian tidak aktif. Kedua-dua status itu terbahagi mengikut tarikh ditambah: kebanyakan aset tidak aktif ditambah sebelum 2019 dan kebanyakan aset tidak dijejak pada 2019 atau selepasnya (kiraannya dalam takrif di atas). Oleh itu bahagian tidak aktif bagi kumpulan baharu kecil sebahagiannya kerana asetnya yang tidak aktif hari ini kebanyakannya tidak dijejak. Aktuari menerangkan katalog; ia tidak menilai syiling atau mencadangkan membeli atau menjual mana-mana daripadanya.
