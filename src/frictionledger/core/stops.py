"""Stop-loss trigger and net P&L at stop for FrictionLedger (P050-T005).

Implements PROJECT_BOOK §6.6. The two prices in a stop outcome are
independent quantities and are never conflated:

- ``stop_trigger_mid`` is the strategy reference price, expressed in
  mid terms: ``anchor_price * (1 - d * stop_loss_pct)`` where the anchor
  is the entry mid (``ENTRY_MID``) or the entry fill (``ENTRY_FILL``,
  which already includes entry-side spread, slippage and tick
  rounding). The trigger calculation uses no exit-leg input at all:
  changing exit spread, slippage, tick rounding or commission cannot
  move it. Under ``ENTRY_MID`` it is likewise invariant to entry-side
  costs; under ``ENTRY_FILL`` entry costs move it only through the
  entry fill.
- ``exit_fill_price`` is the simulated execution price when the stop
  triggers: the exit leg is repriced with ``stop_trigger_mid`` as its
  mid reference, applying the exit leg's spread semantics, slippage
  and adverse tick rounding (§6.1-§6.3) and its own commission (§6.4).

``net_pnl_at_stop`` charges the full round trip at the stop::

    gross_at_stop  = d * q * M * (stop_trigger_mid - entry_mid)
    net_pnl_at_stop = gross_at_stop
                      - (entry spread + entry slippage + entry rounding
                         + entry commission)
                      - (exit-at-stop spread + slippage + rounding
                         + exit commission)

so it is not simply ``-stop_loss_pct`` of notional (§8.3). Exit-at-stop
price-side costs are charged on the trigger mid, exactly as §6.3
charges a leg on its own mid.

``fee_fn=None`` / ``rounding=None`` resolve to the T004 defaults
(``fees.calculate_fee`` / ``rounding.round_to_tick``), mirroring
``ledger.calculate_trade``; the ledger passes its resolved fee and
rounding hooks through so injected variants stay consistent.

All arithmetic is ``Decimal`` under a context precision of at least 28;
no binary floating point is used anywhere in this module.
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import nullcontext
from decimal import Decimal, getcontext

from ..models import CommissionSchedule, LegInput, StopAnchor, StopLedger, StopRule, TradeInput
from ..validation import InvalidInputError, validate_trade
from .fees import calculate_fee
from .prices import (
    RoundingFn,
    compute_leg_price,
    exact_sum_equals,
    order_side_for,
    precision_context,
    stop_required_precision,
)
from .rounding import round_to_tick

# T004 fee contract, identical to ledger.FeeFn (§6.4).
FeeFn = Callable[[CommissionSchedule, Decimal, Decimal, Decimal, int], Decimal]

_SIDE_DECIMAL = {1: Decimal(1), -1: Decimal(-1)}


def _check_rule(rule: StopRule) -> None:
    if not isinstance(rule.anchor, StopAnchor):
        raise InvalidInputError("stop.anchor", "stop anchor must be ENTRY_MID or ENTRY_FILL (§6.6)")
    if not isinstance(rule.loss_pct, Decimal) or not rule.loss_pct.is_finite():
        raise InvalidInputError("stop.loss_pct", "stop_loss_pct must be a finite Decimal value (§6.6)")
    if rule.loss_pct < 0 or rule.loss_pct > Decimal("0.5"):
        raise InvalidInputError("stop.loss_pct", "stop_loss_pct must be in [0, 0.5] (§6.6)")


def calculate_stop(
    trade: TradeInput,
    rule: StopRule,
    *,
    fee_fn: FeeFn | None = None,
    rounding: RoundingFn | None = None,
) -> StopLedger:
    """Compute the stop outcome for one trade under ``rule`` (§6.6, §7.2).

    The trade's own ``stop`` field need not equal ``rule`` (the rule is
    an explicit argument); ``ledger.calculate_trade`` passes
    ``trade.stop`` when it is set. A non-positive trigger or exit fill
    raises ``InvalidInputError`` (§6.2).
    """
    validate_trade(trade)
    _check_rule(rule)
    fee = fee_fn if fee_fn is not None else calculate_fee
    tick_rounding = rounding if rounding is not None else round_to_tick

    prec = stop_required_precision(trade, rule)
    ctx = precision_context(prec) if getcontext().prec < prec else nullcontext()
    with ctx:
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
        entry_fee = fee(
            trade.commission_entry,
            trade.quantity,
            trade.multiplier,
            entry_price.fill_price,
            trade.currency_decimals,
        )

        if rule.anchor is StopAnchor.ENTRY_MID:
            anchor_price = trade.entry.mid_price
        else:
            # ENTRY_FILL: the rounded entry fill, incl. entry-side
            # spread/slippage/tick rounding (§6.6).
            anchor_price = entry_price.fill_price

        # Strategy reference trigger, in mid terms. No exit-leg input
        # (spread/slippage/tick/commission) enters this calculation.
        stop_trigger_mid = anchor_price * (1 - _SIDE_DECIMAL[trade.side.d] * rule.loss_pct)
        if stop_trigger_mid <= 0:
            raise InvalidInputError("stop.loss_pct", "stop trigger price must be > 0 (§6.6)")

        # Simulated exit at the trigger: exit-leg semantics repriced
        # with the trigger as the exit mid reference.
        exit_at_stop = LegInput(
            mid_price=stop_trigger_mid,
            spread_bps=trade.exit.spread_bps,
            slippage_bps=trade.exit.slippage_bps,
        )
        exit_price = compute_leg_price(
            exit_at_stop,
            trade.spread_convention,
            order_side_for(trade.side, entry=False),
            trade.quantity,
            trade.multiplier,
            tick_size=trade.tick_size,
            rounding=tick_rounding,
            field="exit",
            precision=prec,
        )
        exit_fee = fee(
            trade.commission_exit,
            trade.quantity,
            trade.multiplier,
            exit_price.fill_price,
            trade.currency_decimals,
        )

        gross_at_stop = (
            _SIDE_DECIMAL[trade.side.d]
            * trade.quantity
            * trade.multiplier
            * (stop_trigger_mid - trade.entry.mid_price)
        )
        entry_total = (
            entry_price.spread_cost
            + entry_price.slippage_cost
            + entry_price.rounding_cost
            + entry_fee
        )
        exit_total = (
            exit_price.spread_cost
            + exit_price.slippage_cost
            + exit_price.rounding_cost
            + exit_fee
        )
        net_pnl_at_stop = gross_at_stop - entry_total - exit_total
        # Re-measure the §6.6 identity with unbounded exact
        # integer-pair arithmetic (FIX-S01, same guard discipline as
        # the ledger): the stop net must equal gross minus every
        # booked component exactly, independently of the Decimal
        # precision used above.
        if not exact_sum_equals(
            (
                (gross_at_stop, 1),
                (entry_price.spread_cost, -1),
                (entry_price.slippage_cost, -1),
                (entry_price.rounding_cost, -1),
                (entry_fee, -1),
                (exit_price.spread_cost, -1),
                (exit_price.slippage_cost, -1),
                (exit_price.rounding_cost, -1),
                (exit_fee, -1),
            ),
            net_pnl_at_stop,
        ):
            raise RuntimeError(
                "internal error: stop net_pnl_at_stop reconciliation "
                "violated (§6.6)"
            )

    return StopLedger(
        anchor=rule.anchor,
        anchor_price=anchor_price,
        stop_trigger_mid=stop_trigger_mid,
        exit_fill_price=exit_price.fill_price,
        exit_spread_cost=exit_price.spread_cost,
        exit_slippage_cost=exit_price.slippage_cost,
        exit_rounding_cost=exit_price.rounding_cost,
        exit_commission=exit_fee,
        net_pnl_at_stop=net_pnl_at_stop,
    )


__all__ = [
    "FeeFn",
    "calculate_stop",
]
