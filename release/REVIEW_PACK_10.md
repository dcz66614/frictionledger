# REVIEW_PACK_10.md — P050 FrictionLedger T011 review pack 10/22

## FILE: src/frictionledger/core/prices.py LINES 1-789 FILE_SHA256 9b394ff7c0950d6b6d97f339ba5f07af201af8b703503b295604a3e4e6e643ca FILE_BYTES 28581

```text
"""Price formation for FrictionLedger (P050-T003).

Implements PROJECT_BOOK §6.1-§6.3:

- §6.1 spread semantics: ``QUOTE_WIDTH`` charges half the input per fill,
  ``PER_FILL_ADVERSE`` charges the full input per fill.
- §6.2 per-leg fill: ``raw_fill = mid * (1 + u * a)`` with
  ``a = (h + l) / 10000``, entry ``u = d``, exit ``u = -d``
  (u=+1 BUY, u=-1 SELL). A non-positive fill raises ``InvalidInputError``.
- §6.3 per-leg costs: spread and slippage are separate line items,
  ``q * M * mid * h / 10000`` and ``q * M * mid * l / 10000``.

Tick rounding itself is owned by P050-T004. This module only defines the
hook T004 plugs into: a ``RoundingFn`` maps
``(raw_fill, order_side, tick_size) -> final_fill``. When no hook is
supplied (or ``tick_size`` is 0) the fill equals the raw fill and
``rounding_cost`` is 0. When a hook runs, its incremental cost is booked
separately as ``rounding_cost = q * M * u * (fill - raw_fill)`` (§6.3)
and must not be negative (adverse rounding only).

All arithmetic is ``Decimal`` under a context precision sized to the
§6 computation graph (FIX-T011-1, FIX-T011-6): the precision covers
every intermediate quantity the formulas form — products such as
``q * M * mid`` and cross-scale sums such as ``gross - friction``
where a 1e120 gross meets a 0.01 fixed fee — so additions,
subtractions and multiplications are exact, never rounded to a fixed
28 digits, and the conservation identity
``gross_pnl - net_pnl == total_friction`` (§6.5) holds exactly for
inputs of any width. The sizing derivation is documented at
``_Bound`` below. No binary floating point is used in this module.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from contextlib import nullcontext
from dataclasses import dataclass
from decimal import Decimal, getcontext
from functools import lru_cache

from ..models import (
    CommissionSchedule,
    LegInput,
    OrderSide,
    Side,
    SpreadConvention,
    StopAnchor,
    StopRule,
    TradeInput,
)
from ..validation import InvalidInputError

BPS_DENOMINATOR = Decimal(10000)
_DECIMAL_ZERO = Decimal(0)
_DECIMAL_ONE = Decimal(1)
_DECIMAL_NEG_ONE = Decimal(-1)
_MIN_PRECISION = 50
_PRECISION_MARGIN = 10

# T004 tick-rounding hook: (raw_fill, order_side, tick_size) -> final fill.
RoundingFn = Callable[[Decimal, OrderSide, Decimal], Decimal]


# --- Precision sizing by intermediate exponent-range propagation -----------
#
# FIX-T011-6 (F01/R01) derivation. A Decimal operation is exact iff the
# context precision is at least the number of significant digits of the
# exact result. So it is enough to bound, for every intermediate quantity
# the §6 formulas form, the triple
#
#     (top, exp, dig)   with value < 10^(top+1), value = coeff * 10^exp,
#                       dig = significant digits of coeff (trailing zeros
#                       stripped, so the bound depends only on the value,
#                       never on its stored representation).
#
# Propagation rules (each is a worst-case bound on the exact result):
#
# - add/sub: exp = min(exp_a, exp_b); top = max(top_a, top_b) + 1 (carry);
#   dig = top - exp + 1. This is the cross-scale span term: summing a
#   1e120 gross (top 120) with a 0.01 fee (exp -2) needs dig 124, which
#   is exactly what the pre-FIX-T011-6 formula missed — it took the span
#   over *input* operands only, never over intermediate products.
# - mul: exp = exp_a + exp_b; dig = dig_a + dig_b; top = exp + dig - 1.
#   The product top is therefore the sum of the factor tops (up to the
#   +1 per multiplication): q * M * mid with each factor 1e40 has
#   top 120, not 40.
# - divide by 10000: exp -= 4, top -= 4, dig unchanged (exact scaling).
# - halve (QUOTE_WIDTH spread): dig += 1, exp -= 1, top unchanged
#   (x / 2 = x * 5 * 10^-1 exactly).
# - tick fill: the fill is an exact tick multiple, so exp = tick exp and
#   top <= max(raw top, tick top) + 1.
# - currency quantize to d decimals: exp = -d, top <= amount top + 1
#   (HALF_UP carry).
# - max(a, b) (fee minimum): top = max, exp = min (the result is one of
#   the operands; the bound covers both).
#
# The required precision of a computation is the maximum dig over all
# its intermediate nodes, plus a small margin, floored at 50. By
# induction over the graph every operation then sees a precision at
# least its exact result's digit count, so no operation rounds.
# ``friction_bps`` is the one genuine division: its bound additionally
# covers (a) exactness when the quotient terminates — a terminating
# quotient F/D needs at most dig(F) + 4*dig(D) + 5 digits (the reduced
# denominator is 2^a*5^b with a, b < 3.4*dig(D)) — and (b) absolute
# accuracy 1e-12 when it does not: precision >= top_bps + 13 with
# top_bps <= top(F) - exp(D) + 5.


# A bound is a plain tuple (top, exp, dig, zero); plain tuples keep
# the per-trade graph propagation cheap (FIX-T011-8). ``zero`` marks a
# quantity known to be exactly zero (a zero input, or a product with a
# zero factor): zero terms contribute nothing to sums and annihilate
# products, so tracking them keeps the bounds tight instead of letting
# a ``0 * q * M * fill`` term claim the product's full exponent span.
_Bound = tuple[int, int, int, bool]

_ONE_BOUND: _Bound = (0, 0, 1, False)
_ZERO_BOUND: _Bound = (0, 0, 1, True)


@lru_cache(maxsize=8192)
def _bound_of(value: Decimal) -> _Bound:
    """Bound of a finite Decimal, from its value alone."""
    _sign, digits, exponent = value.as_tuple()
    if digits == (0,):
        return _ZERO_BOUND
    dig = len(digits)
    while digits[dig - 1] == 0:
        dig -= 1
    exp = exponent + (len(digits) - dig)
    return (exp + dig - 1, exp, dig, False)


def _b_add(a: _Bound, b: _Bound) -> _Bound:
    if a[3]:
        return b
    if b[3]:
        return a
    exp = a[1] if a[1] < b[1] else b[1]
    top = (a[0] if a[0] > b[0] else b[0]) + 1
    return (top, exp, top - exp + 1, False)


def _b_mul(a: _Bound, b: _Bound) -> _Bound:
    if a[3] or b[3]:
        return _ZERO_BOUND
    exp = a[1] + b[1]
    dig = a[2] + b[2]
    return (exp + dig - 1, exp, dig, False)


def _b_div10000(a: _Bound) -> _Bound:
    if a[3]:
        return _ZERO_BOUND
    return (a[0] - 4, a[1] - 4, a[2], False)


def _b_half(a: _Bound) -> _Bound:
    if a[3]:
        return _ZERO_BOUND
    return (a[0], a[1] - 1, a[2] + 1, False)


def _b_max(a: _Bound, b: _Bound) -> _Bound:
    if a[3]:
        return b
    if b[3]:
        return a
    top = a[0] if a[0] > b[0] else b[0]
    exp = a[1] if a[1] < b[1] else b[1]
    return (top, exp, top - exp + 1, False)


def _b_quantize(a: _Bound, decimals: int) -> _Bound:
    if a[3]:
        return _ZERO_BOUND
    exp = -decimals
    top = (a[0] if a[0] > exp else exp) + 1
    return (top, exp, top - exp + 1, False)


def _b_tick_fill(raw: _Bound, tick: _Bound) -> _Bound:
    top = (raw[0] if raw[0] > tick[0] else tick[0]) + 1
    return (top, tick[1], top - tick[1] + 1, False)


def _max_dig(bounds: list[_Bound]) -> int:
    return max(bound[2] for bound in bounds)


def _leg_graph(
    mid: _Bound,
    spread: _Bound,
    slippage: _Bound,
    convention: SpreadConvention,
    quantity: _Bound,
    multiplier: _Bound,
    tick: _Bound,
    *,
    tick_active: bool,
) -> tuple[int, _Bound, _Bound, _Bound, _Bound]:
    """Bound propagation over one §6.2/§6.3 leg.

    Returns ``(max_dig, fill, spread_cost, slippage_cost, rounding_cost)``
    bounds. Mirrors ``compute_leg_price`` operation for operation.
    """
    h = _b_half(spread) if convention is SpreadConvention.QUOTE_WIDTH else spread
    adverse = _b_div10000(_b_add(h, slippage))
    raw_fill = _b_mul(mid, _b_add(_ONE_BOUND, adverse))
    fill = _b_tick_fill(raw_fill, tick) if tick_active else raw_fill
    qm = _b_mul(quantity, multiplier)
    # Without tick rounding fill is raw_fill itself, so the rounding
    # cost is identically zero (not merely bounded by fill - raw).
    rounding_cost = _b_mul(qm, _b_add(fill, raw_fill)) if tick_active else _ZERO_BOUND
    qm_mid = _b_mul(qm, mid)
    spread_cost = _b_div10000(_b_mul(qm_mid, h))
    slippage_cost = _b_div10000(_b_mul(qm_mid, slippage))
    nodes = [h, adverse, raw_fill, fill, qm, rounding_cost, qm_mid, spread_cost, slippage_cost]
    return _max_dig(nodes), fill, spread_cost, slippage_cost, rounding_cost


@lru_cache(maxsize=4096)
def _schedule_bounds(
    schedule: CommissionSchedule,
) -> tuple[_Bound, _Bound, _Bound, _Bound]:
    """Bounds of a schedule's four fields (cached: schedules repeat)."""
    return (
        _bound_of(schedule.fixed_per_order),
        _bound_of(schedule.per_unit),
        _bound_of(schedule.notional_rate),
        _bound_of(schedule.minimum),
    )


def _fee_graph(
    schedule: CommissionSchedule,
    quantity: _Bound,
    multiplier: _Bound,
    fill: _Bound,
    currency_decimals: int,
) -> tuple[int, _Bound]:
    """Bound propagation over one §6.4 fee. Returns (max_dig, fee bound).

    The _b_* operations are inlined (FIX-T011-8): this runs twice per
    trade on the calculate path via ``fee_required_precision``.
    """
    fixed, per_unit, notional, minimum = _schedule_bounds(schedule)
    # per_unit_term = per_unit * quantity
    if per_unit[3] or quantity[3]:
        per_unit_term = _ZERO_BOUND
    else:
        _e = per_unit[1] + quantity[1]
        _d = per_unit[2] + quantity[2]
        per_unit_term = (_e + _d - 1, _e, _d, False)
    # notional_term = notional * (quantity * multiplier * fill)
    if notional[3] or quantity[3] or multiplier[3] or fill[3]:
        notional_term = _ZERO_BOUND
    else:
        _e = notional[1] + quantity[1] + multiplier[1] + fill[1]
        _d = notional[2] + quantity[2] + multiplier[2] + fill[2]
        notional_term = (_e + _d - 1, _e, _d, False)
    raw = _b_add(_b_add(fixed, per_unit_term), notional_term)
    fee = _b_quantize(_b_max(minimum, raw), currency_decimals)
    dig = per_unit_term[2]
    if notional_term[2] > dig:
        dig = notional_term[2]
    if raw[2] > dig:
        dig = raw[2]
    if fee[2] > dig:
        dig = fee[2]
    return dig, fee


def _stop_graph(trade: TradeInput, rule: StopRule) -> int:
    """Max intermediate dig over the §6.6 stop computation graph."""
    quantity = _bound_of(trade.quantity)
    multiplier = _bound_of(trade.multiplier)
    tick = _bound_of(trade.tick_size)
    tick_active = trade.tick_size > 0
    entry_mid = _bound_of(trade.entry.mid_price)
    entry_dig, entry_fill, e_spread, e_slip, e_round = _leg_graph(
        entry_mid,
        _bound_of(trade.entry.spread_bps),
        _bound_of(trade.entry.slippage_bps),
        trade.spread_convention,
        quantity,
        multiplier,
        tick,
        tick_active=tick_active,
    )
    entry_fee_dig, entry_fee = _fee_graph(
        trade.commission_entry, quantity, multiplier, entry_fill, trade.currency_decimals
    )
    anchor = entry_mid if rule.anchor is StopAnchor.ENTRY_MID else entry_fill
    trigger = _b_mul(anchor, _b_add(_ONE_BOUND, _bound_of(rule.loss_pct)))
    exit_dig, exit_fill, x_spread, x_slip, x_round = _leg_graph(
        trigger,
        _bound_of(trade.exit.spread_bps),
        _bound_of(trade.exit.slippage_bps),
        trade.spread_convention,
        quantity,
        multiplier,
        tick,
        tick_active=tick_active,
    )
    exit_fee_dig, exit_fee = _fee_graph(
        trade.commission_exit, quantity, multiplier, exit_fill, trade.currency_decimals
    )
    gross_at_stop = _b_mul(_b_mul(quantity, multiplier), _b_add(trigger, entry_mid))
    entry_total = _b_add(_b_add(_b_add(e_spread, e_slip), e_round), entry_fee)
    exit_total = _b_add(_b_add(_b_add(x_spread, x_slip), x_round), exit_fee)
    net_at_stop = _b_add(_b_add(gross_at_stop, entry_total), exit_total)
    return max(
        entry_dig,
        entry_fee_dig,
        trigger[2],
        exit_dig,
        exit_fee_dig,
        gross_at_stop[2],
        entry_total[2],
        exit_total[2],
        net_at_stop[2],
    )


@lru_cache(maxsize=8192)
def _stop_precision_cached(trade: TradeInput, rule: StopRule) -> int:
    return max(_MIN_PRECISION, _stop_graph(trade, rule) + _PRECISION_MARGIN)


def stop_required_precision(trade: TradeInput, rule: StopRule) -> int:
    """Precision exact for ``calculate_stop(trade, rule)`` (§6.6 graph)."""
    return _stop_precision_cached(trade, rule)


@lru_cache(maxsize=8192)
def _trade_precision_cached(trade: TradeInput) -> int:
    quantity = _bound_of(trade.quantity)
    multiplier = _bound_of(trade.multiplier)
    tick = _bound_of(trade.tick_size)
    tick_active = trade.tick_size > 0
    entry_mid = _bound_of(trade.entry.mid_price)
    exit_mid = _bound_of(trade.exit.mid_price)
    entry_dig, entry_fill, e_spread, e_slip, e_round = _leg_graph(
        entry_mid,
        _bound_of(trade.entry.spread_bps),
        _bound_of(trade.entry.slippage_bps),
        trade.spread_convention,
        quantity,
        multiplier,
        tick,
        tick_active=tick_active,
    )
    exit_dig, exit_fill, x_spread, x_slip, x_round = _leg_graph(
        exit_mid,
        _bound_of(trade.exit.spread_bps),
        _bound_of(trade.exit.slippage_bps),
        trade.spread_convention,
        quantity,
        multiplier,
        tick,
        tick_active=tick_active,
    )
    entry_fee_dig, entry_fee = _fee_graph(
        trade.commission_entry, quantity, multiplier, entry_fill, trade.currency_decimals
    )
    exit_fee_dig, exit_fee = _fee_graph(
        trade.commission_exit, quantity, multiplier, exit_fill, trade.currency_decimals
    )
    gross = _b_mul(_b_mul(quantity, multiplier), _b_add(exit_mid, entry_mid))
    friction = e_spread
    for component in (x_spread, e_slip, x_slip, e_round, x_round, entry_fee, exit_fee):
        friction = _b_add(friction, component)
    net = _b_add(gross, friction)
    denominator = _b_mul(_b_mul(entry_mid, quantity), multiplier)
    # friction_bps = friction / denominator * 10000 (see derivation above):
    # terminating-quotient exactness and 1e-12 absolute accuracy terms.
    bps_dig = max(
        friction[2] + 4 * denominator[2] + 5,
        friction[0] - denominator[1] + 5 + 13,
    )
    dig = max(
        entry_dig,
        exit_dig,
        entry_fee_dig,
        exit_fee_dig,
        gross[2],
        friction[2],
        net[2],
        denominator[2],
        bps_dig,
    )
    if trade.stop is not None:
        dig = max(dig, _stop_graph(trade, trade.stop))
    return max(_MIN_PRECISION, dig + _PRECISION_MARGIN)


def trade_required_precision(trade: TradeInput) -> int:
    """Precision exact for the full §6 calculation over ``trade``.

    Cached by trade value (FIX-T011-8): the bound depends only on the
    input values, and repeated calculation of the same trade (batch
    re-runs, convention comparisons) reuses it.
    """
    return _trade_precision_cached(trade)


def leg_required_precision(
    leg: LegInput,
    convention: SpreadConvention,
    quantity: Decimal,
    multiplier: Decimal,
    tick_size: Decimal,
) -> int:
    """Precision exact for one leg's §6.2/§6.3 price formation."""
    dig, _fill, _s, _l, _r = _leg_graph(
        _bound_of(leg.mid_price),
        _bound_of(leg.spread_bps),
        _bound_of(leg.slippage_bps),
        convention,
        _bound_of(quantity),
        _bound_of(multiplier),
        _bound_of(tick_size),
        tick_active=tick_size > 0,
    )
    return max(_MIN_PRECISION, dig + _PRECISION_MARGIN)


def fee_required_precision(
    schedule: CommissionSchedule,
    quantity: Decimal,
    multiplier: Decimal,
    fill_price: Decimal,
    currency_decimals: int,
) -> int:
    """Precision exact for one §6.4 fee (raw fee graph + quantize)."""
    dig, _fee = _fee_graph(
        schedule,
        _bound_of(quantity),
        _bound_of(multiplier),
        _bound_of(fill_price),
        currency_decimals,
    )
    return max(_MIN_PRECISION, dig + _PRECISION_MARGIN)


def span_precision(values: tuple[Decimal, ...] | list[Decimal], *, carry: int = 12) -> int:
    """Precision exact for sums/differences of ``values`` only.

    A sum's exact digit count is ``max_top - min_exp + 1`` plus carry
    for the number of terms; ``carry`` defaults to 12, covering sums
    of up to 10,000 terms (batch totals) with margin.
    """
    # Raw tuple span (top = exponent + digits - 1): at least the
    # normalized span, so it is a safe bound for sums, and cheaper
    # than routing through _bound_of for every value.
    highest: int | None = None
    lowest: int | None = None
    for value in values:
        _sign, digits, exponent = value.as_tuple()
        top = exponent + len(digits) - 1
        if highest is None or top > highest:
            highest = top
        if lowest is None or exponent < lowest:
            lowest = exponent
    if highest is None or lowest is None:
        return _MIN_PRECISION
    return max(_MIN_PRECISION, highest - lowest + 1 + carry)


_POW10: dict[int, int] = {0: 1}


def _pow10(n: int) -> int:
    result = _POW10.get(n)
    if result is None:
        result = 10**n
        _POW10[n] = result
    return result


def _aligned_integers(values: list[Decimal]) -> list[int]:
    """Exact integer alignment of Decimals at a common power of ten.

    Returns integers ``a_i`` with ``a_i / a_j == values[i] /
    values[j]`` exactly: each value is taken as its exact rational
    ``num/den`` (``Decimal.as_integer_ratio``; for a Decimal the
    reduced denominator divides a power of ten) and scaled by
    ``10**(-lowest)`` where ``lowest`` is the minimum Decimal
    exponent among the operands, which makes every division exact.
    All arithmetic is unbounded Python integers, so the result is
    exact at any scale and derives nothing from any Decimal context
    precision — the integer equivalent of a Fraction retest
    (FIX-S01), without per-operation gcd normalization.
    """
    ratios = [value.as_integer_ratio() for value in values]
    lowest = min(value.as_tuple().exponent for value in values)
    if lowest <= 0:
        factor = _pow10(-lowest)
        return [num * factor // den for num, den in ratios]
    factor = _pow10(lowest)
    return [num // (den * factor) for num, den in ratios]


def exact_sum_equals(
    terms: Iterable[tuple[Decimal, int]], total: Decimal
) -> bool:
    """Unbounded exact check: ``sum(sign * value) == total`` (FIX-S01).

    ``sign`` is ``+1`` or ``-1`` and is applied in the integer
    domain (Decimal unary minus would apply context precision).
    """
    term_list = list(terms)
    aligned = _aligned_integers([value for value, _sign in term_list] + [total])
    accumulated = 0
    for (_value, sign), integer in zip(term_list, aligned):
        accumulated += sign * integer
    return accumulated == aligned[-1]


def exact_ledger_reconciles(
    gross: Decimal,
    net: Decimal,
    friction: Decimal,
    components: Iterable[Decimal],
) -> bool:
    """Both §6.5 identities in one exact pass (FIX-S01).

    Checks ``gross - net == friction`` AND
    ``sum(components) == friction`` with the same unbounded integer
    alignment as :func:`exact_sum_equals`, converting each operand
    once.
    """
    aligned = _aligned_integers([gross, net, friction, *components])
    return (
        aligned[0] - aligned[1] == aligned[2]
        and sum(aligned[3:]) == aligned[2]
    )


def required_precision(*values: Decimal) -> int:
    """Conservative precision for ``+``/``-``/``*`` expressions over ``values``.

    Generic fallback for callers without a known computation graph
    (the §6 paths use the graph bounds above). Soundness: every node
    of an expression tree over these leaves has ``top`` at most the
    sum of the positive leaf tops plus the leaf count, and ``exp`` at
    least the sum of the negative leaf exps, so its digit count is at
    most ``hi - lo + 1``; the sum of leaf digit counts and the margin
    cover halving, quantize exponents and carry.
    """
    total_digits = 0
    positive_tops = 0
    negative_exps = 0
    count = 0
    for value in values:
        if not isinstance(value, Decimal) or not value.is_finite():
            continue
        bound = _bound_of(value)
        total_digits += bound[2]
        positive_tops += max(bound[0], 0)
        negative_exps += min(bound[1], 0)
        count += 1
    span = positive_tops + count - negative_exps + 1
    return max(_MIN_PRECISION, span + total_digits + _PRECISION_MARGIN)


def trade_precision_values(trade: TradeInput) -> tuple[Decimal, ...]:
    """Every Decimal operand a §6 calculation over ``trade`` touches."""
    values: list[Decimal] = [
        trade.quantity,
        trade.multiplier,
        trade.tick_size,
        trade.entry.mid_price,
        trade.entry.spread_bps,
        trade.entry.slippage_bps,
        trade.exit.mid_price,
        trade.exit.spread_bps,
        trade.exit.slippage_bps,
    ]
    for schedule in (trade.commission_entry, trade.commission_exit):
        values.extend(
            (
                schedule.fixed_per_order,
                schedule.per_unit,
                schedule.notional_rate,
                schedule.minimum,
            )
        )
    if trade.stop is not None:
        values.append(trade.stop.loss_pct)
    return tuple(values)


class _PrecisionContext:
    """Raise the thread Decimal precision for a ``with`` block, then restore.

    Only ``prec`` is touched (traps and flags are the ambient ones,
    exactly as the previous ``localcontext``-based helper behaved);
    nested blocks can only widen, never narrow, an outer precision.
    Mutating the thread context's ``prec`` directly avoids copying the
    whole context per call (FIX-T011-8).
    """

    __slots__ = ("_prec", "_old")

    def __init__(self, prec: int) -> None:
        self._prec = prec
        self._old = 0

    def __enter__(self) -> None:
        ctx = getcontext()
        self._old = ctx.prec
        if ctx.prec < self._prec:
            ctx.prec = self._prec
        return None

    def __exit__(self, *exc: object) -> bool:
        getcontext().prec = self._old
        return False


def precision_context(prec: int) -> _PrecisionContext:
    """Run arithmetic at precision at least ``prec`` (never narrows)."""
    return _PrecisionContext(prec)


def decimal_context(*values: Decimal) -> _PrecisionContext:
    """Run arithmetic at ``required_precision(*values)`` (generic bound)."""
    return _PrecisionContext(required_precision(*values))


def spread_per_fill_bps(convention: SpreadConvention, input_bps: Decimal) -> Decimal:
    """Per-fill spread bps ``h`` for one leg (§6.1).

    ``QUOTE_WIDTH``: the input is the full bid-ask width, so each fill
    bears half of it. ``PER_FILL_ADVERSE``: the input already is the
    adverse cost of one fill, charged in full.
    """
    if input_bps < 0:
        raise InvalidInputError("spread_bps", "spread_bps must be >= 0 (§6.1)")
    if convention is SpreadConvention.QUOTE_WIDTH:
        return input_bps / 2
    return input_bps


def adverse_rate(spread_bps_per_fill: Decimal, slippage_bps: Decimal) -> Decimal:
    """Per-leg adverse rate ``a = (h + l) / 10000`` (§6.2)."""
    return (spread_bps_per_fill + slippage_bps) / BPS_DENOMINATOR


def order_side_for(side: Side, *, entry: bool) -> OrderSide:
    """Execution direction of a leg: entry ``u = d``, exit ``u = -d`` (§6.2)."""
    u = side.d if entry else -side.d
    return OrderSide.BUY if u == 1 else OrderSide.SELL


def raw_fill_price(mid_price: Decimal, order_side: OrderSide, adverse: Decimal) -> Decimal:
    """Unrounded simulated fill ``mid * (1 + u * a)`` (§6.2)."""
    return mid_price * (1 + Decimal(order_side.u) * adverse)


def spread_cost(quantity: Decimal, multiplier: Decimal, mid_price: Decimal, h_bps: Decimal) -> Decimal:
    """Per-leg spread cost ``q * M * mid * h / 10000`` (§6.3)."""
    return quantity * multiplier * mid_price * h_bps / BPS_DENOMINATOR


def slippage_cost(quantity: Decimal, multiplier: Decimal, mid_price: Decimal, l_bps: Decimal) -> Decimal:
    """Per-leg slippage cost ``q * M * mid * l / 10000`` (§6.3)."""
    return quantity * multiplier * mid_price * l_bps / BPS_DENOMINATOR


@dataclass(frozen=True)
class LegPrice:
    """Computed price formation for one leg, before commission (§6.2/§6.3)."""

    order_side: OrderSide
    mid_price: Decimal
    spread_per_fill_bps: Decimal
    adverse_rate: Decimal
    raw_fill_price: Decimal
    fill_price: Decimal
    spread_cost: Decimal
    slippage_cost: Decimal
    rounding_cost: Decimal


def compute_leg_price(
    leg: LegInput,
    convention: SpreadConvention,
    order_side: OrderSide,
    quantity: Decimal,
    multiplier: Decimal,
    *,
    tick_size: Decimal = Decimal(0),
    rounding: RoundingFn | None = None,
    field: str = "leg",
    precision: int | None = None,
) -> LegPrice:
    """Form one leg's fill price and price-side costs (§6.2/§6.3).

    ``rounding`` is the T004 tick-rounding hook; it runs only when a hook
    is supplied and ``tick_size > 0``. A final fill that is not positive
    raises ``InvalidInputError`` (§6.2); a hook that would make rounding
    favourable (negative ``rounding_cost``) raises ``ValueError`` (§6.3).
    ``precision`` lets a caller that already sized the whole §6 graph
    (ledger/stops) pass its precision down instead of re-deriving the
    leg bound (FIX-T011-8); it must be at least ``leg_required_precision``
    for these inputs, which the trade/stop graph bounds guarantee.
    """
    prec = (
        precision
        if precision is not None
        else leg_required_precision(leg, convention, quantity, multiplier, tick_size)
    )
    # Skip the context entirely when the ambient precision already
    # covers this leg (the ledger/stops paths run at trade precision).
    ctx = precision_context(prec) if getcontext().prec < prec else nullcontext()
    with ctx:
        # Inlined spread_per_fill_bps / adverse_rate / raw_fill_price /
        # spread_cost / slippage_cost (FIX-T011-8); the standalone
        # helpers above remain the public §6.1-§6.3 definitions.
        if leg.spread_bps < 0:
            raise InvalidInputError("spread_bps", "spread_bps must be >= 0 (§6.1)")
        h = leg.spread_bps / 2 if convention is SpreadConvention.QUOTE_WIDTH else leg.spread_bps
        a = (h + leg.slippage_bps) / BPS_DENOMINATOR
        u = _DECIMAL_ONE if order_side is OrderSide.BUY else _DECIMAL_NEG_ONE
        raw_fill = leg.mid_price * (1 + u * a)
        if raw_fill <= 0:
            raise InvalidInputError(
                field,
                "spread+slippage would drive the fill price non-positive (§6.2)",
            )

        fill = raw_fill
        rounding_amount = _DECIMAL_ZERO
        if rounding is not None and tick_size > 0:
            fill = rounding(raw_fill, order_side, tick_size)
            if fill <= 0:
                raise InvalidInputError(field, "tick rounding would drive the fill price non-positive (§6.2)")
            rounding_amount = quantity * multiplier * u * (fill - raw_fill)
            if rounding_amount == 0:
                # Fold -0.00 (SELL branch: u=-1 times a zero delta) to
                # plain zero so the booked cost never carries a
                # negative-zero representation (§6.3, F14).
                rounding_amount = _DECIMAL_ZERO
            if rounding_amount < 0:
                raise ValueError(
                    "rounding hook produced a negative (favourable) rounding cost; "
                    "tick rounding must be adverse (§6.3)"
                )

        qm_mid = quantity * multiplier * leg.mid_price
        return LegPrice(
            order_side=order_side,
            mid_price=leg.mid_price,
            spread_per_fill_bps=h,
            adverse_rate=a,
            raw_fill_price=raw_fill,
            fill_price=fill,
            spread_cost=qm_mid * h / BPS_DENOMINATOR,
            slippage_cost=qm_mid * leg.slippage_bps / BPS_DENOMINATOR,
            rounding_cost=rounding_amount,
        )


__all__ = [
    "BPS_DENOMINATOR",
    "LegPrice",
    "RoundingFn",
    "adverse_rate",
    "compute_leg_price",
    "decimal_context",
    "exact_ledger_reconciles",
    "exact_sum_equals",
    "fee_required_precision",
    "leg_required_precision",
    "order_side_for",
    "precision_context",
    "raw_fill_price",
    "required_precision",
    "slippage_cost",
    "span_precision",
    "spread_cost",
    "spread_per_fill_bps",
    "stop_required_precision",
    "trade_precision_values",
    "trade_required_precision",
]
```

## FILE: src/frictionledger/core/rounding.py LINES 1-132 FILE_SHA256 75377f11295e4be8aba9d3ba22945c7d8d52ea42629024e80cba8b68310f2ade FILE_BYTES 5237

```text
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
```
