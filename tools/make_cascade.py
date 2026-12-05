#!/usr/bin/env python3
"""Generate the synthetic cascade scenario for replay mode.

WHY SYNTHETIC: when this was written (1 Dec 2026) the live Velocity feed was
dominated by dust spot-bankruptcies from the venue's relaunch — real perp
cascades were not present in the rolling window. This file synthesizes a
SOL crash cascade in the EXACT Velocity Data API record schema (every field
present, unused fields zeroed, decimal-string formats mirrored) so the
radar's cluster detection and dashboard can be demoed end-to-end. It is
labeled `_synthetic: true` in the envelope and in the README — it must never
be presented as real market data.

Usage: python3 tools/make_cascade.py
Writes data/replay-cascade.json (records newest-first, like the real API).
"""

import json
import os
import random

random.seed(42)
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "data", "replay-cascade.json")
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
T0 = 1796000000  # scenario anchor (~30 Nov 2026)


def addr(n=44):
    return "".join(random.choice(B58) for _ in range(n))


def sig():
    return "".join(random.choice(B58) for _ in range(88))


def q6(x):   # quote amounts: 6 decimals
    return f"{x:.6f}"


def b9(x):   # base amounts: 9 decimals
    return f"{x:.9f}"


def base_record(ts, liq_type, user, liquidator, liq_id, slot):
    return {
        "ts": ts, "txSig": sig(), "txSigIndex": 0, "slot": slot,
        "liquidationType": liq_type, "user": user, "liquidator": liquidator,
        "marginRequirement": "0.000000", "totalCollateral": "0.000000",
        "marginFreed": "0.000000", "liquidationId": str(liq_id),
        "bankrupt": False, "canceledOrderIds": [],
        "liquidatePerp_marketIndex": 0, "liquidatePerp_oraclePrice": "0.000000",
        "liquidatePerp_baseAssetAmount": "0.000000000",
        "liquidatePerp_quoteAssetAmount": "0.000000",
        "liquidatePerp_lpShares": "0.000000000", "liquidatePerp_fillRecordId": "0",
        "liquidatePerp_userOrderId": "0", "liquidatePerp_liquidatorOrderId": "0",
        "liquidatePerp_liquidatorFee": "0.000000", "liquidatePerp_ifFee": "0.000000",
        "liquidateSpot_assetMarketIndex": 0, "liquidateSpot_assetPrice": "0.000000",
        "liquidateSpot_assetTransfer": "0.000000",
        "liquidateSpot_liabilityMarketIndex": 0,
        "liquidateSpot_liabilityPrice": "0.000000",
        "liquidateSpot_liabilityTransfer": "0.000000",
        "liquidateSpot_ifFee": "0.000000000",
        "liquidateBorrowForPerpPnl_perpMarketIndex": 0,
        "liquidateBorrowForPerpPnl_marketOraclePrice": "0.000000",
        "liquidateBorrowForPerpPnl_pnlTransfer": "0.000000",
        "liquidateBorrowForPerpPnl_liabilityMarketIndex": 0,
        "liquidateBorrowForPerpPnl_liabilityPrice": "0.000000",
        "liquidateBorrowForPerpPnl_liabilityTransfer": "0.000000",
        "liquidatePerpPnlForDeposit_perpMarketIndex": 0,
        "liquidatePerpPnlForDeposit_marketOraclePrice": "0.000000",
        "liquidatePerpPnlForDeposit_pnlTransfer": "0.000000",
        "liquidatePerpPnlForDeposit_assetMarketIndex": 0,
        "liquidatePerpPnlForDeposit_assetPrice": "0.000000",
        "liquidatePerpPnlForDeposit_assetTransfer": "0.000000",
        "perpBankruptcy_marketIndex": 0, "perpBankruptcy_pnl": "0.000000",
        "perpBankruptcy_ifPayment": "0.000000", "perpBankruptcy_clawbackUser": "",
        "perpBankruptcy_clawbackUserPayment": "0.000000",
        "perpBankruptcy_cumulativeFundingRateDelta": "0.000000000",
        "spotBankruptcy_marketIndex": 0, "spotBankruptcy_borrowAmount": "0.000000",
        "spotBankruptcy_ifPayment": "0.000000",
        "spotBankruptcy_cumulativeDepositInterestDelta": "0.0000000000",
    }


def margin_fields(rec, notional, bankrupt=False):
    """At liquidation health ~= 0: totalCollateral ~= marginRequirement."""
    if bankrupt:
        rec["marginRequirement"] = q6(notional * 1.4)
        rec["totalCollateral"] = "0.000000"
        rec["bankrupt"] = True
    else:
        mmr = notional * random.uniform(0.045, 0.06)
        rec["marginRequirement"] = q6(mmr)
        rec["totalCollateral"] = q6(mmr * random.uniform(1.0, 1.02))
        rec["marginFreed"] = q6(mmr * 0.9)


def perp_liq(ts, liq_id, slot, user, market_index, price, notional, keeper):
    rec = base_record(ts, "liquidatePerp", user, keeper, liq_id, slot)
    rec["liquidatePerp_marketIndex"] = market_index
    rec["liquidatePerp_oraclePrice"] = q6(price)
    rec["liquidatePerp_baseAssetAmount"] = b9(notional / price)
    rec["liquidatePerp_quoteAssetAmount"] = q6(notional)
    rec["liquidatePerp_liquidatorFee"] = q6(notional * 0.0025)
    rec["liquidatePerp_ifFee"] = q6(notional * 0.001)
    margin_fields(rec, notional)
    return rec


def main():
    keepers = [addr() for _ in range(3)]
    users = [addr() for _ in range(24)]
    records = []
    liq_id = 9000
    slot = 474000000

    def next_meta():
        nonlocal liq_id, slot
        liq_id += 1
        slot += random.randint(1, 4)
        return liq_id, slot

    # --- Phase 1: calm baseline (~25 min, small mixed liquidations)
    ts = T0
    prices = {0: 186.0, 1: 91200.0, 2: 3410.0, 3: 41.0, 4: 512.0}
    for _ in range(26):
        ts += random.randint(30, 90)
        i, s = next_meta()
        mi = random.choice([0, 0, 1, 2, 3])
        notional = random.uniform(150, 6000)
        records.append(perp_liq(ts, i, s, random.choice(users), mi,
                                prices[mi] * random.uniform(0.99, 1.01),
                                notional, random.choice(keepers)))
    for _ in range(4):  # a few spot liquidations
        ts += random.randint(40, 120)
        i, s = next_meta()
        rec = base_record(ts, "liquidateSpot", random.choice(users),
                          random.choice(keepers), i, s)
        liab = random.uniform(2, 30)
        rec["liquidateSpot_liabilityMarketIndex"] = 1
        rec["liquidateSpot_liabilityPrice"] = q6(prices[0])
        rec["liquidateSpot_liabilityTransfer"] = q6(liab)
        rec["liquidateSpot_assetMarketIndex"] = 0
        rec["liquidateSpot_assetPrice"] = "1.000000"
        rec["liquidateSpot_assetTransfer"] = q6(liab * prices[0])
        margin_fields(rec, liab * prices[0])
        records.append(rec)

    # --- Phase 2: SOL crash cascade (~3.5 min): price 186 -> 138
    crash_users = users[:9]  # same accounts hit repeatedly
    steps = 55
    for k in range(steps):
        ts += random.randint(2, 6)
        i, s = next_meta()
        price = 186.0 - (48.0 * (k / steps)) * random.uniform(0.92, 1.05)
        notional = random.uniform(4000, 30000) * (1 + 2.2 * (k / steps))
        records.append(perp_liq(ts, i, s, random.choice(crash_users), 0,
                                price, notional, random.choice(keepers)))
        if k % 9 == 4:  # bankruptcies sprinkled through the cascade
            i, s = next_meta()
            rec = base_record(ts + 1, "perpBankruptcy", random.choice(crash_users),
                              random.choice(keepers), i, s)
            rec["perpBankruptcy_marketIndex"] = 0
            pnl = random.uniform(8000, 90000)
            rec["perpBankruptcy_pnl"] = q6(-pnl)
            rec["perpBankruptcy_ifPayment"] = q6(pnl * 0.6)
            margin_fields(rec, pnl, bankrupt=True)
            records.append(rec)

    # --- Phase 3: tail (~10 min, contagion into ETH/BTC, fading)
    for _ in range(10):
        ts += random.randint(30, 80)
        i, s = next_meta()
        mi = random.choice([1, 2])
        notional = random.uniform(1000, 40000)
        records.append(perp_liq(ts, i, s, random.choice(users), mi,
                                prices[mi] * random.uniform(0.97, 1.0),
                                notional, random.choice(keepers)))

    records.sort(key=lambda r: r["ts"], reverse=True)  # API order: newest first
    total = 0.0
    for r in records:
        total += abs(float(r["liquidatePerp_quoteAssetAmount"])) or \
            abs(float(r["perpBankruptcy_ifPayment"]))
    envelope = {
        "_synthetic": True,
        "_scenario": "SOL-PERP crash cascade (calm baseline -> 55 liquidations "
                     "in ~3.5 min as SOL slides 186->138 -> ETH/BTC tail). "
                     "Synthetic data in the exact Velocity Data API schema; "
                     "NOT real market data.",
        "success": True,
        "stats": {"24h": {"count": str(len(records)), "amount": f"{total:.2f}"},
                  "30d": {"count": str(len(records)), "amount": f"{total:.2f}"}},
        "records": records,
    }
    with open(OUT, "w") as fh:
        json.dump(envelope, fh)
    print(f"wrote {len(records)} synthetic records -> {OUT}")


if __name__ == "__main__":
    main()
