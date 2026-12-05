"""LiqWatch radar engine.

Keeps a ring buffer of normalized liquidation events and computes:
  - global + per-market aggregates (count, notional, unique users, bankruptcies)
  - time-bucket series (fixed-width buckets, e.g. 60s)
  - cluster / surge detection: a bucket is a cluster when it holds at least
    `cluster_min_events` events AND its notional is at least
    `cluster_multiplier` x the baseline (median notional of all other
    non-empty buckets). This catches both dust-account bankruptcy storms
    (huge count, tiny size) via a count-surge variant and real cascades
    (huge notional) via the notional rule.

Pure stdlib, thread-safe (one lock), no I/O — fully unit-testable.
"""

import statistics
import threading
from collections import deque


class RadarEngine:
    def __init__(self, buffer_size=5000, bucket_seconds=60,
                 cluster_min_events=5, cluster_multiplier=3.0):
        self.bucket_seconds = bucket_seconds
        self.cluster_min_events = cluster_min_events
        self.cluster_multiplier = cluster_multiplier
        self._events = deque(maxlen=buffer_size)
        self._seen = set()
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ ingest
    def add_event(self, ev):
        """Add an event; returns False when it is a duplicate."""
        with self._lock:
            if ev.key in self._seen:
                return False
            self._seen.add(ev.key)
            self._events.append(ev)
            return True

    def __len__(self):
        with self._lock:
            return len(self._events)

    # ------------------------------------------------------------------ queries
    def latest(self, limit=100):
        with self._lock:
            evs = list(self._events)
        evs.sort(key=lambda e: e.ts, reverse=True)
        return evs[:limit]

    def _bucketize(self, evs):
        buckets = {}
        for e in evs:
            b = (e.ts // self.bucket_seconds) * self.bucket_seconds
            slot = buckets.setdefault(b, {"bucket_ts": b, "count": 0,
                                          "notional_usd": 0.0, "bankruptcies": 0,
                                          "markets": {}})
            slot["count"] += 1
            slot["notional_usd"] += e.notional_usd
            if e.bankrupt:
                slot["bankruptcies"] += 1
            m = slot["markets"].setdefault(e.market_symbol, {"count": 0, "notional_usd": 0.0})
            m["count"] += 1
            m["notional_usd"] += e.notional_usd
        return buckets

    def detect_clusters(self, evs=None):
        """Return cluster dicts (newest first) for the given or buffered events."""
        with self._lock:
            evs = list(self._events) if evs is None else list(evs)
        if not evs:
            return []
        buckets = self._bucketize(evs)
        notionals = [b["notional_usd"] for b in buckets.values()]
        counts = [b["count"] for b in buckets.values()]
        clusters = []
        for b in buckets.values():
            if b["count"] < self.cluster_min_events:
                continue
            others_n = [x for x in notionals if x is not b["notional_usd"]]
            others_c = [x for x in counts if x is not b["count"]]
            base_n = statistics.median(others_n) if others_n else 0.0
            base_c = statistics.median(others_c) if others_c else 0.0
            notional_surge = b["notional_usd"] >= self.cluster_multiplier * max(base_n, 1e-9) \
                and b["notional_usd"] > 0
            count_surge = base_c > 0 and b["count"] >= self.cluster_multiplier * base_c
            if notional_surge or count_surge:
                top_market = max(b["markets"].items(), key=lambda kv: kv[1]["notional_usd"])
                clusters.append({
                    "bucket_ts": b["bucket_ts"],
                    "count": b["count"],
                    "notional_usd": round(b["notional_usd"], 2),
                    "bankruptcies": b["bankruptcies"],
                    "baseline_notional_usd": round(base_n, 2),
                    "surge_x": round(b["notional_usd"] / base_n, 1) if base_n > 0 else None,
                    "top_market": top_market[0],
                    "kind": "notional_surge" if notional_surge else "count_surge",
                })
        clusters.sort(key=lambda c: c["bucket_ts"], reverse=True)
        return clusters

    def stats(self):
        with self._lock:
            evs = list(self._events)
        markets = {}
        users = set()
        total_notional = 0.0
        bankruptcies = 0
        largest = None
        for e in evs:
            total_notional += e.notional_usd
            users.add(e.user)
            if e.bankrupt:
                bankruptcies += 1
            if largest is None or e.notional_usd > largest.notional_usd:
                largest = e
            m = markets.setdefault(e.market_symbol, {
                "market": e.market_symbol, "kind": e.market_kind, "count": 0,
                "notional_usd": 0.0, "bankruptcies": 0, "users": set(),
                "last_ts": 0})
            m["count"] += 1
            m["notional_usd"] += e.notional_usd
            m["users"].add(e.user)
            if e.bankrupt:
                m["bankruptcies"] += 1
            m["last_ts"] = max(m["last_ts"], e.ts)
        market_rows = []
        for m in markets.values():
            row = dict(m)
            row["unique_users"] = len(row.pop("users"))
            row["notional_usd"] = round(row["notional_usd"], 2)
            market_rows.append(row)
        market_rows.sort(key=lambda r: r["notional_usd"], reverse=True)
        if evs:
            span_h = max((max(e.ts for e in evs) - min(e.ts for e in evs)) / 3600.0, 0.0)
        else:
            span_h = 0.0
        return {
            "events_tracked": len(evs),
            "total_notional_usd": round(total_notional, 2),
            "unique_users_liquidated": len(users),
            "bankruptcies": bankruptcies,
            "span_hours": round(span_h, 2),
            "largest_liquidation": largest.to_dict() if largest else None,
            "markets": market_rows,
            "clusters": self.detect_clusters(evs),
        }
