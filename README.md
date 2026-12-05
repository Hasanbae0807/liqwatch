# LiqWatch — Liquidation Radar for Solana Perps

A **read-only** liquidation radar for the Solana perps ecosystem, built for the
Solana **Perps and Prediction Markets Hackathon** (main track, infrastructure
side — this is market risk tooling, not a trading or prediction product).
**Submission deadline: 8 Dec 2026 16:00 ET (9 Dec 2026 04:00 WIB).**

LiqWatch watches liquidation activity on **Velocity** (the live successor of
the paused legacy Drift deployment), aggregates it per market, detects
liquidation clusters/cascades, and shows everything on a live dashboard.

**Read-only by design:** no order execution, no position management, no user
funds, no signing — only public HTTP GETs against the official data API.

## Why Velocity, not Drift?

The legacy Drift program is paused on-chain (its recent transactions revert),
while Velocity — the team's relaunch — is live. LiqWatch therefore targets
Velocity by default and keeps Drift as a config toggle (see below). All data
comes from the **official Velocity Data API** (`https://data.velocity.exchange`,
free, no API key) — LiqWatch deliberately does **not** run its own indexer.

## Quick start

Requires Python 3.10+ — standard library only, nothing to install.

```bash
# Live mode: poll the real Velocity liquidation feed
python3 run.py --mode live            # http://127.0.0.1:8787

# Replay mode: stream a recorded/synthetic scenario (demo-safe)
python3 run.py --mode replay          # cascade scenario, loops forever

# Replay the recorded REAL feed instead of the scenario
python3 run.py --mode replay --replay-file data/replay-live.json

# Tests (13/13 pass)
python3 -m unittest discover -s tests -v
```

Open http://127.0.0.1:8787 for the dashboard.

## Demo

▶️ **Demo video (≤3 min):** see [`DEMO-SCRIPT.md`](DEMO-SCRIPT.md) for the
narrated walkthrough (hero: the replay cascade — a SOL 186→138 crash with
55 liquidations in ~3.5 min, detected live as a 29.5×-baseline cluster).

🌐 **Public demo (static snapshot):** [`docs/`](docs/) hosts a frozen
snapshot of the dashboard on GitHub Pages — the live dashboard needs the
Python server above; the snapshot shows exactly what the radar looks like
mid-cascade.

## Modes & venue toggle

| Setting | Values | Notes |
|---|---|---|
| `--mode` | `live` / `replay` / `auto` (default `auto`) | `auto` = live when the venue has a live feed, else replay |
| `--venue` | `velocity` (default) / `drift` | `drift` has no live feed (program paused) → always replay, with a visible note in `/api/status` |
| `--port` | default `8787` | |
| `--replay-file` | path | default `data/replay-cascade.json` |
| `--replay-speed` | float, default `1.0` | higher = faster playback |

Environment variables mirror the flags: `LIQWATCH_MODE`, `LIQWATCH_VENUE`,
`LIQWATCH_HOST` (default `127.0.0.1`), `LIQWATCH_PORT`, `LIQWATCH_REPLAY_FILE`,
`LIQWATCH_REPLAY_SPEED`, `LIQWATCH_POLL_SECONDS` (default 20).

## Deploy

The server is stdlib-only Python, so any host that runs `python3` works:

```bash
LIQWATCH_HOST=0.0.0.0 LIQWATCH_PORT=$PORT LIQWATCH_MODE=replay python3 run.py
```

A ready-made [`render.yaml`](deploy/render.yaml) is included for a one-click
Render free web service (replay mode, so the public dashboard always shows
the cascade demo). Static hosting (GitHub Pages) can serve the frozen
snapshot in [`docs/`](docs/) — see [`deploy/README.md`](deploy/README.md).

## How it works

```
Velocity Data API ──► ingest ──► normalize ──► radar engine ──► HTTP API ──► dashboard
 (live polling)        │            │              │                            ▲
 recorded files ───────┘            │              ├─ per-market aggregates     │
 (replay player)                    │              ├─ 60s time buckets          │
                                    │              └─ cluster/cascade detect   │
                                    └─ health via SDK-verified formula:
                                       health = clamp(0..100, (1 − MMR/TC) × 100)
```

- **Ingest (live):** polls `GET /stats/liquidations` (rolling 31 days),
  backfills 3 pages via the API's cursor pagination (`?page=`), dedupes by
  (txSig, liquidationId). Poll failures never discard existing data.
- **Ingest (replay):** plays an API-envelope JSON file as a live-looking
  stream — order and relative gaps preserved but time-compressed, timestamps
  re-based to now, looping. Guarantees a working demo even when the live
  feed is quiet.
- **Normalize:** one `LiquidationEvent` per record across all six liquidation
  types (perp, spot, borrow-for-PnL, PnL-for-deposit, perp/spot bankruptcy),
  with per-type notional sizing and health computed from the record's own
  margin requirement / total collateral.
- **Engine:** ring buffer (5,000 events) → per-market aggregates (count,
  notional, unique accounts, bankruptcies) + cluster detection: a 60-second
  bucket is flagged when it holds ≥5 events and its notional (or count) is
  ≥3× the median baseline of the other buckets.

### API endpoints

| Endpoint | Description |
|---|---|
| `GET /` | Dashboard (KPI strip, live feed, cluster alerts, per-market table) |
| `GET /api/status` | Mode, venue, source health, replay cycle / last poll |
| `GET /api/events?limit=N` | Newest-first normalized events (max 500) |
| `GET /api/stats` | Aggregates, per-market rows, largest liquidation, clusters |
| `GET /api/clusters` | Cluster list only |
| `GET /api/health` | Liveness + buffered event count |

## Verified results (1 Dec 2026)

- **Live end-to-end:** server in live mode ingested 87 unique events from
  the real API (90 raw records, dedupe working) and detected **1 real
  cluster** from genuine data (a dust-bankruptcy storm, 25 Nov).
- **Replay end-to-end:** cascade scenario plays fully and loops; cluster
  detected: 91 events/bucket, **$2,215,828 notional, 29.5× baseline**,
  top market SOL-PERP, 6 bankruptcies.
- **Tests: 13/13 pass** — health formula (SDK-verified example: MMR 250 /
  TC 500 → 50; liquidation point = 0; clamps), normalization of all types,
  dedupe, engine aggregation, cluster ON on cascade data, cluster OFF on
  calm data, recorded real data loads intact.

## Data files & honesty notes

- `data/replay-live.json` — **real data**, recorded from the live API on
  1 Dec 2026 (`tools/record_live.py`, 3 pages, 90 records). At recording time
  the feed was dominated by dust `spotBankruptcy` records from the venue's
  relaunch window (87 unique events, ~$60 total notional) — which is exactly
  why replay mode exists.
- `data/replay-cascade.json` — **synthetic scenario** (`_synthetic: true` in
  the file): a SOL-PERP crash cascade (calm baseline → 55 liquidations in
  ~3.5 min as SOL slides 186→138 → ETH/BTC tail) generated by
  `tools/make_cascade.py` in the exact API record schema. It exists to demo
  cluster detection end-to-end. It is **not** real market data and is labeled
  as synthetic in the dashboard badge whenever it plays.
- `data/markets.json` — market index → symbol map from `GET /stats/markets`.

## Layout

```
run.py                  launcher
liqwatch/
  config.py             venue toggle + env config
  model.py              record normalization + health formula
  engine.py             aggregates + cluster detection (pure, tested)
  ingest.py             live poller + replay player
  server.py             HTTP server + JSON API
  dashboard.html        single-file dashboard
data/                   markets map + replay datasets
tools/                  record_live.py, make_cascade.py
tests/                  unittest suite (model + engine)
docs/                   static snapshot of the dashboard (GitHub Pages)
deploy/                 render.yaml + deploy notes
```

## Roadmap (post-v1)

- Velocity WebSocket (`/ws`) pricing/candle stream for a live price overlay.
- Per-account watchlist alerts (webhook) when an account's market cascades.
- Cascade "value at risk" curve: replay a price shock against recorded
  liquidation prices to estimate follow-on liquidation notional.

## License

MIT — see [`LICENSE`](LICENSE).
