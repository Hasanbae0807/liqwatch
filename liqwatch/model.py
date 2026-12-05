"""Normalization of Velocity Data API liquidation records.

The API returns Drift-style liquidation records where every numeric field is a
decimal string, already converted to human units by the API (quote = USDT,
6-decimal display; base amounts 9-decimal display). Fields that do not apply
to a given liquidationType are present but zeroed.

Health at liquidation uses the SDK-verified formula (Drift/Velocity
getHealth(), RESEARCH.md section 9b):

    health = clamp(0, 100, (1 - maintenanceMarginRequirement / totalCollateral) * 100)

Liquidation happens exactly at health = 0, i.e. totalCollateral <= MMR.
Accounts with totalCollateral == 0 (bankruptcies) have health 0 by definition.
"""

from dataclasses import dataclass, field, asdict


def _f(value, default=0.0):
    """Parse a decimal-string field to float, tolerating junk."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def health_pct(margin_requirement, total_collateral):
    """Verified health formula. Returns 0..100 (int, rounded like the SDK)."""
    mmr = _f(margin_requirement)
    tc = _f(total_collateral)
    if tc <= 0:
        return 0
    return int(round(min(100.0, max(0.0, (1.0 - mmr / tc) * 100.0))))


@dataclass
class LiquidationEvent:
    ts: int                      # unix seconds (display time in replay mode)
    orig_ts: int                 # timestamp from the source record
    liquidation_type: str
    market_index: int
    market_symbol: str           # e.g. "SOL-PERP" or "SOL (spot)"
    market_kind: str             # "perp" | "spot"
    user: str
    liquidator: str
    notional_usd: float          # size of the liquidation in quote (USDT)
    oracle_price: float
    base_amount: float           # signed for perp liquidations
    margin_requirement: float
    total_collateral: float
    health: int                  # 0..100 at liquidation time
    liquidator_fee: float
    insurance_fee: float
    bankrupt: bool
    tx_sig: str
    slot: int
    liquidation_id: str
    raw: dict = field(default_factory=dict, repr=False)

    @property
    def key(self):
        """Stable dedupe key across polls/pages."""
        return (self.tx_sig, self.liquidation_id)

    def to_dict(self):
        d = asdict(self)
        d.pop("raw", None)
        d["key"] = f"{self.tx_sig}:{self.liquidation_id}"
        return d


def _symbol(markets, kind, index):
    table = (markets or {}).get(kind, {})
    sym = table.get(str(index)) or table.get(index)
    if sym:
        return sym if kind == "perp" else f"{sym} (spot)"
    return f"{'PERP' if kind == 'perp' else 'SPOT'}-{index}"


def normalize_record(rec, markets):
    """Convert one raw API record (dict) into a LiquidationEvent."""
    lt = rec.get("liquidationType", "unknown")
    kind = "perp"
    market_index = 0
    notional = 0.0
    price = 0.0
    base = 0.0
    liq_fee = 0.0
    if_fee = 0.0

    if lt == "liquidatePerp":
        kind = "perp"
        market_index = int(rec.get("liquidatePerp_marketIndex", 0))
        notional = abs(_f(rec.get("liquidatePerp_quoteAssetAmount")))
        price = _f(rec.get("liquidatePerp_oraclePrice"))
        base = _f(rec.get("liquidatePerp_baseAssetAmount"))
        liq_fee = _f(rec.get("liquidatePerp_liquidatorFee"))
        if_fee = _f(rec.get("liquidatePerp_ifFee"))
    elif lt == "liquidateSpot":
        kind = "spot"
        market_index = int(rec.get("liquidateSpot_liabilityMarketIndex", 0))
        # Liability side defines the position size: transfer x price = quote value.
        notional = abs(_f(rec.get("liquidateSpot_liabilityTransfer")) *
                       _f(rec.get("liquidateSpot_liabilityPrice")))
        price = _f(rec.get("liquidateSpot_liabilityPrice"))
        base = _f(rec.get("liquidateSpot_liabilityTransfer"))
        if_fee = _f(rec.get("liquidateSpot_ifFee"))
    elif lt == "liquidateBorrowForPerpPnl":
        kind = "perp"
        market_index = int(rec.get("liquidateBorrowForPerpPnl_perpMarketIndex", 0))
        notional = abs(_f(rec.get("liquidateBorrowForPerpPnl_pnlTransfer")))
        price = _f(rec.get("liquidateBorrowForPerpPnl_marketOraclePrice"))
    elif lt == "liquidatePerpPnlForDeposit":
        kind = "perp"
        market_index = int(rec.get("liquidatePerpPnlForDeposit_perpMarketIndex", 0))
        notional = abs(_f(rec.get("liquidatePerpPnlForDeposit_pnlTransfer")))
        price = _f(rec.get("liquidatePerpPnlForDeposit_marketOraclePrice"))
    elif lt == "perpBankruptcy":
        kind = "perp"
        market_index = int(rec.get("perpBankruptcy_marketIndex", 0))
        notional = abs(_f(rec.get("perpBankruptcy_ifPayment"))) or abs(_f(rec.get("perpBankruptcy_pnl")))
    elif lt == "spotBankruptcy":
        kind = "spot"
        market_index = int(rec.get("spotBankruptcy_marketIndex", 0))
        notional = abs(_f(rec.get("spotBankruptcy_borrowAmount"))) or abs(_f(rec.get("spotBankruptcy_ifPayment")))
        if_fee = _f(rec.get("spotBankruptcy_ifPayment"))
    else:
        # Unknown future type: fall back to margin freed as a size proxy.
        notional = abs(_f(rec.get("marginFreed")))

    mmr = _f(rec.get("marginRequirement"))
    tc = _f(rec.get("totalCollateral"))
    return LiquidationEvent(
        ts=int(rec.get("ts", 0)),
        orig_ts=int(rec.get("ts", 0)),
        liquidation_type=lt,
        market_index=market_index,
        market_symbol=_symbol(markets, kind, market_index),
        market_kind=kind,
        user=rec.get("user", ""),
        liquidator=rec.get("liquidator", ""),
        notional_usd=round(notional, 6),
        oracle_price=price,
        base_amount=base,
        margin_requirement=mmr,
        total_collateral=tc,
        health=health_pct(mmr, tc),
        liquidator_fee=liq_fee,
        insurance_fee=if_fee,
        bankrupt=bool(rec.get("bankrupt", False)) or "ankruptcy" in lt,
        tx_sig=rec.get("txSig", ""),
        slot=int(rec.get("slot", 0)),
        liquidation_id=str(rec.get("liquidationId", "")),
        raw=rec,
    )
