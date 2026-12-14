"""Bilateral commission calculation for FrictionLedger (P050-T004).

Implements PROJECT_BOOK §6.4. Each leg (entry and exit) is charged once
under its own ``CommissionSchedule``::

    raw_fee = fixed_per_order + per_unit * q + notional_rate * (q * M * fill)
    fee     = round_currency(max(minimum, raw_fee), currency_decimals, HALF_UP)

The minimum is per leg: it binds independently on each side, and the
``max`` is taken before the currency rounding, exactly as §6.4 writes
it. Negative rates / rebates are not supported (§6.4): input validation
already rejects them, and this module re-checks defensively and raises
``InvalidInputError`` rather than silently producing a negative fee.

``calculate_fee`` matches the ``FeeFn`` contract that
``core.ledger.calculate_trade`` resolves by default, so landing this
module wires real commissions into the ledger with no ledger change.

All arithmetic is ``Decimal`` under a context precision sized to the
operands (FIX-T011-1): ``raw_fee`` is computed exactly and rounded
exactly once, by the final HALF_UP currency quantize, whose precision
is widened to the amount's integer width so large legitimate fees
(1e26, 1e60, ...) quantize instead of raising ``InvalidOperation``.
No binary floating point is used anywhere in this module.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, getcontext

from ..models import CommissionSchedule
from ..validation import InvalidInputError
from .prices import fee_required_precision, precision_context

_SCHEDULE_FIELDS = ("fixed_per_order", "per_unit", "notional_rate", "minimum")
_QUANTA = tuple(Decimal(1).scaleb(-decimals) for decimals in range(9))


def _check_schedule(schedule: CommissionSchedule) -> None:
    for attr, value in zip(
        _SCHEDULE_FIELDS,
        (
            schedule.fixed_per_order,
            schedule.per_unit,
            schedule.notional_rate,
            schedule.minimum,
        ),
    ):
        if not isinstance(value, Decimal) or not value.is_finite():
            raise InvalidInputError(f"commission.{attr}", "commission fields must be finite Decimal values (§6.4)")
        if value < 0:
            raise InvalidInputError(f"commission.{attr}", "commission fields must be >= 0; rebates are not supported (§6.4)")


def quantize_precision(amount: Decimal, currency_decimals: int) -> int:
    """Precision under which quantizing ``amount`` cannot overflow.

    The quantized coefficient has ``integer_digits + currency_decimals``
    digits, plus one more when HALF_UP carries (``9.99`` -> ``10.00``);
    the precision covers that with margin and never drops below 50.
    """
    if amount == 0:
        integer_digits = 1
    else:
        integer_digits = max(1, amount.adjusted() + 1)
    return max(50, integer_digits + currency_decimals + 2)


def round_currency(amount: Decimal, currency_decimals: int) -> Decimal:
    """Round ``amount`` to ``currency_decimals`` places, ROUND_HALF_UP (§6.4).

    The quantize runs at ``quantize_precision`` so an amount of any
    magnitude rounds instead of raising ``decimal.InvalidOperation``
    (FIX-T011-1 / F04). This is the single quantize helper every
    currency-rounding call site goes through.
    """
    if isinstance(currency_decimals, bool) or not isinstance(currency_decimals, int):
        raise InvalidInputError("currency_decimals", "currency_decimals must be an integer in 0..8 (§6.4)")
    if not 0 <= currency_decimals <= 8:
        raise InvalidInputError("currency_decimals", "currency_decimals must be in 0..8 (§6.4)")
    if not isinstance(amount, Decimal) or not amount.is_finite():
        raise InvalidInputError("amount", "amount must be a finite Decimal value (§6.4)")
    needed = quantize_precision(amount, currency_decimals)
    if getcontext().prec >= needed:
        return amount.quantize(_QUANTA[currency_decimals], rounding=ROUND_HALF_UP)
    with precision_context(needed):
        return amount.quantize(_QUANTA[currency_decimals], rounding=ROUND_HALF_UP)


def _raw_fee_amount(
    schedule: CommissionSchedule,
    quantity: Decimal,
    multiplier: Decimal,
    fill_price: Decimal,
) -> Decimal:
    """The §6.4 raw-fee expression; caller owns checks and precision."""
    return (
        schedule.fixed_per_order
        + schedule.per_unit * quantity
        + schedule.notional_rate * (quantity * multiplier * fill_price)
    )


def raw_fee(
    schedule: CommissionSchedule,
    quantity: Decimal,
    multiplier: Decimal,
    fill_price: Decimal,
) -> Decimal:
    """Unrounded per-leg fee before the minimum and currency rounding (§6.4).

    Computed exactly (graph-sized precision): no intermediate
    rounding may push the fee across the final HALF_UP boundary
    (FIX-T011-1 / F03).
    """
    _check_schedule(schedule)
    prec = fee_required_precision(schedule, quantity, multiplier, fill_price, 0)
    if getcontext().prec >= prec:
        return _raw_fee_amount(schedule, quantity, multiplier, fill_price)
    with precision_context(prec):
        return _raw_fee_amount(schedule, quantity, multiplier, fill_price)


def calculate_fee(
    schedule: CommissionSchedule,
    quantity: Decimal,
    multiplier: Decimal,
    fill_price: Decimal,
    currency_decimals: int,
) -> Decimal:
    """Per-leg commission: ``round_currency(max(minimum, raw_fee))`` (§6.4).

    ``quantity``, ``multiplier`` and ``fill_price`` describe the leg being
    charged; the caller (``ledger.calculate_trade``) invokes this once for
    the entry schedule and once for the exit schedule, so each side pays
    its own fixed fee and its own minimum.
    """
    _check_schedule(schedule)
    if quantity <= 0:
        raise InvalidInputError("quantity", "quantity q must be > 0 (§6.1)")
    if multiplier <= 0:
        raise InvalidInputError("multiplier", "multiplier M must be > 0 (§6.1)")
    if fill_price <= 0:
        raise InvalidInputError("fill_price", "fill price must be > 0 (§6.2)")
    # When the caller (ledger/stops) already runs at the trade-graph
    # precision, the ambient precision covers this fee graph and no
    # nested context is opened (FIX-T011-8).
    prec = fee_required_precision(
        schedule, quantity, multiplier, fill_price, currency_decimals
    )
    if getcontext().prec >= prec:
        raw = _raw_fee_amount(schedule, quantity, multiplier, fill_price)
        return round_currency(max(schedule.minimum, raw), currency_decimals)
    with precision_context(prec):
        raw = _raw_fee_amount(schedule, quantity, multiplier, fill_price)
        return round_currency(max(schedule.minimum, raw), currency_decimals)


__all__ = [
    "calculate_fee",
    "quantize_precision",
    "raw_fee",
    "round_currency",
]
