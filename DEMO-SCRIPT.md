# LiqWatch — Demo Video Script (≤3 min)

**Footage:** `liqwatch-demo.mp4` — 150 s (2:30), 1280×756, silent screen
capture of the live dashboard in replay mode (fresh cycle: calm baseline →
SOL crash cascade → cluster alert → loop). Recorded 5 Dec 2026, top
44 px cropped to remove the Chrome-for-Testing banner (raw un-cropped
backup: `liqwatch-demo-raw.mp4`).
**Status of the video file: FINAL WITH VOICEOVER** — `liqwatch-demo-final.mp4`
(150 s, voiceover AI per block timed to shots: B1 0:00, B2 0:20, B3 0:50,
B4 1:40, B5 2:10; verified audio present at 5/30/60/110 s, silent gaps at
90/140 s as designed). Remaining: upload as **unlisted YouTube** and paste
the link into the hackathon submission form.

## Shot list & narration (check actual footage timestamps before recording)

### 0:00–0:20 — Hook + what it is
**On screen:** dashboard header, KPI strip at low numbers, feed trickling.
**Say:** "LiqWatch is a read-only liquidation radar for Solana perps. It
watches the Velocity feed, aggregates liquidations per market, and flags
cascades the moment they happen — no execution, no funds, no signing."

### 0:20–0:50 — The problem (why Velocity, not Drift)
**On screen:** feed rows arriving, health bars near zero, venue badge
"velocity".
**Say:** "The legacy Drift program is paused on-chain, so LiqWatch targets
Velocity — the team's live relaunch — using its official public data API.
No API key, no self-built indexer. Every account health uses the
SDK-verified formula: health equals one minus margin requirement over total
collateral, clamped zero to one hundred."

### 0:50–1:40 — HERO: the cascade
**On screen:** feed accelerates, KPI notional climbs past $2M, the red
**CASCADE** alert fires (83 liquidations, ~$2.1M notional in 60 seconds,
~28–58× baseline, top market SOL-PERP, 6 bankruptcies), per-market table
fills.
**Say:** "Here is the replay cascade — a synthetic scenario, clearly badged
as synthetic. SOL slides from 186 to 138, 55 liquidations hit in about
three and a half minutes, and the radar flags the 60-second bucket the
instant it crosses three times the baseline. This is the demo mode: when
the real feed is quiet, replay guarantees the radar is always demonstrable."

### 1:40–2:10 — Live proof it also works on real data
**On screen:** (cut to terminal or overlay text) `13/13 tests OK`; live-mode
ingest numbers: 87 unique real events, 1 real cluster detected 25 Nov.
**Say:** "The same engine also runs live. Against the real Velocity feed it
ingested 87 unique events and detected one genuine cluster — a dust
bankruptcy storm. Thirteen out of thirteen automated tests pass, covering
the health formula, normalization, dedupe, and cluster detection."

### 2:10–2:30 — Close + links
**On screen:** dashboard overview, repo URL on screen.
**Say:** "Python standard library only — nothing to install. Repo, live
demo, and docs are linked below. LiqWatch: see the cascade before it sees
you."

## Recording the voiceover (remaining step)

1. Play `liqwatch-demo.mp4`, note the exact second the CASCADE alert
   first appears (expected ~0:55–1:20) and adjust the 0:50–1:40 block.
2. Record narration in one take per block (phone mic is fine), or generate
   with any TTS voice.
3. Mux audio over the final video (audio must end by 2:30):
   `ffmpeg -i liqwatch-demo.mp4 -i narration.wav -c:v copy -c:a aac -shortest liqwatch-demo-final.mp4`
4. Upload as **unlisted** to YouTube; the URL goes in the submission form.

## Honesty notes (say them on camera, do not hide)

- The cascade in the footage is **synthetic** and badged as such on screen.
- The live Velocity feed was quiet at recording time (dust bankruptcies
  only) — that is exactly why replay mode exists.
- Drift is shown as a toggle only; its program is paused on-chain.
