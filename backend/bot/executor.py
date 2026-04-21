"""Execute arbitrage trades and persist them to the database."""
import logging
from datetime import datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from db.database import AsyncSessionLocal
from db.models import Trade, BotState
from .arbitrage import ArbitrageOpportunity
from .polymarket import PolymarketClient
from .kalshi import KalshiClient
from config import settings

log = logging.getLogger(__name__)


class TradeExecutor:
    def __init__(self, poly: PolymarketClient, kalshi: KalshiClient):
        self.poly = poly
        self.kalshi = kalshi
        self._trade_callbacks: list = []

    def on_trade(self, fn):
        self._trade_callbacks.append(fn)
        return fn

    async def _notify(self, trade: Trade):
        for fn in self._trade_callbacks:
            try:
                await fn(trade)
            except Exception as e:
                log.error("Trade callback error: %s", e)

    async def execute(self, opp: ArbitrageOpportunity) -> Trade | None:
        async with AsyncSessionLocal() as db:
            # Check we have enough balance
            state = await self._get_state(db)
            if float(state.current_balance) < opp.trade_size_usd * 2:
                log.warning("Insufficient balance for trade — skipping")
                return None

            poly_order_id = None
            kalshi_order_id = None
            contracts = max(1, int(opp.trade_size_usd))  # 1 contract ≈ $1

            if opp.buy_on == "poly":
                poly_order_id = await self.poly.market_buy(
                    opp.pair.poly_yes_token, opp.trade_size_usd
                )
                price_cents = int(opp.sell_price * 100)
                kalshi_order_id = await self.kalshi.place_order(
                    ticker=opp.pair.kalshi_ticker,
                    side="yes",
                    action="sell",
                    contracts=contracts,
                    price_cents=price_cents,
                )
            else:
                price_cents = int(opp.buy_price * 100)
                kalshi_order_id = await self.kalshi.place_order(
                    ticker=opp.pair.kalshi_ticker,
                    side="yes",
                    action="buy",
                    contracts=contracts,
                    price_cents=price_cents,
                )
                poly_order_id = await self.poly.market_buy(
                    opp.pair.poly_yes_token, opp.trade_size_usd
                )

            trade = Trade(
                market_slug=opp.pair.slug,
                market_question=opp.pair.question,
                poly_market_id=opp.pair.poly_market_id,
                poly_side="YES",
                poly_price=Decimal(str(round(opp.buy_price if opp.buy_on == "poly" else opp.sell_price, 4))),
                poly_shares=Decimal(str(contracts)),
                poly_cost=Decimal(str(round(opp.trade_size_usd, 4))),
                poly_order_id=poly_order_id,
                kalshi_market_id=opp.pair.kalshi_ticker,
                kalshi_side="yes",
                kalshi_price=Decimal(str(round(opp.sell_price if opp.buy_on == "poly" else opp.buy_price, 4))),
                kalshi_contracts=Decimal(str(contracts)),
                kalshi_cost=Decimal(str(round(opp.trade_size_usd, 4))),
                kalshi_order_id=kalshi_order_id,
                spread=Decimal(str(round(opp.spread, 4))),
                expected_profit=Decimal(str(round(opp.expected_profit, 4))),
                status="open",
            )
            db.add(trade)

            # Deduct reserved capital
            state.current_balance -= Decimal(str(opp.trade_size_usd * 2))
            state.total_trades += 1

            await db.commit()
            await db.refresh(trade)
            log.info("Trade #%d placed — expected profit $%.3f", trade.id, opp.expected_profit)
            await self._notify(trade)
            return trade

    async def _get_state(self, db: AsyncSession) -> BotState:
        result = await db.execute(select(BotState).limit(1))
        state = result.scalar_one_or_none()
        if not state:
            state = BotState(
                running=True,
                starting_balance=Decimal(str(settings.starting_balance)),
                current_balance=Decimal(str(settings.starting_balance)),
            )
            db.add(state)
            await db.flush()
        return state
