"""Data contracts for FrictionLedger (P050-T002).

Implements PROJECT_BOOK §7.1 core data objects and §6.1/§6.6 enums.
All numeric fields are ``decimal.Decimal``; no float anywhere in the core.
The two spread semantics are distinct enum values (QUOTE_WIDTH /
PER_FILL_ADVERSE) — there is deliberately no ambiguous ``spread`` parameter
(§6.1, ADR-001).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum

SCHEMA_TRADE = "frictionledger.trade/v1"
SCHEMA_BATCH = "frictionledger.batch/v1"
SCHEMA_REPORT = "frictionledger.report/v1"

MAX_BATCH_TRADES = 10_000  # §7.2 / plan S3; file-size cap (2 MiB) is enforced in io (T006)

CALCULATION_VERSION = "frictionledger.calc/v1"  # §7.2 calculation version, carried by every output row

# Serialization bound (FIX-T011-2 / F12): validation bounds every input
# (<= 50 significant digits, |adjusted exponent| <= 100), so every
# legitimate §6 output expands to at most a few thousand characters.
# Serializers refuse Decimals whose plain form would exceed this cap
# instead of materializing an unbounded string.
MAX_SERIALIZED_DECIMAL_LENGTH = 10_000


class Side(str, Enum):
    """Position direction (§6.1): d=+1 LONG, d=-1 SHORT."""

    LONG = "LONG"
    SHORT = "SHORT"

    @property
    def d(self) -> int:
        return 1 if self is Side.LONG else -1


class SpreadConvention(str, Enum):
    """§6.1 dual spread semantics. These are NOT two displays of one parameter."""

    QUOTE_WIDTH = "QUOTE_WIDTH"  # input = full bid-ask width; per fill = input / 2
    PER_FILL_ADVERSE = "PER_FILL_ADVERSE"  # input = adverse cost per fill; per fill = input


class StopAnchor(str, Enum):
    """§6.6 stop anchor."""

    ENTRY_MID = "ENTRY_MID"
    ENTRY_FILL = "ENTRY_FILL"


class OrderSide(str, Enum):
    """Per-leg execution direction (§6.2): u=+1 BUY, u=-1 SELL."""

    BUY = "BUY"
    SELL = "SELL"

    @property
    def u(self) -> int:
        return 1 if self is OrderSide.BUY else -1


@dataclass(frozen=True)
class LegInput:
    """One execution leg's market inputs (§7.1). All Decimal, all >= 0 except mid > 0."""

    mid_price: Decimal
    spread_bps: Decimal
    slippage_bps: Decimal


@dataclass(frozen=True)
class CommissionSchedule:
    """Per-leg commission schedule (§6.4). All fields Decimal >= 0; no rebates."""

    fixed_per_order: Decimal
    per_unit: Decimal
    notional_rate: Decimal
    minimum: Decimal


@dataclass(frozen=True)
class StopRule:
    """§6.6 stop rule: loss_pct in [0, 0.5], anchored at entry mid or entry fill."""

    loss_pct: Decimal
    anchor: StopAnchor


@dataclass(frozen=True)
class TradeInput:
    """One complete round-trip (§7.1). ``stop`` is optional."""

    trade_id: str
    currency: str
    side: Side
    quantity: Decimal
    multiplier: Decimal
    tick_size: Decimal
    currency_decimals: int
    spread_convention: SpreadConvention
    entry: LegInput
    exit: LegInput
    commission_entry: CommissionSchedule
    commission_exit: CommissionSchedule
    stop: StopRule | None = None

    @classmethod
    def from_dict(cls, data: dict) -> "TradeInput":
        """Build from a JSON-decoded dict, rejecting JSON floats (validation.py)."""
        from .validation import parse_trade

        return parse_trade(data)


@dataclass(frozen=True)
class LegLedger:
    """Per-leg computed ledger (§7.1). Costs are separate line items (§6.3)."""

    order_side: OrderSide
    mid_price: Decimal
    spread_per_fill_bps: Decimal
    spread_cost: Decimal
    slippage_cost: Decimal
    rounding_cost: Decimal
    fill_price: Decimal
    commission: Decimal


@dataclass(frozen=True)
class StopLedger:
    """Stop outcome (§6.6). ``stop_trigger_mid`` (strategy reference price, in mid
    terms) and ``exit_fill_price`` (simulated execution price after exit-leg
    spread/slippage/tick) are independent fields and must never be conflated."""

    anchor: StopAnchor
    anchor_price: Decimal
    stop_trigger_mid: Decimal
    exit_fill_price: Decimal
    exit_spread_cost: Decimal
    exit_slippage_cost: Decimal
    exit_rounding_cost: Decimal
    exit_commission: Decimal
    net_pnl_at_stop: Decimal


@dataclass(frozen=True)
class TradeLedger:
    """Round-trip ledger (§7.1). Conservation: gross_pnl - net_pnl == total_friction (§6.5).

    Every row carries ``calculation_version`` (§7.2: each output contains
    the spread convention, the calculation version and the cost split),
    so a row extracted from a report keeps its calculation provenance.
    """

    trade_id: str
    spread_convention: SpreadConvention
    gross_pnl: Decimal
    total_friction: Decimal
    net_pnl: Decimal
    friction_bps: Decimal
    entry_ledger: LegLedger
    exit_ledger: LegLedger
    stop_ledger: StopLedger | None = None
    calculation_version: str = CALCULATION_VERSION


@dataclass(frozen=True)
class BatchTotals:
    gross_pnl: Decimal
    total_friction: Decimal
    net_pnl: Decimal


@dataclass(frozen=True)
class BatchReport:
    """Batch output (§7.1); ``schema`` is frictionledger.report/v1."""

    schema: str
    trade_count: int
    totals: BatchTotals
    rows: tuple[TradeLedger, ...]
    validation_summary: str


@dataclass(frozen=True)
class ConventionComparison:
    """Same trade priced under both spread conventions (§8.2 side-by-side)."""

    trade_id: str
    quote_width: TradeLedger
    per_fill_adverse: TradeLedger
    friction_delta: Decimal  # per_fill_adverse.total_friction - quote_width.total_friction
