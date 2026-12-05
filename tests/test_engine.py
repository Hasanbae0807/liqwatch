import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from liqwatch.engine import RadarEngine  # noqa: E402
from liqwatch.model import normalize_record  # noqa: E402
from test_model import MARKETS, rec  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


def perp_event(ts, liq_id, notional, market=0, user="user1"):
    return normalize_record(rec(
        "liquidatePerp", ts=ts, liquidationId=str(liq_id), txSig=f"sig{liq_id}",
        user=user, liquidatePerp_marketIndex=market,
        liquidatePerp_oraclePrice="100.000000",
        liquidatePerp_baseAssetAmount="1.000000000",
        liquidatePerp_quoteAssetAmount=f"{notional:.6f}"), MARKETS)


class EngineTest(unittest.TestCase):
    def test_dedupe(self):
        eng = RadarEngine()
        ev = perp_event(1000, 1, 500)
        self.assertTrue(eng.add_event(ev))
        self.assertFalse(eng.add_event(ev))
        self.assertEqual(len(eng), 1)

    def test_aggregation(self):
        eng = RadarEngine()
        eng.add_event(perp_event(1000, 1, 500, market=0, user="alice"))
        eng.add_event(perp_event(1010, 2, 1500, market=0, user="bob"))
        eng.add_event(perp_event(1020, 3, 2000, market=1, user="alice"))
        st = eng.stats()
        self.assertEqual(st["events_tracked"], 3)
        self.assertAlmostEqual(st["total_notional_usd"], 4000.0)
        self.assertEqual(st["unique_users_liquidated"], 2)
        by_market = {m["market"]: m for m in st["markets"]}
        self.assertEqual(by_market["SOL-PERP"]["count"], 2)
        self.assertAlmostEqual(by_market["SOL-PERP"]["notional_usd"], 2000.0)
        self.assertEqual(by_market["BTC-PERP"]["count"], 1)
        self.assertEqual(st["largest_liquidation"]["notional_usd"], 2000.0)

    def test_no_cluster_on_calm_data(self):
        eng = RadarEngine()
        # One small liquidation every ~50s: no bucket reaches min events.
        for i in range(30):
            eng.add_event(perp_event(1000 + i * 50, 100 + i, 300))
        self.assertEqual(eng.detect_clusters(), [])

    def test_cluster_on_synthetic_cascade(self):
        with open(os.path.join(DATA, "replay-cascade.json")) as fh:
            payload = json.load(fh)
        eng = RadarEngine()
        for r in payload["records"]:
            eng.add_event(normalize_record(r, MARKETS))
        clusters = eng.detect_clusters()
        self.assertTrue(clusters, "cascade scenario must produce clusters")
        self.assertEqual(clusters[0]["top_market"], "SOL-PERP")
        self.assertGreaterEqual(clusters[0]["count"], 5)

    def test_real_recorded_data_loads(self):
        with open(os.path.join(DATA, "replay-live.json")) as fh:
            payload = json.load(fh)
        eng = RadarEngine()
        added = sum(1 for r in payload["records"] if eng.add_event(normalize_record(r, MARKETS)))
        st = eng.stats()
        self.assertEqual(st["events_tracked"], added)
        self.assertGreater(added, 50)
        self.assertGreater(st["bankruptcies"], 0)


if __name__ == "__main__":
    unittest.main()
