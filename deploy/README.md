# Deploy LiqWatch

Two options — pick one (or both):

## A. Live dashboard (recommended) — Render, free tier

The server is stdlib-only Python, so it runs anywhere `python3` exists.

1. Push this repo to GitHub (public).
2. In Render (dashboard.render.com): **New → Web Service → connect the repo**.
   Render auto-detects `render.yaml` at the repo root.
3. Deploy. The service starts in **replay mode** (the cascade demo loops
   forever), so the public URL always shows the radar working.
4. Copy the public URL (e.g. `https://liqwatch.onrender.com`) into the
   hackathon submission form.

Notes:
- Free tier sleeps after inactivity — first load after idle can take ~30–60 s.
- To serve the **live** feed instead, change `LIQWATCH_MODE` to `live` in
  `render.yaml` (or in the Render dashboard env vars). Live mode polls the
  public Velocity API — no key needed.
- Health check: `GET /api/health` → `{"ok": true, ...}`.

## B. Static snapshot — GitHub Pages (no server)

`docs/` contains a frozen snapshot of the dashboard (HTML + JSON captured
mid-cascade, 5 Dec 2026) with a visible "FROZEN SNAPSHOT" banner.

1. Push this repo to GitHub (public).
2. Repo → Settings → Pages → Source: **Deploy from a branch** →
   branch `main`, folder **`/docs`**.
3. URL: `https://<user>.github.io/liqwatch/` — put this in the submission
   form as the demo link (label it as a snapshot; the live server URL from
   option A is the primary demo).

## What needs a logged-in session (cannot be done offline)

- Creating the GitHub repo + pushing (GitHub account login).
- Creating the Render service (Render account login, connect GitHub).
- Enabling GitHub Pages (repo Settings).
