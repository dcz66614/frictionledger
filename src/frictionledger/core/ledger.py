"""Round-trip ledger assembly for FrictionLedger (P050-T003).

Implements PROJECT_BOOK §6.5 and the §7.2 core API surface owned by T003:

- ``gross_pnl = d * q * M * (exit_mid - entry_mid)``
- ``total_friction`` = six price-side costs (spread / slippage / rounding
  on both legs) + both commissions
- ``net_pnl = gross_pnl - total_friction`` (conservation:
  ``gross_pnl - net_pnl == total_friction``, plan §5.3)
- ``friction_bps = total_friction / (entry_mid * q * M) * 10000`` with the
  denominator fixed to the entry reference notional (§6.5)

Commission (§6.4) is owned by P050-T004. The ledger therefore takes the
fee calculation as an injectable ``FeeFn`` with the exact signature T004
will implement in ``fees.py``::

    calculate_fee(schedule, quantity, multiplier, fill_price,
                  currency_decimals) -> Decimal

Until T004 lands, the default fee function is an explicit placeholder
returning ``Decimal(0)``; once ``fees.calculate_fee`` exists the default
resolution picks it up with no change to this module (T004 owns
``fees.py``/``rounding.py`` and must not edit this file, plan §4.1).
Likewise the default tick-rounding hook resolves to
``rounding.round_to_tick`` when T004 provides it, and to no rounding
before that. Passing ``fee_fn=`` / ``rounding=`` always overrides the
default resolution (tests use this to assert the §8.1 full table).

Stop computation (§6.6) is owned by P050-T005: when the trade carries
a stop rule, ``calculate_trade`` fills ``TradeLedger.stop_ledger`` via
``stops.calculate_stop`` (wired in T005; the §6.5 formulas above are
unchanged), passing the resolved fee/rounding hooks through so the
stop ledger charges the same entry costs as this ledger.

All arithmetic is ``Decimal`` at a graph-sized precision via
``prices.trade_required_precision`` (FIX-T011-1, FIX-T011-6), so the
§6.5 conservation identity and the §6.3 component reconciliation
hold exactly; ``calculate_trade`` re-measures both with unbounded
exact integer-pair arithmetic (FIX-S01) and raises an internal error
rather than ever reporting a ledger that violates either. No binary
floating point is used.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Iterable
from decimal import Decimal

from ..models import (
    CALCULATION_VERSION,
    MAX_BATCH_TRADES,
    SCHEMA_REPORT,
    BatchReport,
    BatchTotals,
    CommissionSchedule,
    ConventionComparison,
    LegLedger,
    SpreadConvention,
    TradeInput,
    TradeLedger,
)
from ..validation import InvalidInputError, validate_trade
from .prices import (
    RoundingFn,
    compute_leg_price,
    exact_ledger_reconciles,
    exact_sum_equals,
    order_side_for,
    precision_context,
    span_precision,
    trade_required_precision,
)

# T004 fee contract: (schedule, quantity, multiplier, fill_price,
# currency_decimals) -> per-leg commission (§6.4).
FeeFn = Callable[[CommissionSchedule, Decimal, Decimal, Decimal, int], Decimal]


def _placeholder_fee(
    schedule: CommissionSchedule,
    quantity: Decimal,
    multiplier: Decimal,
    fill_price: Decimal,
    currency_decimals: int,
) -> Decimal:
    """T003 placeholder: commission is 0 until T004 implements §6.4.

    T004 replaces this by providing ``fees.calculate_fee`` with this
    exact signature; ``_default_fee_fn`` then resolves to it.
    """
    return Decimal(0)


def _default_fee_fn() -> FeeFn:
    try:
        from .fees import calculate_fee
    except ImportError:
        return _placeholder_fee
    return calculate_fee


def _default_rounding() -> RoundingFn | None:
    try:
        from .rounding import round_to_tick
    except ImportError:
        return None
    return round_to_tick


# Resolved once at import (T004 has landed): per-trade import lookups
# were measurable in the V09 profile (FIX-T011-8).
_DEFAULT_FEE_FN: FeeFn = _default_fee_fn()
_DEFAULT_ROUNDING: RoundingFn | None = _default_rounding()
_SIDE_DECIMAL = {1: Decimal(1), -1: Decimal(-1)}


def calculate_trade(
    trade: TradeInput,
    *,
    fee_fn: FeeFn | None = None,
    rounding: RoundingFn | None = None,
) -> TradeLedger:
    """Compute the full round-trip ledger for one trade (§6.5, §7.2).

    ``fee_fn=None`` resolves to ``fees.calculate_fee`` once T004 lands
    and to the zero placeholder before that. ``rounding=None`` resolves
    to ``rounding.round_to_tick`` once T004 lands and to no tick
    rounding before that; pass an identity hook to force no rounding.
    """
    validate_trade(trade)
    fee = fee_fn if fee_fn is not None else _DEFAULT_FEE_FN
    tick_rounding = rounding if rounding is not None else _DEFAULT_ROUNDING

    # Graph-sized precision (FIX-T011-6): covers intermediate product
    # tops (q*M*mid) and the cross-scale span of gross - friction, so
    # every §6 operation below is exact. Cached by trade value.
    prec = trade_required_precision(trade)
    with precision_context(prec):
        entry_price = compute_leg_price(
            trade.entry,
            trade.spread_convention,
            order_side_for(trade.side, entry=True),
            trade.quantity,
            trade.multiplier,
            tick_size=trade.tick_size,
            rounding=tick_rounding,
            field="entry",
            precision=prec,
        )
        exit_price = compute_leg_price(
            trade.exit,
            trade.spread_convention,
            order_side_for(trade.side, entry=False),
            trade.quantity,
            trade.multiplier,
            tick_size=trade.tick_size,
            rounding=tick_rounding,
            field="exit",
            precision=prec,
        )

        entry_fee = fee(
            trade.commission_entry,
            trade.quantity,
            trade.multiplier,
            entry_price.fill_price,
            trade.currency_decimals,
        )
        exit_fee = fee(
            trade.commission_exit,
            trade.quantity,
            trade.multiplier,
            exit_price.fill_price,
            trade.currency_decimals,
        )

        gross_pnl = (
            _SIDE_DECIMAL[trade.side.d]
            * trade.quantity
            * trade.multiplier
            * (trade.exit.mid_price - trade.entry.mid_price)
        )
        components = (
            entry_price.spread_cost,
            exit_price.spread_cost,
            entry_price.slippage_cost,
            exit_price.slippage_cost,
            entry_price.rounding_cost,
            exit_price.rounding_cost,
            entry_fee,
            exit_fee,
        )
        total_friction = (
            components[0]
            + components[1]
            + components[2]
            + components[3]
            + components[4]
            + components[5]
            + components[6]
            + components[7]
        )
        net_pnl = gross_pnl - total_friction
        friction_bps = (
            total_friction
            / (trade.entry.mid_price * trade.quantity * trade.multiplier)
            * Decimal(10000)
        )
        # §6.5 guards, re-measured with unbounded exact integer-pair
        # arithmetic (FIX-S01; ``prices.exact_sum_equals``, the
        # Fraction-equivalent retest for base-10 rationals): the
        # retest aligns exact integer coefficients and never rounds,
        # so it cannot share a precision underestimate with the
        # Decimal computation it checks. (The FIX-T011-6 guard
        # re-measured at prec + 60; a future precision regression
        # underestimating the span by more than 60 digits would have
        # made guard and computation wrong together — rereview2 S01.)
        # Conservation gross - net == friction AND component
        # reconciliation sum(components) == total_friction must both
        # hold exactly; if either does not, that is an internal
        # defect and no ledger may be reported.
        if not exact_ledger_reconciles(
            gross_pnl, net_pnl, total_friction, components
        ):
            raise RuntimeError(
                "internal error: conservation gross_pnl - net_pnl == "
                "total_friction or component sum == total_friction "
                "violated (§6.3/§6.5)"
            )

        # §6.6 stop ledger (P050-T005 wiring): only the call is added
        # here; all stop formulas live in stops.calculate_stop.
        stop_ledger = None
        if trade.stop is not None:
            from .stops import calculate_stop

            stop_ledger = calculate_stop(
                trade, trade.stop, fee_fn=fee, rounding=tick_rounding
            )

    return TradeLedger(
        trade_id=trade.trade_id,
        spread_convention=trade.spread_convention,
        gross_pnl=gross_pnl,
        total_friction=total_friction,
        net_pnl=net_pnl,
        friction_bps=friction_bps,
        entry_ledger=LegLedger(
            order_side=entry_price.order_side,
            mid_price=entry_price.mid_price,
            spread_per_fill_bps=entry_price.spread_per_fill_bps,
            spread_cost=entry_price.spread_cost,
            slippage_cost=entry_price.slippage_cost,
            rounding_cost=entry_price.rounding_cost,
            fill_price=entry_price.fill_price,
            commission=entry_fee,
        ),
        exit_ledger=LegLedger(
            order_side=exit_price.order_side,
            mid_price=exit_price.mid_price,
            spread_per_fill_bps=exit_price.spread_per_fill_bps,
            spread_cost=exit_price.spread_cost,
            slippage_cost=exit_price.slippage_cost,
            rounding_cost=exit_price.rounding_cost,
            fill_price=exit_price.fill_price,
            commission=exit_fee,
        ),
        stop_ledger=stop_ledger,  # §6.6, filled by stops.calculate_stop (T005).
        calculation_version=CALCULATION_VERSION,
    )


def compare_spread_conventions(
    trade: TradeInput,
    *,
    fee_fn: FeeFn | None = None,
    rounding: RoundingFn | None = None,
) -> ConventionComparison:
    """Price the same trade under both spread conventions (§8.2, §7.2).

    ``friction_delta`` is per-fill-adverse minus quote-width friction.
    Raises ``InvalidInputError`` if the trade is invalid under either
    convention (e.g. the per-fill SELL fill would be non-positive, §6.2).
    """
    quote_width = calculate_trade(
        dataclasses.replace(trade, spread_convention=SpreadConvention.QUOTE_WIDTH),
        fee_fn=fee_fn,
        rounding=rounding,
    )
    per_fill = calculate_trade(
        dataclasses.replace(trade, spread_convention=SpreadConvention.PER_FILL_ADVERSE),
        fee_fn=fee_fn,
        rounding=rounding,
    )
    with precision_context(
        span_precision((per_fill.total_friction, quote_width.total_friction), carry=2)
    ):
        friction_delta = per_fill.total_friction - quote_width.total_friction
    # Exact retest (FIX-S01): the delta must equal the unbounded
    # exact difference of the two booked frictions.
    if not exact_sum_equals(
        ((per_fill.total_friction, 1), (quote_width.total_friction, -1)),
        friction_delta,
    ):
        raise RuntimeError(
            "internal error: convention friction_delta reconciliation "
            "violated (§6.5)"
        )
    return ConventionComparison(
        trade_id=trade.trade_id,
        quote_width=quote_width,
        per_fill_adverse=per_fill,
        friction_delta=friction_delta,
    )


def calculate_batch(
    trades: Iterable[TradeInput],
    *,
    fee_fn: FeeFn | None = None,
    rounding: RoundingFn | None = None,
) -> BatchReport:
    """Aggregate per-trade ledgers into a batch report (§7.1/§7.2).

    The 10,000-trade batch limit is enforced here, in the core, so
    programmatic callers get the same bound as the io layer
    (FIX-T011-5 / F08). The ``validation_summary`` conservation
    statement is filled from a measurement over the computed rows and
    totals, never asserted unconditionally (FIX-T011-1 / F01); a
    violation raises an internal error instead of producing a report.
    """
    trade_list = list(trades)
    if len(trade_list) > MAX_BATCH_TRADES:
        raise InvalidInputError(
            "trades", f"batch exceeds the {MAX_BATCH_TRADES}-trade limit (§7.2)"
        )
    rows = tuple(calculate_trade(trade, fee_fn=fee_fn, rounding=rounding) for trade in trade_list)
    # Totals are sums only: size the Decimal precision to the span
    # over every operand (each row's P&L fields AND its eight
    # friction components), plus carry for up to 10,000 terms
    # (FIX-T011-6/8). The guard retest below is unbounded exact
    # integer-pair arithmetic (FIX-S01): it derives nothing from the
    # Decimal precision, so a precision underestimate in the totals
    # computation cannot make the guard agree with a wrong total.
    row_values: list[Decimal] = []
    for row in rows:
        entry, exit_leg = row.entry_ledger, row.exit_ledger
        row_values.extend(
            (
                row.gross_pnl,
                row.total_friction,
                row.net_pnl,
                entry.spread_cost,
                exit_leg.spread_cost,
                entry.slippage_cost,
                exit_leg.slippage_cost,
                entry.rounding_cost,
                exit_leg.rounding_cost,
                entry.commission,
                exit_leg.commission,
            )
        )
    with precision_context(span_precision(row_values)):
        totals = BatchTotals(
            gross_pnl=sum((row.gross_pnl for row in rows), Decimal(0)),
            total_friction=sum((row.total_friction for row in rows), Decimal(0)),
            net_pnl=sum((row.net_pnl for row in rows), Decimal(0)),
        )

    def _row_reconciles(row: TradeLedger) -> bool:
        entry, exit_leg = row.entry_ledger, row.exit_ledger
        components = (
            entry.spread_cost,
            exit_leg.spread_cost,
            entry.slippage_cost,
            exit_leg.slippage_cost,
            entry.rounding_cost,
            exit_leg.rounding_cost,
            entry.commission,
            exit_leg.commission,
        )
        return exact_ledger_reconciles(
            row.gross_pnl, row.net_pnl, row.total_friction, components
        )

    conserved = (
        all(_row_reconciles(row) for row in rows)
        and exact_sum_equals(
            ((totals.gross_pnl, 1), (totals.net_pnl, -1)), totals.total_friction
        )
        and exact_sum_equals(
            ((row.gross_pnl, 1) for row in rows), totals.gross_pnl
        )
        and exact_sum_equals(
            ((row.total_friction, 1) for row in rows), totals.total_friction
        )
        and exact_sum_equals(
            ((row.net_pnl, 1) for row in rows), totals.net_pnl
        )
    )
    if not conserved:
        raise RuntimeError(
            "internal error: conservation gross_pnl - net_pnl == "
            "total_friction or component reconciliation violated (§6.5)"
        )
    return BatchReport(
        schema=SCHEMA_REPORT,
        trade_count=len(rows),
        totals=totals,
        rows=rows,
        validation_summary=(
            f"calculation_version={CALCULATION_VERSION}; "
            f"{len(rows)} trade(s) calculated; per-trade conservation "
            "gross_pnl - net_pnl == total_friction and component sum "
            "== total_friction verified exactly (§6.5)"
        ),
    )


__all__ = [
    "FeeFn",
    "calculate_batch",
    "calculate_trade",
    "compare_spread_conventions",
]
