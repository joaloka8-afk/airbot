"""FastAPI entry point — starts the arbitrage engine as a background task."""
import asyncio
import logging
import os
from contextlib import asynccontextmanager
from decimal import Decimal
from datetime import datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from config import settings
from db.migrations import run_migrations
from db.database import AsyncSessionLocal
from db.models import BotState, PriceSnapshot
from sqlalchemy import select

from bot.polymarket import PolymarketClient
from bot.kalshi import KalshiClient
from bot.arbitrage import ArbitrageEngine
from bot.executor import TradeExecutor
from api.routes import router
from api.ws_manager import manager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s — %(message)s",
)
log = logging.getLogger(__name__)

# Global bot state
_poly: PolymarketClient | None = None
_kalshi: KalshiClient | None = None
_engine: ArbitrageEngine | None = None
_executor: TradeExecutor | None = None
_stop_event: asyncio.Event | None = None
_bot_task: asyncio.Task | None = None


async def start_bot_engine():
    global _poly, _kalshi, _engine, _executor, _stop_event, _bot_task
    if _bot_task and not _bot_task.done():
        return  # already running

    _poly = PolymarketClient()
    _kalshi = KalshiClient()
    _engine = ArbitrageEngine(_poly, _kalshi)
    _executor = TradeExecutor(_poly, _kalshi)
    _stop_event = asyncio.Event()

    @_engine.on_price
    async def handle_price(price_data: dict):
        # Persist snapshot
        async with AsyncSessionLocal() as db:
            snap = PriceSnapshot(
                market_slug=price_data["slug"],
                poly_yes=Decimal(str(round(price_data["poly_yes"], 4))),
                poly_no=Decimal(str(round(1 - price_data["poly_yes"], 4))),
                kalshi_yes=Decimal(str(round(price_data["kalshi_yes"], 4))),
                kalshi_no=Decimal(str(round(1 - price_data["kalshi_yes"], 4))),
                spread=Decimal(str(round(max(
                    price_data["spread_poly_buy"],
                    price_data["spread_kalshi_buy"]
                ), 4))),
            )
            db.add(snap)
            await db.commit()
        # Broadcast to dashboard
        await manager.broadcast("price", {
            **price_data,
            "ts": int(datetime.utcnow().timestamp()),
        })

    @_engine.on_opportunity
    async def handle_opportunity(opp):
        await manager.broadcast("opportunity", {
            "slug": opp.pair.slug,
            "buy_on": opp.buy_on,
            "sell_on": opp.sell_on,
            "spread": opp.spread,
            "expected_profit": opp.expected_profit,
        })
        trade = await _executor.execute(opp)
        if trade:
            await manager.broadcast("trade", {
                "id": trade.id,
                "slug": trade.market_slug,
                "spread": float(trade.spread),
                "expected_profit": float(trade.expected_profit),
                "status": trade.status,
            })

    _bot_task = asyncio.create_task(_engine.run(_stop_event))
    log.info("Bot engine started")


async def stop_bot_engine():
    global _stop_event, _bot_task, _poly, _kalshi
    if _stop_event:
        _stop_event.set()
    if _bot_task:
        await asyncio.wait_for(_bot_task, timeout=5)
    if _poly:
        await _poly.close()
    if _kalshi:
        await _kalshi.close()
    log.info("Bot engine stopped")


async def _init_db():
    """Run migrations + seed in the background so startup never blocks the healthcheck."""
    try:
        await run_migrations()
        async with AsyncSessionLocal() as db:
            result = await db.execute(select(BotState).limit(1))
            if not result.scalar_one_or_none():
                db.add(BotState(
                    starting_balance=Decimal(str(settings.starting_balance)),
                    current_balance=Decimal(str(settings.starting_balance)),
                ))
                await db.commit()
        log.info("DB ready")
    except Exception as exc:
        log.error("DB init failed (no DATABASE_URL yet?): %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("Starting up")
    asyncio.create_task(_init_db())  # non-blocking — healthcheck passes immediately

    yield  # app runs here

    await stop_bot_engine()
    log.info("Shutdown complete")


app = FastAPI(title="Airbot", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)

# Serve the built React frontend (production)
frontend_dist = os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")
if os.path.isdir(frontend_dist):
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="static")
