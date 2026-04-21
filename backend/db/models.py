from datetime import datetime
from decimal import Decimal
from sqlalchemy import String, Numeric, DateTime, Integer, Boolean, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from .database import Base


class Trade(Base):
    __tablename__ = "trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    market_slug: Mapped[str] = mapped_column(String(255), index=True)
    market_question: Mapped[str] = mapped_column(Text)

    # Polymarket side
    poly_market_id: Mapped[str] = mapped_column(String(255))
    poly_side: Mapped[str] = mapped_column(String(4))   # YES / NO
    poly_price: Mapped[Decimal] = mapped_column(Numeric(10, 4))
    poly_shares: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    poly_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    poly_order_id: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Kalshi side
    kalshi_market_id: Mapped[str] = mapped_column(String(255))
    kalshi_side: Mapped[str] = mapped_column(String(4))
    kalshi_price: Mapped[Decimal] = mapped_column(Numeric(10, 4))
    kalshi_contracts: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    kalshi_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    kalshi_order_id: Mapped[str | None] = mapped_column(String(255), nullable=True)

    spread: Mapped[Decimal] = mapped_column(Numeric(8, 4))
    expected_profit: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    actual_profit: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)

    status: Mapped[str] = mapped_column(String(20), default="open")  # open / closed / failed
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class PriceSnapshot(Base):
    __tablename__ = "price_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)
    market_slug: Mapped[str] = mapped_column(String(255), index=True)
    poly_yes: Mapped[Decimal] = mapped_column(Numeric(10, 4))
    poly_no: Mapped[Decimal] = mapped_column(Numeric(10, 4))
    kalshi_yes: Mapped[Decimal] = mapped_column(Numeric(10, 4))
    kalshi_no: Mapped[Decimal] = mapped_column(Numeric(10, 4))
    spread: Mapped[Decimal] = mapped_column(Numeric(8, 4))


class BotState(Base):
    __tablename__ = "bot_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())
    running: Mapped[bool] = mapped_column(Boolean, default=False)
    starting_balance: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=200)
    current_balance: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=200)
    total_trades: Mapped[int] = mapped_column(Integer, default=0)
    winning_trades: Mapped[int] = mapped_column(Integer, default=0)
    total_profit: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=0)
    min_spread: Mapped[Decimal] = mapped_column(Numeric(8, 4), default="0.03")
    max_trade_size: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=20)
