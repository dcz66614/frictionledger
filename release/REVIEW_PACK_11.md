# REVIEW_PACK_11.md — P050 FrictionLedger T011 review pack 11/22

## FILE: src/frictionledger/core/sensitivity.py LINES 1-400 FILE_SHA256 d687db5bc9d4b4824dd61d945bd9d8ab14c3d28a3d041b0316a8cd29b30464a8 FILE_BYTES 14013

```text
"""Deterministic scenario sensitivity for FrictionLedger (P050-T009).

Implements PROJECT_BOOK §3.1 FR11 (cost scenario comparison) and §5.1
(the sensitivity figure: spread bps on one axis, slippage bps on the
other, net P&L as the value, the spread convention always labelled),
plus the §5.1 cost waterfall decomposition (Gross P&L minus each cost
line item equals Net P&L).

Discipline (plan P050-T009 completion definition: every scenario result
is recomputable through the core API):

- ``sensitivity_matrix`` contains no pricing arithmetic of its own.
  Each grid cell rebuilds the trade with both legs' ``spread_bps`` /
  ``slippage_bps`` replaced by the grid values (mid prices, quantity,
  commissions, tick size, stop rule and the spread convention are kept
  unchanged) and calls ``ledger.calculate_trade``. Changing a core
  formula therefore changes every cell automatically.
- ``waterfall_data`` only reads a computed ``TradeLedger``: it lists
  the booked cost line items as negative steps between gross and net.
  The two tick-rounding costs are combined into one step, as the
  waterfall shows rounding once (§5.1). Conservation
  ``gross + sum(steps) == net`` follows from the ledger identity
  ``gross - net == total_friction`` (§6.5).
- All values stay ``Decimal``; grid inputs accept ``Decimal`` / ``int``
  / decimal strings through ``validation.parse_decimal`` so JSON-style
  floats are rejected exactly as in trade input (§7.2).
- Output order is deterministic: axes keep the caller's input order
  (no sorting, no de-duplication), and cells are emitted row-major —
  for each slippage value in input order, for each spread value in
  input order — matching the heatmap layout (x = spread, y = slippage).
"""

from __future__ import annotations

import csv
import dataclasses
import io as _io
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal

from ..models import (
    CALCULATION_VERSION,
    MAX_SERIALIZED_DECIMAL_LENGTH,
    LegInput,
    SpreadConvention,
    TradeInput,
    TradeLedger,
)
from ..validation import InvalidInputError, parse_decimal
from .ledger import calculate_trade
from .prices import precision_context, span_precision

# Grid bounds: large enough for interactive exploration, small enough
# that every cell is a full core recomputation in well under a second.
MAX_SENSITIVITY_AXIS = 25
MAX_SENSITIVITY_CELLS = 625

# §5.1 default scenario grid shown by the UI (adjustable there).
DEFAULT_SPREAD_BPS: tuple[Decimal, ...] = (
    Decimal(0),
    Decimal(10),
    Decimal(20),
    Decimal(40),
    Decimal(80),
)
DEFAULT_SLIPPAGE_BPS: tuple[Decimal, ...] = (
    Decimal(0),
    Decimal(5),
    Decimal(10),
    Decimal(20),
)

_SPREAD_FIELD = "sensitivity.spread_bps_values"
_SLIPPAGE_FIELD = "sensitivity.slippage_bps_values"


def _decimal_text(value: Decimal) -> str:
    """Exact plain decimal string for CSV cells (never scientific).

    The expanded length is bounded like ``io.decimal_str`` (F12):
    cell values derive from validated, bounded inputs, so the cap
    only fires for Decimals built outside validation.
    """
    _sign, digits, exponent = value.as_tuple()
    expanded = max(len(digits) + max(exponent, 0), -exponent + 2) + 1
    if expanded > MAX_SERIALIZED_DECIMAL_LENGTH:
        raise ValueError(
            f"cannot serialize Decimal with expanded length {expanded} "
            f"(limit {MAX_SERIALIZED_DECIMAL_LENGTH}, §7.2 numeric bounds)"
        )
    text = format(value, "f")
    return "0" if text in ("-0", "-0.0") else text


def _parse_axis(values: Iterable[object], field: str) -> tuple[Decimal, ...]:
    """Parse one grid axis, preserving input order (determinism).

    Axis values are a programmatic API, not a JSON document: Python
    ints are exact and accepted (converted to ``Decimal`` first),
    while strings and Decimals go through ``parse_decimal`` and its
    numeric bounds. The §7.2 string-only rule governs JSON input
    documents (F09), not this in-process grid.
    """
    if isinstance(values, (str, bytes)) or not isinstance(values, Iterable):
        raise InvalidInputError(field, "grid axis must be a sequence of bps values")
    parsed = tuple(
        parse_decimal(
            Decimal(value) if isinstance(value, int) and not isinstance(value, bool) else value,
            field,
        )
        for value in values
    )
    if not parsed:
        raise InvalidInputError(field, "grid axis must contain at least one bps value")
    if len(parsed) > MAX_SENSITIVITY_AXIS:
        raise InvalidInputError(
            field,
            f"grid axis has {len(parsed)} values; the limit is "
            f"{MAX_SENSITIVITY_AXIS} per axis",
        )
    for value in parsed:
        if value < 0:
            raise InvalidInputError(field, "bps values must be >= 0 (§6.1)")
    return parsed


@dataclass(frozen=True)
class SensitivityCell:
    """One recomputed scenario: both legs priced at these bps values."""

    spread_bps: Decimal
    slippage_bps: Decimal
    gross_pnl: Decimal
    total_friction: Decimal
    net_pnl: Decimal
    friction_bps: Decimal


@dataclass(frozen=True)
class SensitivityMatrix:
    """A full spread x slippage scenario grid for one trade (FR11).

    ``cells`` is row-major: slippage values in input order form the
    rows, spread values in input order form the columns, so
    ``net_pnl_grid()[row][col]`` is the net P&L at
    ``(spread_bps_values[col], slippage_bps_values[row])``.
    """

    trade_id: str
    spread_convention: SpreadConvention
    spread_bps_values: tuple[Decimal, ...]
    slippage_bps_values: tuple[Decimal, ...]
    cells: tuple[SensitivityCell, ...]

    def cell_at(self, spread_bps: Decimal, slippage_bps: Decimal) -> SensitivityCell:
        """Return the cell for an exact (spread, slippage) grid pair."""
        for cell in self.cells:
            if cell.spread_bps == spread_bps and cell.slippage_bps == slippage_bps:
                return cell
        raise KeyError(
            f"no sensitivity cell for spread={spread_bps} slippage={slippage_bps}"
        )

    def net_pnl_grid(self) -> tuple[tuple[Decimal, ...], ...]:
        """Net P&L as rows of slippage x columns of spread (heatmap z)."""
        width = len(self.spread_bps_values)
        return tuple(
            tuple(cell.net_pnl for cell in self.cells[row * width : (row + 1) * width])
            for row in range(len(self.slippage_bps_values))
        )


def sensitivity_matrix(
    trade: TradeInput,
    spread_bps_values: Sequence[Decimal | int | str],
    slippage_bps_values: Sequence[Decimal | int | str],
) -> SensitivityMatrix:
    """Recompute ``trade`` over a spread x slippage scenario grid.

    Both legs receive the same grid spread/slippage in each cell; the
    spread convention and every other trade parameter (mids, quantity,
    multiplier, commissions, tick size, stop rule) are unchanged.
    Each cell is produced by ``calculate_trade`` — no formula is
    duplicated here — so any cell can be verified by calling the core
    API on the correspondingly replaced trade.

    Raises ``InvalidInputError`` for an empty axis, an axis longer
    than ``MAX_SENSITIVITY_AXIS``, more than ``MAX_SENSITIVITY_CELLS``
    cells, a negative or non-decimal bps value, or a grid cell whose
    spread+slippage would drive a fill non-positive (§6.2, propagated
    from ``calculate_trade``).
    """
    spreads = _parse_axis(spread_bps_values, _SPREAD_FIELD)
    slippages = _parse_axis(slippage_bps_values, _SLIPPAGE_FIELD)
    if len(spreads) * len(slippages) > MAX_SENSITIVITY_CELLS:
        raise InvalidInputError(
            "sensitivity",
            f"grid has {len(spreads) * len(slippages)} cells; the limit "
            f"is {MAX_SENSITIVITY_CELLS}",
        )

    cells: list[SensitivityCell] = []
    for slippage in slippages:
        for spread in spreads:
            scenario = dataclasses.replace(
                trade,
                entry=LegInput(
                    mid_price=trade.entry.mid_price,
                    spread_bps=spread,
                    slippage_bps=slippage,
                ),
                exit=LegInput(
                    mid_price=trade.exit.mid_price,
                    spread_bps=spread,
                    slippage_bps=slippage,
                ),
            )
            ledger = calculate_trade(scenario)
            cells.append(
                SensitivityCell(
                    spread_bps=spread,
                    slippage_bps=slippage,
                    gross_pnl=ledger.gross_pnl,
                    total_friction=ledger.total_friction,
                    net_pnl=ledger.net_pnl,
                    friction_bps=ledger.friction_bps,
                )
            )

    return SensitivityMatrix(
        trade_id=trade.trade_id,
        spread_convention=trade.spread_convention,
        spread_bps_values=spreads,
        slippage_bps_values=slippages,
        cells=tuple(cells),
    )


# --- cost waterfall (§5.1) ----------------------------------------------------


@dataclass(frozen=True)
class WaterfallItem:
    """One waterfall bar.

    ``value`` is the signed step (costs are negative); ``measure`` is
    ``"absolute"`` for the Gross bar, ``"relative"`` for cost steps and
    ``"total"`` for the Net bar; ``cumulative`` is the running P&L
    after this bar (for the Net bar it equals ``value``).
    """

    label: str
    value: Decimal
    measure: str
    cumulative: Decimal


@dataclass(frozen=True)
class WaterfallData:
    """Gross-to-net cost decomposition of one ledger (§5.1 waterfall)."""

    trade_id: str
    spread_convention: SpreadConvention
    gross_pnl: Decimal
    total_friction: Decimal
    net_pnl: Decimal
    items: tuple[WaterfallItem, ...]


def waterfall_data(ledger: TradeLedger) -> WaterfallData:
    """Decompose a ledger into waterfall steps: Gross, costs, Net.

    Step order: Gross P&L, entry spread, exit spread, entry slippage,
    exit slippage, tick rounding (both legs combined), entry
    commission, exit commission, Net P&L. Cost steps are the booked
    ledger line items negated, so the steps sum exactly to
    ``-total_friction`` and ``gross + sum(steps) == net`` (§6.5).
    """
    entry, exit_leg = ledger.entry_ledger, ledger.exit_ledger
    with precision_context(
        span_precision(
            (
                ledger.gross_pnl,
                ledger.total_friction,
                ledger.net_pnl,
                entry.spread_cost,
                entry.slippage_cost,
                entry.rounding_cost,
                entry.commission,
                exit_leg.spread_cost,
                exit_leg.slippage_cost,
                exit_leg.rounding_cost,
                exit_leg.commission,
            )
        )
    ):
        steps: tuple[tuple[str, Decimal], ...] = (
            ("Entry spread", -entry.spread_cost),
            ("Exit spread", -exit_leg.spread_cost),
            ("Entry slippage", -entry.slippage_cost),
            ("Exit slippage", -exit_leg.slippage_cost),
            (
                "Tick rounding (both legs)",
                -(entry.rounding_cost + exit_leg.rounding_cost),
            ),
            ("Entry commission", -entry.commission),
            ("Exit commission", -exit_leg.commission),
        )
        items: list[WaterfallItem] = [
            WaterfallItem(
                label="Gross P&L",
                value=ledger.gross_pnl,
                measure="absolute",
                cumulative=ledger.gross_pnl,
            )
        ]
        running = ledger.gross_pnl
        for label, value in steps:
            running += value
            items.append(
                WaterfallItem(
                    label=label, value=value, measure="relative", cumulative=running
                )
            )
        items.append(
            WaterfallItem(
                label="Net P&L",
                value=ledger.net_pnl,
                measure="total",
                cumulative=ledger.net_pnl,
            )
        )

    return WaterfallData(
        trade_id=ledger.trade_id,
        spread_convention=ledger.spread_convention,
        gross_pnl=ledger.gross_pnl,
        total_friction=ledger.total_friction,
        net_pnl=ledger.net_pnl,
        items=tuple(items),
    )


# --- export view --------------------------------------------------------------

SENSITIVITY_CSV_HEADER: tuple[str, ...] = (
    "trade_id",
    "spread_convention",
    "spread_bps",
    "slippage_bps",
    "gross_pnl",
    "total_friction",
    "net_pnl",
    "friction_bps",
    # §7.2: every output row carries the calculation version (F11).
    "calculation_version",
)


def sensitivity_csv_text(matrix: SensitivityMatrix) -> str:
    """Serialize a sensitivity matrix as CSV (exact decimal strings).

    Every row carries the spread convention so an exported grid can
    never be read under the wrong semantics (§5.2 resident labels).
    """
    buffer = _io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(SENSITIVITY_CSV_HEADER)
    for cell in matrix.cells:
        writer.writerow(
            [
                matrix.trade_id,
                matrix.spread_convention.value,
                _decimal_text(cell.spread_bps),
                _decimal_text(cell.slippage_bps),
                _decimal_text(cell.gross_pnl),
                _decimal_text(cell.total_friction),
                _decimal_text(cell.net_pnl),
                _decimal_text(cell.friction_bps),
                CALCULATION_VERSION,
            ]
        )
    return buffer.getvalue()


__all__ = [
    "DEFAULT_SLIPPAGE_BPS",
    "DEFAULT_SPREAD_BPS",
    "MAX_SENSITIVITY_AXIS",
    "MAX_SENSITIVITY_CELLS",
    "SENSITIVITY_CSV_HEADER",
    "SensitivityCell",
    "SensitivityMatrix",
    "WaterfallData",
    "WaterfallItem",
    "sensitivity_csv_text",
    "sensitivity_matrix",
    "waterfall_data",
]
```

## FILE: src/frictionledger/core/stops.py LINES 1-215 FILE_SHA256 a42ee9fed2d8c10acecad14bca59b1801e726e5809c0f5abe1614f4ae76a749e FILE_BYTES 8110

```text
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
```

## FILE: src/frictionledger/io/__init__.py LINES 1-35 FILE_SHA256 3884aed35a8f5a339deb896494970df5562534a9ed6709db0a766c5a56ddd293 FILE_BYTES 790

```text
"""I/O subpackage for FrictionLedger (P050-T006): JSON and CSV surfaces."""

from .csv_export import CSV_HEADER, export_ledger_csv, ledger_csv_text
from .json_io import (
    CALCULATION_VERSION,
    AtomicWriteError,
    MAX_FILE_BYTES,
    calculate_batch,
    decimal_str,
    export_report_json,
    load_batch_json,
    load_report_json,
    load_trade_json,
    parse_report,
    report_to_dict,
    report_to_json_text,
)

__all__ = [
    "AtomicWriteError",
    "CALCULATION_VERSION",
    "CSV_HEADER",
    "MAX_FILE_BYTES",
    "calculate_batch",
    "decimal_str",
    "export_ledger_csv",
    "export_report_json",
    "ledger_csv_text",
    "load_batch_json",
    "load_report_json",
    "load_trade_json",
    "parse_report",
    "report_to_dict",
    "report_to_json_text",
]
```

## FILE: src/frictionledger/io/csv_export.py LINES 1-73 FILE_SHA256 0a9254349d16889a4eba5bfaa2fe993dbc0f6f787498ae8f68ec6a0401a5df0e FILE_BYTES 2243

```text
"""Per-leg ledger CSV export for FrictionLedger (P050-T006).

Implements the §7.2 ``export_ledger_csv(report, path)`` API: one row per
execution leg (entry then exit for every trade), fixed header, every
``Decimal`` rendered with ``json_io.decimal_str`` so CSV and JSON outputs
agree digit for digit. Writes go through the same atomic temp-file +
``os.replace`` path as the JSON export.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path

from ..models import BatchReport, LegLedger
from .json_io import atomic_write_text, decimal_str

CSV_HEADER = (
    "trade_id",
    "leg",
    "order_side",
    "mid_price",
    "spread_per_fill_bps",
    "spread_cost",
    "slippage_cost",
    "rounding_cost",
    "fill_price",
    "commission",
    "spread_convention",
    # §7.2: every output row carries the calculation version (F11).
    "calculation_version",
)


def _leg_row(
    trade_id: str, leg_name: str, leg: LegLedger, convention: str, version: str
) -> list[str]:
    return [
        trade_id,
        leg_name,
        leg.order_side.value,
        decimal_str(leg.mid_price),
        decimal_str(leg.spread_per_fill_bps),
        decimal_str(leg.spread_cost),
        decimal_str(leg.slippage_cost),
        decimal_str(leg.rounding_cost),
        decimal_str(leg.fill_price),
        decimal_str(leg.commission),
        convention,
        version,
    ]


def ledger_csv_text(report: BatchReport) -> str:
    """Render the per-leg ledger CSV text (header + two rows per trade)."""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(CSV_HEADER)
    for row in report.rows:
        convention = row.spread_convention.value
        version = row.calculation_version
        writer.writerow(_leg_row(row.trade_id, "entry", row.entry_ledger, convention, version))
        writer.writerow(_leg_row(row.trade_id, "exit", row.exit_ledger, convention, version))
    return buffer.getvalue()


def export_ledger_csv(report: BatchReport, path: str | Path) -> None:
    """Write the per-leg ledger CSV atomically (§7.2)."""
    atomic_write_text(path, ledger_csv_text(report))


__all__ = ["CSV_HEADER", "export_ledger_csv", "ledger_csv_text"]
```
