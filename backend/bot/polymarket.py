"""Polymarket CLOB client — price feeds and order execution."""
import asyncio
import logging
from dataclasses import dataclass
from typing import Optional
import httpx
from config import settings

log = logging.getLogger(__name__)


@dataclass
class MarketPrice:
    market_id: str
    yes_price: float
    no_price: float
    yes_token_id: str
    no_token_id: str


class PolymarketClient:
    def __init__(self):
        self._http = httpx.AsyncClient(
            base_url=settings.poly_host,
            timeout=10.0,
            headers={"User-Agent": "airbot/1.0"},
        )
        self._authed = False

    async def _ensure_auth(self):
        """Lazy-init the CLOB auth client (requires private key)."""
        if self._authed or not settings.poly_private_key:
            return
        try:
            from py_clob_client.client import ClobClient
            from py_clob_client.clob_types import ApiCreds
            creds = ApiCreds(
                api_key=settings.poly_api_key,
                api_secret=settings.poly_api_secret,
                api_passphrase=settings.poly_api_passphrase,
            )
            self._clob = ClobClient(
                host=settings.poly_host,
                chain_id=137,
                private_key=settings.poly_private_key,
                creds=creds,
            )
            self._authed = True
        except Exception as e:
            log.error("Polymarket auth failed: %s", e)

    async def get_markets(self, limit: int = 100) -> list[dict]:
        """Fetch active binary markets from the Gamma API."""
        try:
            resp = await self._http.get(
                "https://gamma-api.polymarket.com/markets",
                params={"limit": limit, "active": "true", "closed": "false"},
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            log.error("Polymarket get_markets error: %s", e)
            return []

    async def get_price(self, token_id: str) -> Optional[float]:
        """Get mid-price for a YES/NO token."""
        try:
            resp = await self._http.get(
                f"/midpoint",
                params={"token_id": token_id},
            )
            resp.raise_for_status()
            data = resp.json()
            return float(data.get("mid", 0))
        except Exception as e:
            log.error("Polymarket get_price error for %s: %s", token_id, e)
            return None

    async def get_orderbook(self, token_id: str) -> dict:
        try:
            resp = await self._http.get("/book", params={"token_id": token_id})
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            log.error("Polymarket orderbook error: %s", e)
            return {}

    async def get_best_bid_ask(self, token_id: str) -> tuple[float, float]:
        """Returns (best_bid, best_ask) for a token."""
        book = await self.get_orderbook(token_id)
        bids = book.get("bids", [])
        asks = book.get("asks", [])
        best_bid = float(bids[0]["price"]) if bids else 0.0
        best_ask = float(asks[0]["price"]) if asks else 1.0
        return best_bid, best_ask

    async def market_buy(self, token_id: str, amount_usdc: float) -> Optional[str]:
        """Place a market buy order. Returns order ID or None on failure."""
        await self._ensure_auth()
        if not self._authed or not settings.enable_trading:
            log.info("[PAPER] poly market_buy %s $%.2f", token_id, amount_usdc)
            return "paper-" + token_id[:8]
        try:
            from py_clob_client.clob_types import MarketOrderArgs, OrderType
            order_args = MarketOrderArgs(token_id=token_id, amount=amount_usdc)
            resp = self._clob.create_and_post_order(order_args)
            return resp.get("orderID")
        except Exception as e:
            log.error("Polymarket market_buy failed: %s", e)
            return None

    async def close(self):
        await self._http.aclose()
