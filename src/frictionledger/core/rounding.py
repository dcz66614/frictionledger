"""Adverse tick rounding for FrictionLedger (P050-T004).

Implements PROJECT_BOOK §6.2/§6.3. When ``tick_size > 0`` the simulated
fill is moved to the next tick against the trader:

- BUY fills round up (ceiling) to a tick multiple;
- SELL fills round down (floor) to a tick multiple;
- a raw fill already exactly on a tick is returned unchanged, so it
  accrues zero rounding cost;
- ``tick_size == 0`` disables rounding entirely.

The incremental cost is booked separately from spread and slippage as
``rounding_cost = q * M * u * (fill - raw_fill)`` (§6.3) and is never
negative under these rules.

``round_to_tick`` matches the ``RoundingFn`` hook contract in
``core.prices`` and is what ``core.ledger.calculate_trade`` resolves by
default, so landing this module wires tick rounding into the ledger
with no prices/ledger change. ``apply_tick_rounding`` additionally
returns the per-unit adverse price delta for callers that want it.

The tick multiple is computed with exact integer arithmetic on the
``Decimal`` values (via ``as_integer_ratio``) instead of a rounded
division, so a raw fill that lies exactly on a tick can never be pushed
to a neighbouring tick by division precision. The raw fill itself is
formed exactly upstream (FIX-T011-1 / F02: ``core.prices`` sizes its
precision to the operands, so a 29-digit mid reaches this module
unrounded), and every Decimal operation here runs at an
operand-sized precision rather than a fixed width. All arithmetic is
``Decimal``/integer; no binary floating point is used.
"""

from __future__ import annotations

from decimal import Decimal, getcontext
from functools import lru_cache

from ..models import OrderSide
from ..validation import InvalidInputError
from .prices import precision_context, required_precision


@lru_cache(maxsize=1024)
def _tick_ratio(tick_size: Decimal) -> tuple[int, int]:
    return tick_size.as_integer_ratio()


def _tick_multiple(raw_fill: Decimal, tick_size: Decimal, *, ceiling: bool) -> Decimal:
    """Smallest (ceiling) or largest (floor) tick multiple around ``raw_fill``."""
    raw_num, raw_den = raw_fill.as_integer_ratio()
    tick_num, tick_den = _tick_ratio(tick_size)
    # ratio = raw_fill / tick_size = (raw_num * tick_den) / (raw_den * tick_num)
    numerator = raw_num * tick_den
    denominator = raw_den * tick_num  # > 0 because tick_size > 0
    if ceiling:
        count = -((-numerator) // denominator)
    else:
        count = numerator // denominator
    # Decimal(count) is exact; the product needs the count's digits
    # plus the tick coefficient's digits to stay exact at any scale.
    count_digits = len(str(abs(count))) if count else 1
    needed = max(50, count_digits + len(tick_size.as_tuple().digits) + 10)
    if getcontext().prec >= needed:
        return Decimal(count) * tick_size
    with precision_context(needed):
        return Decimal(count) * tick_size


def apply_tick_rounding(
    raw_fill: Decimal,
    order_side: OrderSide,
    tick_size: Decimal,
) -> tuple[Decimal, Decimal]:
    """Round ``raw_fill`` adversely to a tick (§6.2).

    Returns ``(fill, rounding_unit_delta)`` where
    ``rounding_unit_delta = u * (fill - raw_fill)`` is the adverse price
    movement per unit of quantity (``u=+1`` BUY, ``u=-1`` SELL); it is
    always ``>= 0`` and is 0 when the raw fill already sits on a tick or
    when ``tick_size == 0``.
    """
    if tick_size < 0:
        raise InvalidInputError("tick_size", "tick_size must be >= 0 (§6.2)")
    if tick_size == 0:
        return raw_fill, Decimal(0)
    fill = _tick_multiple(raw_fill, tick_size, ceiling=order_side is OrderSide.BUY)
    # Exact difference precision, inlined: span of the two operands
    # plus carry. Under the leg precision (the ledger path) the
    # ambient precision already covers it and no context is opened.
    _fs, _fd, _fe = fill.as_tuple()
    _rs, _rd, _re = raw_fill.as_tuple()
    _top = _fe + len(_fd)
    _rtop = _re + len(_rd)
    if _rtop > _top:
        _top = _rtop
    _exp = _fe if _fe < _re else _re
    needed = _top - _exp + 1
    if getcontext().prec >= needed:
        unit_delta = Decimal(order_side.u) * (fill - raw_fill)
    else:
        with precision_context(needed):
            unit_delta = Decimal(order_side.u) * (fill - raw_fill)
    if unit_delta == 0:
        unit_delta = Decimal(0)  # normalize -0.00 from the SELL branch
    return fill, unit_delta


def round_to_tick(raw_fill: Decimal, order_side: OrderSide, tick_size: Decimal) -> Decimal:
    """Final fill after adverse tick rounding (§6.2); the prices hook form."""
    return apply_tick_rounding(raw_fill, order_side, tick_size)[0]


def rounding_cost(
    quantity: Decimal,
    multiplier: Decimal,
    order_side: OrderSide,
    fill: Decimal,
    raw_fill: Decimal,
) -> Decimal:
    """Per-leg tick rounding cost ``q * M * u * (fill - raw_fill)`` (§6.3)."""
    with precision_context(required_precision(quantity, multiplier, fill, raw_fill)):
        cost = quantity * multiplier * Decimal(order_side.u) * (fill - raw_fill)
    if cost == 0:
        cost = Decimal(0)  # fold -0.00 from the SELL branch (§6.3, F14)
    return cost


__all__ = [
    "apply_tick_rounding",
    "round_to_tick",
    "rounding_cost",
]
