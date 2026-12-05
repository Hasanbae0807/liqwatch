import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from liqwatch.model import health_pct, normalize_record  # noqa: E402

MARKETS = {"perp": {"0": "SOL-PERP", "1": "BTC-PERP", "2": "ETH-PERP"},
           "spot": {"0": "USDT", "1": "SOL", "2": "wBTC"}}
DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


def rec(liq_type, **over):
    """Minimal complete record in the API schema (unused fields zeroed)."""
    r = {
        "ts": 1796000000, "txSig": "sigABC", "txSigIndex": 0, "slot": 123,
        "liquidationType": liq_type, "user": "user1", "liquidator": "keeper1",
        "marginRequirement": "250.000000", "totalCollateral": "500.000000",
        "marginFreed": "0.000000", "liquidationId": "1", "bankrupt": False,
        "canceledOrderIds": [],
        "liquidatePerp_marketIndex": 0, "liquidatePerp_oraclePrice": "0.000000",
        "liquidatePerp_baseAssetAmount": "0.000000000",
        "liquidatePerp_quoteAssetAmount": "0.000000",
        "liquidatePerp_liquidatorFee": "0.000000", "liquidatePerp_ifFee": "0.000000",
        "liquidateSpot_liabilityMarketIndex": 0,
        "liquidateSpot_liabilityPrice": "0.000000",
        "liquidateSpot_liabilityTransfer": "0.000000",
        "liquidateSpot_ifFee": "0.000000000",
        "spotBankruptcy_marketIndex": 0, "spotBankruptcy_borrowAmount": "0.000000",
        "spotBankruptcy_ifPayment": "0.000000",
        "perpBankruptcy_marketIndex": 0, "perpBankruptcy_pnl": "0.000000",
        "perpBankruptcy_ifPayment": "0.000000",
    }
    r.update(over)
    return r


class HealthFormulaTest(unittest.TestCase):
    def test_sdk_verified_example(self):
        # RESEARCH 9b verified example: health 50 when MMR is half of collateral.
        self.assertEqual(health_pct(250, 500), 50)

    def test_liquidation_point_is_zero(self):
        self.assertEqual(health_pct(500, 500), 0)

    def test_clamps(self):
        self.assertEqual(health_pct(600, 500), 0)     # undercollateralized
        self.assertEqual(health_pct(0, 500), 100)     # no requirement
        self.assertEqual(health_pct(10, 0), 0)        # bankrupt: no collateral


class NormalizeTest(unittest.TestCase):
    def test_perp(self):
        ev = normalize_record(rec(
            "liquidatePerp",
            liquidatePerp_marketIndex=0,
            liquidatePerp_oraclePrice="186.500000",
            liquidatePerp_baseAssetAmount="-10.000000000",
            liquidatePerp_quoteAssetAmount="1865.000000",
            liquidatePerp_liquidatorFee="4.662500",
            liquidatePerp_ifFee="1.865000"), MARKETS)
        self.assertEqual(ev.market_symbol, "SOL-PERP")
        self.assertEqual(ev.market_kind, "perp")
        self.assertAlmostEqual(ev.notional_usd, 1865.0)
        self.assertAlmostEqual(ev.oracle_price, 186.5)
        self.assertEqual(ev.health, 50)  # from default margin fields 250/500
        self.assertFalse(ev.bankrupt)

    def test_spot_notional_is_liability_value(self):
        ev = normalize_record(rec(
            "liquidateSpot",
            liquidateSpot_liabilityMarketIndex=1,
            liquidateSpot_liabilityPrice="186.500000",
            liquidateSpot_liabilityTransfer="3.000000"), MARKETS)
        self.assertEqual(ev.market_symbol, "SOL (spot)")
        self.assertAlmostEqual(ev.notional_usd, 559.5)

    def test_spot_bankruptcy(self):
        ev = normalize_record(rec(
            "spotBankruptcy", totalCollateral="0.000000",
            spotBankruptcy_marketIndex=0,
            spotBankruptcy_borrowAmount="0.160001",
            spotBankruptcy_ifPayment="0.160001"), MARKETS)
        self.assertTrue(ev.bankrupt)
        self.assertEqual(ev.health, 0)
        self.assertAlmostEqual(ev.notional_usd, 0.160001)
        self.assertEqual(ev.market_symbol, "USDT (spot)")

    def test_dedupe_key(self):
        a = normalize_record(rec("liquidatePerp", txSig="X", liquidationId="7"), MARKETS)
        b = normalize_record(rec("liquidatePerp", txSig="X", liquidationId="7"), MARKETS)
        self.assertEqual(a.key, b.key)

    def test_real_recorded_record(self):
        with open(os.path.join(DATA, "replay-live.json")) as fh:
            payload = json.load(fh)
        ev = normalize_record(payload["records"][0], MARKETS)
        self.assertEqual(ev.liquidation_type, payload["records"][0]["liquidationType"])
        self.assertGreaterEqual(ev.notional_usd, 0)


if __name__ == "__main__":
    unittest.main()
