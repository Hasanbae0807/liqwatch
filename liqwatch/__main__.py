"""LiqWatch entry point.

    python3 -m liqwatch [--mode live|replay|auto] [--venue velocity|drift]
                        [--port 8787] [--replay-file PATH] [--replay-speed N]

Env equivalents: LIQWATCH_MODE, LIQWATCH_VENUE, LIQWATCH_PORT,
LIQWATCH_REPLAY_FILE, LIQWATCH_REPLAY_SPEED, LIQWATCH_POLL_SECONDS.
"""

import argparse

from .config import Config
from .engine import RadarEngine
from .ingest import load_markets, make_source
from .server import serve


def main(argv=None):
    ap = argparse.ArgumentParser(prog="liqwatch", description="Read-only liquidation radar")
    ap.add_argument("--mode", choices=["live", "replay", "auto"])
    ap.add_argument("--venue", choices=["velocity", "drift"])
    ap.add_argument("--port", type=int)
    ap.add_argument("--replay-file")
    ap.add_argument("--replay-speed", type=float)
    args = ap.parse_args(argv)

    env = {}
    if args.mode:
        env["LIQWATCH_MODE"] = args.mode
    if args.venue:
        env["LIQWATCH_VENUE"] = args.venue
    if args.port:
        env["LIQWATCH_PORT"] = str(args.port)
    if args.replay_file:
        env["LIQWATCH_REPLAY_FILE"] = args.replay_file
    if args.replay_speed:
        env["LIQWATCH_REPLAY_SPEED"] = str(args.replay_speed)
    import os
    merged = dict(os.environ)
    merged.update(env)
    cfg = Config(merged)

    markets = load_markets()
    engine = RadarEngine(buffer_size=cfg.buffer_size,
                         bucket_seconds=cfg.bucket_seconds,
                         cluster_min_events=cfg.cluster_min_events,
                         cluster_multiplier=cfg.cluster_multiplier)
    source = make_source(cfg, markets)
    serve(cfg, engine, source)


if __name__ == "__main__":
    main()
