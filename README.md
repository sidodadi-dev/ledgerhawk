[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/sidodadi-dev/ledgerhawk/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/sidodadi-dev/ledgerhawk/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

# Ledgerhawk

Bot trading kertas untuk bounty [BTC Ledger: Trade 14 Assets, Keep the Most BTC](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4):
mulai dari 1 BTC, berdagang ETH/SOL/RAY yang dikutip dalam BTC pada candle
15-menit, fee 0,3% per trade, dinilai dari `BTC akhir × (1 − drawdown terburuk)`.

## Cara kerja (singkat)

- **Masuk** hanya saat tren naik terkonfirmasi: close di atas rata-rata
  16 candle terakhir (4 jam), 30% dari total holdings per aset.
- **Keluar** hanya lewat trailing stop 4% dari puncak posisi, atau lewat
  penjaga drawdown (likuidasi semua bila ekuitas −5% dari puncak).
  Tidak ada exit crossunder — di rally sungguhan, keluar-masuk berulang
  hanya menghabiskan fee.
- **Penjaga drawdown**: berhenti beli baru bila ekuitas −2% dari puncak.
  Uang tunai (BTC) tidak bisa drawdown, jadi bot menepi saat rezim memburuk.
- Cermin ledger internal melacak saldo, posisi, dan order pending dari
  baris-baris yang dilihat, sehingga bot selalu tahu total holdings-nya.
  Semua hitungan integer — dua run pada candle yang sama memberi keputusan
  identik.

Detail lengkap: [STRATEGY.md](STRATEGY.md).

## Hasil practice (jendela 1–4 Des 2026, grade-local kit)

| Bot | Skor | BTC akhir | Drawdown | Trade |
|---|---|---|---|---|
| Baseline momentum-python (kit) | 0,6209 | 0,7880 | 21,20% | 440 |
| **Ledgerhawk** | **1,0517** | **1,0743** | **2,10%** | **5** |

## Menjalankan

```sh
python3 -P -s main.py
```

Satu baris JSON candle masuk lewat stdin, satu baris JSON keputusan keluar
lewat stdout (`{"action":"hold"}` / `{"action":"buy","pct":30}` /
`{"action":"sell","pct":100}`). Python 3.13 stdlib-only, tanpa network,
tanpa file, tanpa randomness.
