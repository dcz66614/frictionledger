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
