"""LiqWatch configuration.

Venue toggle (locked decision, 29 Nov 2026):
  - velocity (default): live venue. Data via the official Velocity Data API
    (https://data.velocity.exchange) — no API key, no self-built indexer.
  - drift: legacy program is PAUSED on-chain (instructions revert). Kept as a
    config toggle only; there is no live Drift feed, so drift mode always
    falls back to replay with a visible status note.

Everything is read-only: no signing, no position execution, no user funds.
"""

import os

VENUES = {
    "velocity": {
        "name": "Velocity",
        "api_base": "https://data.velocity.exchange",
        "liquidations_path": "/stats/liquidations",
        "live": True,
        "note": "Official Velocity Data API (rolling 31d liquidation records).",
    },
    "drift": {
        "name": "Drift (legacy)",
        "api_base": None,
        "liquidations_path": None,
        "live": False,
        "note": "Legacy Drift program is paused on-chain; no live feed. Replay only.",
    },
}


class Config:
    def __init__(self, env=None):
        env = os.environ if env is None else env
        self.venue = env.get("LIQWATCH_VENUE", "velocity").lower()
        if self.venue not in VENUES:
            raise ValueError(f"unknown venue: {self.venue!r} (choose from {sorted(VENUES)})")
        # mode: "live" | "replay" | "auto" (live if venue supports it, else replay)
        self.mode = env.get("LIQWATCH_MODE", "auto").lower()
        self.host = env.get("LIQWATCH_HOST", "127.0.0.1")
        self.port = int(env.get("LIQWATCH_PORT", "8787"))
        self.poll_seconds = float(env.get("LIQWATCH_POLL_SECONDS", "20"))
        self.replay_file = env.get("LIQWATCH_REPLAY_FILE", "")  # default picked by source
        self.replay_speed = float(env.get("LIQWATCH_REPLAY_SPEED", "1.0"))
        # Engine tuning
        self.buffer_size = int(env.get("LIQWATCH_BUFFER", "5000"))
        self.bucket_seconds = int(env.get("LIQWATCH_BUCKET_SECONDS", "60"))
        self.cluster_min_events = int(env.get("LIQWATCH_CLUSTER_MIN_EVENTS", "5"))
        self.cluster_multiplier = float(env.get("LIQWATCH_CLUSTER_MULTIPLIER", "3.0"))

    @property
    def venue_info(self):
        return VENUES[self.venue]

    def effective_mode(self):
        """Resolve 'auto': live only when the venue has a live feed."""
        if self.mode in ("live", "replay"):
            if self.mode == "live" and not self.venue_info["live"]:
                return "replay"
            return self.mode
        return "live" if self.venue_info["live"] else "replay"
