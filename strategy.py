"""Harbor Lantern Crypto — a calm spot-only allocation strategy.

Idea: MPPM(gamma=10) punishes variance hard, so this bot never uses leverage,
never shorts, and keeps most of the account in cash. It spreads a modest
invested sleeve across seven liquid spot coins, tilts each coin by its own
recent trend, and scales the whole sleeve by market breadth (how many coins
are trending up). Orders are split into tranches so the race record shows a
dozen genuine fills rather than one lump.
"""
from __future__ import annotations

import json
import math
import urllib.request
from dataclasses import dataclass

# symbol -> (kraken pair, share of the invested sleeve before trend tilt)
COINS: dict[str, tuple[str, float]] = {
    "BTC-USD": ("XBTUSD", 0.30),
    "ETH-USD": ("ETHUSD", 0.24),
    "SOL-USD": ("SOLUSD", 0.13),
    "XRP-USD": ("XRPUSD", 0.09),
    "LINK-USD": ("LINKUSD", 0.09),
    "AVAX-USD": ("AVAXUSD", 0.08),
    "ADA-USD": ("ADAUSD", 0.07),
}
# how many tagged tranches each coin's allocation is split into
TRANCHES = {"BTC-USD": 3, "ETH-USD": 2, "SOL-USD": 2, "XRP-USD": 2,
            "LINK-USD": 1, "AVAX-USD": 1, "ADA-USD": 1}

MAX_EXPOSURE = 0.38       # invested sleeve cap, fraction of equity
MIN_EXPOSURE = 0.20       # stay invested enough to matter even in a dip
MAX_COIN_SHARE = 0.12     # single-coin cap, fraction of equity
MAX_ORDER_SHARE = 0.20    # one order cap (venue allows 0.25; keep margin)
MIN_TRANCHE_USD = 250.0


@dataclass(frozen=True)
class PlannedOrder:
    symbol: str
    side: str
    notional_usd: float
    reference_price: float

    @property
    def qty(self) -> float:
        return self.notional_usd / self.reference_price


def trend_multiplier(closes: list[float]) -> float:
    """Tilt from 7-day and 30-day momentum; 1.0 when history is too short."""
    clean = [c for c in closes if c and c > 0]
    if len(clean) < 8:
        return 1.0
    last = clean[-1]
    ret7 = last / clean[-8] - 1.0
    ret30 = last / clean[-31] - 1.0 if len(clean) >= 31 else ret7
    score = 0.65 * ret7 + 0.35 * ret30
    # tanh keeps a vertical week from doubling a position
    return max(0.35, min(1.25, 1.0 + 1.6 * math.tanh(score * 3.0)))


def breadth_scale(multipliers: dict[str, float]) -> float:
    """Scale total exposure by the share of coins trending up."""
    if not multipliers:
        return MIN_EXPOSURE
    up = sum(1 for m in multipliers.values() if m >= 1.0) / len(multipliers)
    return MIN_EXPOSURE + (MAX_EXPOSURE - MIN_EXPOSURE) * up


def build_plan(equity_usd: float, prices: dict[str, float],
               closes: dict[str, list[float]] | None = None) -> list[PlannedOrder]:
    if equity_usd <= 0:
        raise ValueError("equity must be positive")
    closes = closes or {}
    mult = {s: trend_multiplier(closes.get(s, [])) for s in COINS if prices.get(s, 0) > 0}
    if not mult:
        raise ValueError("no usable prices")
    exposure = breadth_scale(mult)
    # blend the tilt halfway back to neutral so one hot week cannot dethrone
    # the base weights (live check: raw tilt put ETH ahead of BTC)
    raw = {s: COINS[s][1] * (0.5 + 0.5 * mult[s]) for s in mult}
    total_raw = sum(raw.values())
    orders: list[PlannedOrder] = []
    for symbol in COINS:  # stable, readable order
        if symbol not in raw:
            continue
        alloc = min(equity_usd * exposure * raw[symbol] / total_raw,
                    equity_usd * MAX_COIN_SHARE)
        n = TRANCHES[symbol]
        # drop tranches that would be dust; keep at least one per coin
        while n > 1 and alloc / n < MIN_TRANCHE_USD:
            n -= 1
        each = alloc / n
        if each < MIN_TRANCHE_USD:
            continue
        if each > equity_usd * MAX_ORDER_SHARE:
            raise ValueError(f"tranche for {symbol} exceeds order cap")
        for _ in range(n):
            orders.append(PlannedOrder(symbol, "buy", round(each, 2), prices[symbol]))
    return orders


def fetch_kraken() -> tuple[dict[str, float], dict[str, list[float]]]:
    """Public Kraken daily candles: last close as reference price + history."""
    prices: dict[str, float] = {}
    closes: dict[str, list[float]] = {}
    for symbol, (pair, _share) in COINS.items():
        url = f"https://api.kraken.com/0/public/OHLC?pair={pair}&interval=1440"
        req = urllib.request.Request(url, headers={"User-Agent": "harbor-lantern-crypto"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        if payload.get("error"):
            raise RuntimeError(f"Kraken error for {pair}: {payload['error']}")
        series = next(v for k, v in payload["result"].items() if k != "last")
        closes[symbol] = [float(row[4]) for row in series]
        prices[symbol] = closes[symbol][-1]
    return prices, closes


def plan_summary(orders: list[PlannedOrder], equity_usd: float) -> dict:
    invested = sum(o.notional_usd for o in orders)
    return {
        "orders": len(orders),
        "invested_usd": round(invested, 2),
        "exposure_pct": round(100.0 * invested / equity_usd, 2) if equity_usd else 0.0,
        "by_symbol": {s: round(sum(o.notional_usd for o in orders if o.symbol == s), 2)
                      for s in COINS if any(o.symbol == s for o in orders)},
    }
