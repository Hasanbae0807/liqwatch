"""Ingest sources for LiqWatch.

LiveSource  — polls the official Velocity Data API
              (GET /stats/liquidations, cursor pagination via ?page=).
              Read-only HTTP GETs, no API key. Failures never touch the
              engine's existing data; the error is surfaced in status.

ReplaySource — plays a recorded API response (same JSON envelope) back as a
              live-looking stream: original event order and relative gaps are
              preserved but compressed, timestamps are re-based to "now",
              and the file loops so a demo never runs dry. This is the mode
              that keeps the demo alive when the live feed is quiet — and the
              only mode for the paused Drift venue.
"""

import gzip
import json
import os
import threading
import time
import urllib.parse
import urllib.request
from dataclasses import replace

from .model import normalize_record

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


def load_markets():
    path = os.path.join(DATA_DIR, "markets.json")
    try:
        with open(path) as fh:
            return json.load(fh)
    except OSError:
        return {"perp": {}, "spot": {}}


def fetch_json(url, timeout=30):
    req = urllib.request.Request(url, headers={
        "Accept-Encoding": "gzip",
        "User-Agent": "liqwatch/0.1 (read-only hackathon radar)",
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            data = gzip.decompress(data)
    return json.loads(data)


class LiveSource:
    def __init__(self, cfg, markets, backfill_pages=3):
        self.cfg = cfg
        self.markets = markets
        self.backfill_pages = backfill_pages
        self.status = {"mode": "live", "venue": cfg.venue, "running": False,
                       "last_poll_ts": None, "last_error": None, "fetched_total": 0}
        self._stop = threading.Event()
        self._first = True

    def _poll_once(self, engine):
        info = self.cfg.venue_info
        url = info["api_base"] + info["liquidations_path"]
        pages = self.backfill_pages if self._first else 1
        new_events = []
        for _ in range(pages):
            payload = fetch_json(url)
            records = payload.get("records", [])
            for rec in records:
                new_events.append(normalize_record(rec, self.markets))
            cursor = (payload.get("meta") or {}).get("nextPage")
            if not cursor or not records:
                break
            url = (info["api_base"] + info["liquidations_path"] +
                   "?page=" + urllib.parse.quote(cursor))
        # API returns newest first; feed the engine oldest first.
        added = 0
        for ev in sorted(new_events, key=lambda e: e.orig_ts):
            if engine.add_event(ev):
                added += 1
        self.status["fetched_total"] += added
        self.status["last_poll_ts"] = int(time.time())
        self.status["last_error"] = None
        self._first = False

    def run(self, engine):
        self.status["running"] = True
        while not self._stop.is_set():
            try:
                self._poll_once(engine)
            except Exception as exc:  # keep prior data; surface the error
                self.status["last_error"] = f"{type(exc).__name__}: {exc}"
                self.status["last_poll_ts"] = int(time.time())
            self._stop.wait(self.cfg.poll_seconds)
        self.status["running"] = False

    def stop(self):
        self._stop.set()


class ReplaySource:
    def __init__(self, cfg, markets, path=None):
        self.cfg = cfg
        self.markets = markets
        self.path = path or os.path.join(DATA_DIR, "replay-cascade.json")
        self.status = {"mode": "replay", "venue": cfg.venue, "running": False,
                       "file": os.path.basename(self.path), "cycle": 0,
                       "emitted_total": 0, "synthetic": None, "last_error": None}
        self._stop = threading.Event()
        self._events = []
        self._load()

    def _load(self):
        with open(self.path) as fh:
            payload = json.load(fh)
        records = payload.get("records", []) if isinstance(payload, dict) else payload
        self.status["synthetic"] = bool(payload.get("_synthetic")) if isinstance(payload, dict) else False
        events = [normalize_record(r, self.markets) for r in records]
        events.sort(key=lambda e: e.orig_ts)
        self._events = events

    def _delay(self, gap_seconds):
        # Compress real gaps: keep the shape (calm minutes become ~2s,
        # cascade seconds stay sub-second), cap the wait.
        return min(max(gap_seconds * 0.05, 0.08), 2.5) / max(self.cfg.replay_speed, 0.01)

    def run(self, engine):
        self.status["running"] = True
        while not self._stop.is_set():
            self.status["cycle"] += 1
            cycle = self.status["cycle"]
            prev_ts = None
            for ev in self._events:
                if self._stop.is_set():
                    break
                if prev_ts is not None:
                    self._stop.wait(self._delay(ev.orig_ts - prev_ts))
                prev_ts = ev.orig_ts
                out = replace(ev, ts=int(time.time()))
                if cycle > 1:
                    out = replace(out, liquidation_id=f"{ev.liquidation_id}~r{cycle}")
                if engine.add_event(out):
                    self.status["emitted_total"] += 1
            self._stop.wait(1.0)
        self.status["running"] = False

    def stop(self):
        self._stop.set()


def make_source(cfg, markets):
    mode = cfg.effective_mode()
    if mode == "live":
        return LiveSource(cfg, markets)
    path = cfg.replay_file or None
    return ReplaySource(cfg, markets, path)
