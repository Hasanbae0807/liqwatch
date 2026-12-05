# LiqWatch — STATUS (v1, dibangun 1 Des 2026)

Submission target: Solana Perps & Prediction Markets Hackathon, main track
(pool $101K), **deadline submit 6 Des 2026 04:00 WIB**. Status: **BUILD v1
SELESAI — belum submit** (tugas ini build saja).

## Arsitektur

Python 3.12, **stdlib murni** (nol dependensi — tidak ada npm/pip install).
Alur: sumber data → normalisasi → engine → HTTP API → dashboard satu file.

- `liqwatch/config.py` — toggle venue: `velocity` (default, live) /
  `drift` (paused → replay-only + catatan status). Mode `live|replay|auto`.
- `liqwatch/model.py` — normalisasi 6 tipe likuidasi skema Velocity Data API
  → `LiquidationEvent` (notional per tipe, simbol market, health).
  Rumus health = SDK-verified (RESEARCH.md §9b):
  `clamp(0..100, (1 − MMR/totalCollateral) × 100)`; TC=0 → health 0.
- `liqwatch/engine.py` — ring buffer 5.000 event; agregasi per market
  (count, notional, unique users, bankruptcy); deteksi cluster: bucket 60 dtk
  dengan ≥5 event DAN notional/count ≥3× median baseline bucket lain.
- `liqwatch/ingest.py` — `LiveSource`: polling `GET
  https://data.velocity.exchange/stats/liquidations`, backfill 3 halaman via
  cursor `?page=`, dedupe (txSig, liquidationId), error tidak menghapus data
  lama. `ReplaySource`: putar file envelope API sebagai stream (gap waktu
  dikompres, ts di-rebase ke "now", loop + penanda cycle).
- `liqwatch/server.py` + `dashboard.html` — dashboard (KPI, feed live, panel
  cluster, tabel per market) + `/api/status|events|stats|clusters|health`.

## Cara jalanin

```bash
cd ~/workspace/solana-perps-hackathon/liqwatch
python3 run.py --mode live        # feed asli Velocity   → :8787
python3 run.py --mode replay      # skenario cascade     → :8787
python3 -m unittest discover -s tests -v
```

## Yang SUDAH jalan (terverifikasi 1 Des 2026)

- ✅ **Live end-to-end**: server mode live polling API asli → 87 event unik
  ke-ingest (90 record mentah, dedupe bekerja), agregasi per market tampil,
  dan engine mendeteksi **1 cluster dari data asli** (badai dust bankruptcy
  25 Nov). `/api/status` bersih, `last_error: null`.
- ✅ **Replay end-to-end**: skenario cascade terputar penuh + loop (cycle 2+);
  cluster terdeteksi: 91 event/bucket, notional $2.215.828, **29,5× baseline**,
  top market SOL-PERP, 6 bankruptcy. Dashboard ter-serve (7.408 byte) dan
  endpoint events/stats/clusters merespons benar.
- ✅ **Toggle Drift**: `--venue drift` → mode resolve ke replay + note
  "Legacy Drift program is paused on-chain; no live feed. Replay only."
- ✅ **Test otomatis: 13/13 lulus** — perintah:
  `python3 -m unittest discover -s tests -v` → `Ran 13 tests ... OK`.
  Cakupan: rumus health (contoh terverifikasi SDK: MMR 250/TC 500 → 50;
  titik likuidasi = 0; clamp), normalisasi perp/spot/bankruptcy, notional
  spot = liability×price, dedupe, agregasi engine, cluster NYALA di data
  cascade, cluster MATI di data tenang, data rekaman asli termuat utuh.

## Data

- `data/replay-live.json` — data ASLI terekam 1 Des (`tools/record_live.py`,
  3 halaman, 90 record). Isi saat ini didominasi dust `spotBankruptcy`
  (~$60 total) — feed Velocity lagi sepi pasca-relaunch; inilah alasan
  mode replay wajib ada.
- `data/replay-cascade.json` — skenario SINTETIS (101 record, label
  `_synthetic: true` di file + badge dashboard): cascade SOL 186→138.
  Bukan data pasar asli; jangan pernah dipresentasikan sebagai data asli.
- `data/markets.json` — peta indeks→simbol dari `GET /stats/markets`
  (perp: SOL/BTC/ETH/HYPE/ZEC; spot: USDT/SOL/wBTC/wETH/ZEC).

## Yang BELUM / blocker

- ⚠️ **Feed live sepi secara struktural**: likuidasi perp bernilai nyata
  belum muncul di jendela 31 hari API (venue baru relaunch, deposit sempat
  pause). Bukan blocker build — demo utama bertumpu pada replay; live tetap
  jalan dan akan menangkap event baru begitu muncul (polling 20 dtk).
- ⏳ Belum ada: WebSocket pricing overlay, alert webhook per akun, kurva
  "value at risk" (shock simulator) — semua di roadmap README, kandidat
  penguat sebelum submit 6 Des.
- ⏳ Belum dikerjakan (di luar tugas build ini): registrasi/submit di
  hackathons.solana.com, repo publik GitHub, video demo ≤3 mnt, deploy
  dashboard publik.
- Catatan kecil: di mode replay, `span_hours` di `/api/stats` ≈ 0 karena
  semua ts display terkompres ke menit berjalan — kosmetik, bukan bug data.

## Keamanan / kepatuhan filter

Read-only total: hanya GET publik tanpa API key; tidak ada signing, tidak
ada eksekusi posisi, tidak ada dana user, bukan produk prediction market,
bukan fasilitasi taruhan — murni tooling monitoring risiko sisi perps/infra.
