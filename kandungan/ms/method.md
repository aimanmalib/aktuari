## Apa yang diukur

Bagi setiap aset yang CoinMarketCap senaraikan sebagai aktif atau tidak aktif, Aktuari membaca tarikh CoinMarketCap menambahnya dan status penyenaraiannya pada masa petikan. Bahagian ialah bilangan aset tidak aktif dibahagi bilangan aset dalam kumpulan. Ia dikira untuk seluruh katalog dan untuk setiap suku tahun ditambah, tag utama dan rantai.

Carta suku tahun dibaca sebagai profil umur katalog: aset yang ditambah pada 2014 sudah dua belas tahun berpeluang menjadi tidak aktif, aset yang ditambah tahun ini baru beberapa bulan. Ia bukan ramalan untuk mana-mana aset.

## Kenapa bahagian dan bukan jangka hayat

Rancangan asal ialah jadual hayat Kaplan–Meier: berapa lama aset kekal aktif, dari titik data pertama hingga hari ia menjadi tidak aktif. CoinMarketCap tidak memberi tarikh bila sesuatu aset menjadi tidak aktif: titik akhir map tidak memulangkan titik data pertama atau terakhir untuk mana-mana aset tidak aktif, dan titik akhir info tiada medan untuknya (lihat halaman maklum balas API). Tanpa tarikh itu tiada jangka hayat untuk dilukis, jadi Aktuari melaporkan bahagian pada satu tarikh. Kod Kaplan–Meier dan ujiannya kekal dalam repositori untuk hari tarikh tamat itu tersedia.

## Selang

Setiap bahagian membawa selang skor Wilson 95%. Tidak seperti selang normal biasa, ia kekal antara 0% dan 100% dan mengekalkan liputannya untuk kumpulan yang bahagiannya hampir 0% atau 100%, iaitu kebanyakan suku tahun terkini. Kumpulan dengan aset kurang daripada minimum di halaman ini tidak diberi bahagian, hanya kiraannya.

## Maksud "tidak aktif"

Tidak aktif di CoinMarketCap bermaksud CoinMarketCap tidak lagi menjejak pasaran untuk aset itu. Sesuatu projek boleh terus berjalan, berpindah ke rantai lain atau menukar nama. Aset tidak dijejak, yang CoinMarketCap senaraikan tanpa menjejaknya, dikira berasingan dan dikecualikan daripada setiap bahagian. Aktuari menerangkan katalog; ia tidak menilai syiling atau mencadangkan membeli atau menjual mana-mana daripadanya.
