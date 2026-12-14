# REVIEW_PACK_09.md — P050 FrictionLedger T011 review pack 9/22

## FILE: src/frictionledger/cli.py LINES 1-164 FILE_SHA256 438b3c916d6dff1b77bb36ddbdf49cec6c5f2b22b48df9fc6995f10ceae41924 FILE_BYTES 6176

```text
"""Command-line interface for FrictionLedger (P050-T006, PROJECT_BOOK §7.3).

Subcommands::

    python -m frictionledger validate examples/FL-A.json
    python -m frictionledger calculate examples/FL-A.json --out build/FL-A.report.json
    python -m frictionledger batch examples/batch-100.json --csv build/ledger.csv --json build/report.json

Exit codes: 0 on success; 2 on any invalid input or I/O failure, with the
field-level ``INVALID_INPUT: <field>: <reason>`` message on stderr (argparse
usage errors also exit 2). A ``decimal.DecimalException`` escaping the
calculation (e.g. ``InvalidOperation``) is likewise converted to a
structured ``INVALID_INPUT`` line with exit 2, never a traceback
(FIX-T011-1 / F04). Any other internal failure (``RuntimeError`` from a
core invariant guard, ``ArithmeticError``, serialization ``ValueError``)
is converted to a structured ``INTERNAL_ERROR`` line with exit 2, never
a traceback (FIX-T011-6). Validation and calculation live in
``validation.py`` / ``core``; this module only wires files to them through
``io.json_io`` / ``io.csv_export``.
"""

from __future__ import annotations

import argparse
import sys
from decimal import DecimalException

from .io.csv_export import ledger_csv_text
from .io.json_io import (
    CALCULATION_VERSION,
    atomic_write_many,
    calculate_batch,
    decimal_str,
    export_report_json,
    load_batch_json,
    load_trade_json,
    read_json_document,
    report_to_json_text,
)
from .models import SCHEMA_BATCH
from .validation import InvalidInputError, parse_batch, parse_trade


def _cmd_validate(path: str) -> int:
    data = read_json_document(path)
    if isinstance(data, dict) and data.get("schema") == SCHEMA_BATCH:
        trades = parse_batch(data)
        print(f"OK batch trades={len(trades)}")
    else:
        trade = parse_trade(data)
        print(f"OK {trade.trade_id}")
    return 0


def _cmd_calculate(path: str, out: str | None) -> int:
    trade = load_trade_json(path)
    report = calculate_batch([trade])
    row = report.rows[0]
    print(f"trade_id={row.trade_id} spread_convention={row.spread_convention.value}")
    print(f"calculation_version={CALCULATION_VERSION} schema={report.schema}")
    print(
        f"gross_pnl={decimal_str(row.gross_pnl)} "
        f"total_friction={decimal_str(row.total_friction)} "
        f"net_pnl={decimal_str(row.net_pnl)} "
        f"friction_bps={decimal_str(row.friction_bps)}"
    )
    if row.stop_ledger is not None:
        stop = row.stop_ledger
        print(
            f"stop_anchor={stop.anchor.value} "
            f"stop_trigger_mid={decimal_str(stop.stop_trigger_mid)} "
            f"exit_fill_price={decimal_str(stop.exit_fill_price)} "
            f"net_pnl_at_stop={decimal_str(stop.net_pnl_at_stop)}"
        )
    if out is not None:
        export_report_json(report, out)
        print(f"report={out}")
    return 0


def _cmd_batch(path: str, csv_path: str | None, json_path: str | None) -> int:
    trades = load_batch_json(path)
    report = calculate_batch(trades)
    print(f"trades={report.trade_count}")
    print(f"calculation_version={CALCULATION_VERSION} schema={report.schema}")
    print(
        f"gross_pnl={decimal_str(report.totals.gross_pnl)} "
        f"total_friction={decimal_str(report.totals.total_friction)} "
        f"net_pnl={decimal_str(report.totals.net_pnl)}"
    )
    # Both exports are prepared as temp files first and only renamed
    # once every output is ready, so a failed second export cannot
    # leave a half-finished pair behind (F13).
    outputs: list[tuple[str, str]] = []
    if csv_path is not None:
        outputs.append((csv_path, ledger_csv_text(report)))
    if json_path is not None:
        outputs.append((json_path, report_to_json_text(report)))
    if outputs:
        atomic_write_many(outputs)
    if csv_path is not None:
        print(f"csv={csv_path}")
    if json_path is not None:
        print(f"json={json_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="frictionledger")
    sub = parser.add_subparsers(dest="command", required=True)

    validate_parser = sub.add_parser(
        "validate", help="validate a trade or batch JSON file (§7.2 schemas)"
    )
    validate_parser.add_argument("path")

    calculate_parser = sub.add_parser(
        "calculate", help="calculate one trade and print its friction summary"
    )
    calculate_parser.add_argument("path")
    calculate_parser.add_argument(
        "--out", default=None, help="write the frictionledger.report/v1 JSON here"
    )

    batch_parser = sub.add_parser(
        "batch", help="calculate a batch file and export ledger CSV / report JSON"
    )
    batch_parser.add_argument("path")
    batch_parser.add_argument("--csv", default=None, help="write the per-leg ledger CSV here")
    batch_parser.add_argument("--json", default=None, help="write the report JSON here")

    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            return _cmd_validate(args.path)
        if args.command == "calculate":
            return _cmd_calculate(args.path, args.out)
        if args.command == "batch":
            return _cmd_batch(args.path, args.csv, args.json)
    except InvalidInputError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except DecimalException as exc:
        print(
            f"INVALID_INPUT: calculation: decimal operation failed ({exc})",
            file=sys.stderr,
        )
        return 2
    except OSError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    except (RuntimeError, ArithmeticError, ValueError) as exc:
        # Internal-failure fallback (FIX-T011-6): a core invariant
        # guard or serialization bound must reach the user as one
        # structured line with a non-zero exit, never a traceback.
        # InvalidInputError (a ValueError) is handled above.
        print(f"INTERNAL_ERROR: calculation: {exc}", file=sys.stderr)
        return 2
    parser.error(f"unknown command {args.command!r}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
```

## FILE: src/frictionledger/core/__init__.py LINES 1-1 FILE_SHA256 e3e54e5889b466307ce599b5660383a0b5ea7888dfc3e74801a49716e8ac6250 FILE_BYTES 82

```text
"""Core calculation subpackage placeholder. Owned by P050-T003..T005 and T009."""
```

## FILE: src/frictionledger/core/fees.py LINES 1-164 FILE_SHA256 3bc4b649de6034fa5a66abc7ec3dcf8798b952b6d53daec1b830de02d7ced0f5 FILE_BYTES 6734

```text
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
```

## FILE: src/frictionledger/core/ledger.py LINES 1-426 FILE_SHA256 282c74428ad92920dd20382d129acc656910cab0d7f07c82314136ca367849ed FILE_BYTES 15472

```text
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
```
