"""Kalshi trading API client."""
import asyncio
import base64
import hashlib
import hmac
import logging
import time
from dataclasses import dataclass
from typing import Optional
import httpx
from config import settings

log = logging.getLogger(__name__)


def _kalshi_signature(method: str, path: str, body: str = "") -> dict:
    """Generate HMAC-based auth headers for Kalshi API v2."""
    ts = str(int(time.time() * 1000))
    msg = ts + method.upper() + path + body
    try:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding
        from cryptography.hazmat.backends import default_backend
        pem = settings.kalshi_private_key_pem.encode()
        private_key = serialization.load_pem_private_key(pem, password=None, backend=default_backend())
        sig = private_key.sign(msg.encode(), padding.PKCS1v15(), hashes.SHA256())
        sig_b64 = base64.b64encode(sig).decode()
    except Exception as e:
        log.error("Kalshi signature error: %s", e)
        sig_b64 = ""
    return {
        "KALSHI-ACCESS-KEY": settings.kalshi_api_key_id,
        "KALSHI-ACCESS-TIMESTAMP": ts,
        "KALSHI-ACCESS-SIGNATURE": sig_b64,
    }


class KalshiClient:
    def __init__(self):
        self._http = httpx.AsyncClient(
            base_url=settings.kalshi_base_url,
            timeout=10.0,
            headers={"Content-Type": "application/json"},
        )

    def _auth_headers(self, method: str, path: str, body: str = "") -> dict:
        if not settings.kalshi_api_key_id:
            return {}
        return _kalshi_signature(method, path, body)

    async def get_markets(self, limit: int = 100) -> list[dict]:
        path = f"/markets?limit={limit}&status=open"
        headers = self._auth_headers("GET", path)
        try:
            resp = await self._http.get(path, headers=headers)
            resp.raise_for_status()
            return resp.json().get("markets", [])
        except Exception as e:
            log.error("Kalshi get_markets error: %s", e)
            return []

    async def get_market(self, ticker: str) -> Optional[dict]:
        path = f"/markets/{ticker}"
        headers = self._auth_headers("GET", path)
        try:
            resp = await self._http.get(path, headers=headers)
            resp.raise_for_status()
            return resp.json().get("market")
        except Exception as e:
            log.error("Kalshi get_market(%s) error: %s", ticker, e)
            return None

    async def get_orderbook(self, ticker: str) -> dict:
        path = f"/markets/{ticker}/orderbook"
        headers = self._auth_headers("GET", path)
        try:
            resp = await self._http.get(path, headers=headers)
            resp.raise_for_status()
            return resp.json().get("orderbook", {})
        except Exception as e:
            log.error("Kalshi orderbook(%s) error: %s", ticker, e)
            return {}

    async def get_best_bid_ask(self, ticker: str) -> tuple[float, float]:
        """Returns (best_yes_bid, best_yes_ask) in cents (0-100 scale), normalised to 0-1."""
        book = await self.get_orderbook(ticker)
        yes_bids = book.get("yes", [])
        yes_asks = book.get("no", [])  # Kalshi: no-side = opposite of yes ask
        best_bid = (yes_bids[0][0] / 100) if yes_bids else 0.0
        # best ask for YES = 1 - best_bid_for_NO
        no_bids = book.get("no", [])
        best_ask = (1 - no_bids[0][0] / 100) if no_bids else 1.0
        return best_bid, best_ask

    async def place_order(
        self,
        ticker: str,
        side: str,          # "yes" or "no"
        action: str,        # "buy" or "sell"
        contracts: int,
        price_cents: int,
        order_type: str = "limit",
    ) -> Optional[str]:
        if not settings.enable_trading:
            log.info("[PAPER] kalshi %s %s %s x%d @ %d¢", action, side, ticker, contracts, price_cents)
            return "paper-" + ticker[:8]
        path = "/portfolio/orders"
        import json
        payload = {
            "ticker": ticker,
            "side": side,
            "action": action,
            "count": contracts,
            "type": order_type,
        }
        if order_type == "limit":
            payload["yes_price"] = price_cents if side == "yes" else (100 - price_cents)
        body = json.dumps(payload)
        headers = self._auth_headers("POST", path, body)
        try:
            resp = await self._http.post(path, content=body, headers=headers)
            resp.raise_for_status()
            return resp.json().get("order", {}).get("order_id")
        except Exception as e:
            log.error("Kalshi place_order failed: %s", e)
            return None

    async def close(self):
        await self._http.aclose()
