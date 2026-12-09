# Ledgerhawk — STRATEGY.md

Bot trading kertas untuk bounty **BTC Ledger: Trade 14 Assets, Keep the Most BTC**
(`u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4`). Satu file `main.py`,
Python 3.13 stdlib-only, deterministik penuh, tanpa network dan tanpa file.

## Metrik yang dinilai (target)

```
skor = BTC akhir × (1 − drawdown terburuk)
```

Syarat hadiah: minimal 1 trade terisi (bot yang hanya hold skor 1,0 tapi TIDAK
berhak hadiah). Target bot ini:

1. **Skor practice LEBIH TINGGI dari baseline momentum kit DAN dari 1,0** (hold).
2. **Drawdown terburuk sekecil mungkin** — karena skor dikali (1 − D), setiap
   persen drawdown memotong skor sama besarnya dengan setiap persen kerugian
   akhir.
3. **Minimal 1 trade terisi.**

Hasil ukur di jendela practice (1–4 Des 2026, 288 langkah, grade-local kit):

| Bot | Skor | BTC akhir | Drawdown | Trade terisi |
|---|---|---|---|---|
| Baseline momentum-python (kit) | 0,6209 | 0,7880 | 21,20% | 440 |
| Hold (tidak trade) | 1,0000 | 1,0000 | 0% | 0 — tidak berhak hadiah |
| **Ledgerhawk** | **1,0517** | **1,0743** | **2,10%** | **5** |

Baseline kalah bukan karena momentum salah arah, melainkan karena ia
berdagang 440 kali: fee 0,3% per trade saja memakan 0,232 BTC. Pelajaran
utamanya: **di jendela 288 langkah dengan fee 0,3% dan eksekusi di open
berikutnya, frekuensi trade adalah musuh** — setiap keluar-masuk harus
dibayar dengan gerakan harga yang jauh lebih besar dari noise 15-menit.

## Cara bot memutuskan

Bot memelihara **cermin ledger sendiri** (saldo BTC, posisi tiap aset, order
yang menunggu terisi) yang dibangun hanya dari baris-baris yang ia lihat, jadi
ia selalu tahu total holdings E miliknya. Semua perbandingan memakai aritmetika
integer (tanpa float), sehingga dua run pada candle yang sama memberi
keputusan identik di tiap baris.

Per aset (ETH, SOL, RAY), per baris:

**Masuk (beli 30% dari total holdings)** — hanya bila ketiganya benar:
- close terakhir **di atas rata-rata 16 candle terakhir** (SMA 4 jam): aset
  sedang dalam tren naik jangka pendek;
- ekuitas masih dalam 2% dari puncaknya (penjaga drawdown, lihat bawah);
- langkah ke-272 atau sebelumnya (tidak ada posisi baru di 16 langkah
  terakhir — order di ujung jendela tak sempat menutup fee-nya).

**Keluar (jual 100%)** — hanya dua pemicu, dan tidak ada yang lain:
- **Trailing stop 4%**: close jatuh lebih dari 4% di bawah close tertinggi
  sejak posisi dibuka. Ini satu-satunya exit teknikal: tidak ada exit
  "crossunder" SMA, karena di rally sungguhan harga berulang kali turun di
  bawah rata-ratanya — setiap exit lalu re-entry menghabiskan fee dan
  slippage satu candle.
- **Penjaga drawdown**: bila ekuitas jatuh lebih dari 5% dari puncaknya,
  semua posisi dilikuidasi sekaligus.

**Selain itu: hold.** Bila ragu, bot menjawab hold. Order di langkah terakhir
tidak terisi; aset yang tak punya candle di suatu langkah tak mendapat baris —
keduanya ditangani cermin ledger (order pending yang baris berikutnya datang
lebih dari 15 menit kemudian dianggap ditolak, tanpa mengubah apa pun).

## Parameter (hanya 4 yang berarti)

| Parameter | Nilai | Alasan |
|---|---|---|
| SMA entry | 16 candle (4 jam) | Cukup panjang untuk menyaring noise 15-menit, cukup pendek untuk ikut rally yang mulai di tengah jendela |
| Ukuran posisi | 30% per aset | Maks ~90% terinvestasi bila ketiga aset tren bersamaan; satu aset yang jatuh tak bisa menghancurkan ekuitas sendirian |
| Trailing stop | 4% dari puncak posisi | Lebih lebar dari noise harian (±2–3%), lebih sempit dari pembalikan tren |
| Penjaga drawdown | stop beli di −2%, likuidasi di −5% dari puncak ekuitas | Uang tunai (BTC) tidak bisa drawdown; penjaga membatasi berapa banyak yang bisa diambil rezim buruk sebelum bot menepi |

## Mengapa drawdown dijaga

Skor adalah perkalian, bukan penjumlahan: posisi yang naik 9% lalu turun 9%
dari puncaknya memberi skor ≈ 1,09 × 0,91 ≈ 0,99 — lebih buruk daripada
tidak trade sama sekali. Menjaga drawdown kecil sama pentingnya dengan
mengejar BTC akhir. Karena itu bot hanya memegang aset saat tren naik
terkonfirmasi, keluar lewat trailing stop sebelum pembalikan dalam, dan
berhenti menambah risiko saat ekuitasnya sendiri sudah turun 2% dari puncak.

## Validasi anti-overfit

Strategi dipilih bukan dari satu angka jendela penuh, melainkan dari tiga uji:

- **Dua paruh jendela practice**: paruh 1 (1–2 Des, datar) skor 0,9851
  (rugi kecil di chop, lebih baik dari buy-and-hold 0,9772); paruh 2 (3–4 Des,
  rally +9%) skor 1,0467 — bot menangkap sebagian besar rally.
- **Jendela cermin (inverted)**: seluruh return practice dibalik tanda untuk
  mensimulasikan jendela final yang tren turun. Ledgerhawk skor 0,9358,
  sementara buy-and-hold 0,8373 — penjaga dan trailing stop melindungi
  ~10 poin skor saat rezim berbalik.
- **Ketahanan parameter**: keluarga SMA 8/16/32 dengan trailing stop 3–4%
  dan ukuran 25–30% semuanya memberi skor practice 1,03–1,05 — hasilnya
  bukan ujung pisau dari satu kombinasi yang di-tune habis-habisan.
  Filter tambahan yang diuji dan DITOLAK karena memperburuk hasil:
  exit crossunder SMA (whipsaw, skor ~0,95), filter "SMA harus naik"
  (masuk terlambat), cooldown re-entry 12 langkah, trailing stop 2%
  (terlalu sempit, 19–26 trade).
