"""
Arbitrage engine.

A matched pair is a Polymarket market + Kalshi market on the same binary event.
We look for: poly_YES_ask < kalshi_YES_bid  (buy cheap on Poly, sell expensive on Kalshi)
         or: kalshi_YES_ask < poly_YES_bid  (buy cheap on Kalshi, sell expensive on Poly)

The spread must exceed min_spread (3 cents by default) to be worth the gas + fees.
"""
import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from config import settings
from .polymarket import PolymarketClient
from .kalshi import KalshiClient

log = logging.getLogger(__name__)


@dataclass
class MarketPair:
    slug: str
    question: str
    poly_market_id: str
    poly_yes_token: str
    poly_no_token: str
    kalshi_ticker: str


@dataclass
class ArbitrageOpportunity:
    pair: MarketPair
    buy_on: str          # "poly" | "kalshi"
    sell_on: str         # "poly" | "kalshi"
    buy_price: float
    sell_price: float
    spread: float
    trade_size_usd: float
    expected_profit: float
    detected_at: datetime = field(default_factory=datetime.utcnow)


# Hard-coded seed pairs — you'll expand these via the dashboard later.
# Each entry maps a Polymarket market to its Kalshi equivalent.
SEED_PAIRS: list[dict] = [
    {
        "slug": "will-fed-cut-rates-may-2025",
        "question": "Will the Fed cut rates at the May 2025 FOMC meeting?",
        "poly_market_id": "",          # fill after fetching from Polymarket
        "poly_yes_token": "",
        "poly_no_token": "",
        "kalshi_ticker": "FED-25MAY-CUT",
    },
    {
        "slug": "btc-100k-eoy-2025",
        "question": "Will Bitcoin reach $100k by end of 2025?",
        "poly_market_id": "",
        "poly_yes_token": "",
        "poly_no_token": "",
        "kalshi_ticker": "BTC-100K-2025",
    },
]


class ArbitrageEngine:
    def __init__(self, poly: PolymarketClient, kalshi: KalshiClient):
        self.poly = poly
        self.kalshi = kalshi
        self.pairs: list[MarketPair] = [
            MarketPair(**{k: v for k, v in p.items()}) for p in SEED_PAIRS
        ]
        self._opportunity_callbacks: list = []
        self._price_callbacks: list = []

    def on_opportunity(self, fn):
        self._opportunity_callbacks.append(fn)
        return fn

    def on_price(self, fn):
        self._price_callbacks.append(fn)
        return fn

    async def _notify(self, callbacks, *args):
        for fn in callbacks:
            try:
                await fn(*args)
            except Exception as e:
                log.error("Callback error: %s", e)

    async def scan_pair(self, pair: MarketPair) -> Optional[ArbitrageOpportunity]:
        if not pair.poly_yes_token or not pair.kalshi_ticker:
            return None

        poly_bid, poly_ask = await self.poly.get_best_bid_ask(pair.poly_yes_token)
        kalshi_bid, kalshi_ask = await self.kalshi.get_best_bid_ask(pair.kalshi_ticker)

        # Broadcast price snapshot
        await self._notify(self._price_callbacks, {
            "slug": pair.slug,
            "poly_yes": poly_bid,
            "kalshi_yes": kalshi_bid,
            "spread_poly_buy": kalshi_bid - poly_ask,
            "spread_kalshi_buy": poly_bid - kalshi_ask,
        })

        opp = None

        # Can we buy YES on Poly and sell YES on Kalshi?
        spread1 = kalshi_bid - poly_ask
        if spread1 >= settings.min_spread:
            size = min(settings.max_trade_size, 10.0)
            opp = ArbitrageOpportunity(
                pair=pair,
                buy_on="poly",
                sell_on="kalshi",
                buy_price=poly_ask,
                sell_price=kalshi_bid,
                spread=spread1,
                trade_size_usd=size,
                expected_profit=size * spread1,
            )

        # Can we buy YES on Kalshi and sell YES on Poly?
        spread2 = poly_bid - kalshi_ask
        if spread2 >= settings.min_spread and (opp is None or spread2 > opp.spread):
            size = min(settings.max_trade_size, 10.0)
            opp = ArbitrageOpportunity(
                pair=pair,
                buy_on="kalshi",
                sell_on="poly",
                buy_price=kalshi_ask,
                sell_price=poly_bid,
                spread=spread2,
                trade_size_usd=size,
                expected_profit=size * spread2,
            )

        if opp:
            log.info(
                "ARB FOUND %s: buy %s @ %.3f sell %s @ %.3f spread=%.3f profit=$%.3f",
                pair.slug, opp.buy_on, opp.buy_price, opp.sell_on, opp.sell_price,
                opp.spread, opp.expected_profit,
            )
            await self._notify(self._opportunity_callbacks, opp)

        return opp

    async def run(self, stop_event: asyncio.Event):
        log.info("Arbitrage engine started — %d pairs, poll=%.1fs", len(self.pairs), settings.poll_interval)
        while not stop_event.is_set():
            tasks = [self.scan_pair(p) for p in self.pairs]
            await asyncio.gather(*tasks, return_exceptions=True)
            await asyncio.sleep(settings.poll_interval)
        log.info("Arbitrage engine stopped")
