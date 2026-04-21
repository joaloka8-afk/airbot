from datetime import datetime, timedelta
from decimal import Decimal
import logging
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func

from db.database import get_db
from db.models import Trade, PriceSnapshot, BotState
from .ws_manager import manager

log = logging.getLogger(__name__)
router = APIRouter()


# ─── Healthcheck (no DB dependency — Railway requires HTTP 200) ───────────────

@router.get("/health")
async def health():
    return {"ok": True}


# ─── WebSocket ────────────────────────────────────────────────────────────────

@router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await manager.connect(ws)
    try:
        while True:
            await ws.receive_text()   # keep connection alive; ignore inbound pings
    except WebSocketDisconnect:
        manager.disconnect(ws)


# ─── Bot state ────────────────────────────────────────────────────────────────

@router.get("/api/state")
async def get_state(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(BotState).limit(1))
    state = result.scalar_one_or_none()
    if not state:
        return {"running": False, "starting_balance": 200, "current_balance": 200,
                "total_trades": 0, "winning_trades": 0, "total_profit": 0}
    return {
        "running": state.running,
        "starting_balance": float(state.starting_balance),
        "current_balance": float(state.current_balance),
        "total_trades": state.total_trades,
        "winning_trades": state.winning_trades,
        "total_profit": float(state.total_profit),
        "win_rate": round(state.winning_trades / state.total_trades * 100, 1) if state.total_trades else 0,
    }


@router.post("/api/bot/start")
async def start_bot(db: AsyncSession = Depends(get_db)):
    from main import start_bot_engine
    await start_bot_engine()
    result = await db.execute(select(BotState).limit(1))
    state = result.scalar_one_or_none()
    if state:
        state.running = True
        await db.commit()
    return {"status": "started"}


@router.post("/api/bot/stop")
async def stop_bot(db: AsyncSession = Depends(get_db)):
    from main import stop_bot_engine
    await stop_bot_engine()
    result = await db.execute(select(BotState).limit(1))
    state = result.scalar_one_or_none()
    if state:
        state.running = False
        await db.commit()
    return {"status": "stopped"}


# ─── Trades ───────────────────────────────────────────────────────────────────

@router.get("/api/trades")
async def list_trades(limit: int = 50, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Trade).order_by(desc(Trade.created_at)).limit(limit)
    )
    trades = result.scalars().all()
    return [_trade_dict(t) for t in trades]


@router.get("/api/trades/active")
async def active_trades(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Trade).where(Trade.status == "open").order_by(desc(Trade.created_at))
    )
    return [_trade_dict(t) for t in result.scalars().all()]


# ─── Price history (chart data) ───────────────────────────────────────────────

@router.get("/api/prices/{slug}")
async def price_history(slug: str, minutes: int = 60, db: AsyncSession = Depends(get_db)):
    since = datetime.utcnow() - timedelta(minutes=minutes)
    result = await db.execute(
        select(PriceSnapshot)
        .where(PriceSnapshot.market_slug == slug, PriceSnapshot.ts >= since)
        .order_by(PriceSnapshot.ts)
    )
    rows = result.scalars().all()
    return [
        {
            "time": int(r.ts.timestamp()),
            "poly_yes": float(r.poly_yes),
            "kalshi_yes": float(r.kalshi_yes),
            "spread": float(r.spread),
        }
        for r in rows
    ]


@router.get("/api/prices/slugs")
async def available_slugs(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(PriceSnapshot.market_slug).distinct()
    )
    return [r[0] for r in result.all()]


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _trade_dict(t: Trade) -> dict:
    return {
        "id": t.id,
        "created_at": t.created_at.isoformat() if t.created_at else None,
        "market_slug": t.market_slug,
        "market_question": t.market_question,
        "buy_on": "poly" if t.poly_price < t.kalshi_price else "kalshi",
        "spread": float(t.spread),
        "expected_profit": float(t.expected_profit),
        "actual_profit": float(t.actual_profit) if t.actual_profit else None,
        "status": t.status,
        "poly_price": float(t.poly_price),
        "kalshi_price": float(t.kalshi_price),
    }
