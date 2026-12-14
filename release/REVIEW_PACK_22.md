# REVIEW_PACK_22.md — P050 FrictionLedger T011 review pack 22/22

## FILE: ui/components.py LINES 1-679 FILE_SHA256 0d46e31e0b6158ccabb65cc7d4ad7d62c6933d334c82df93c79a2091ab39d583 FILE_BYTES 25614

```text
"""Pure UI helpers for FrictionLedger (P050-T008).

Everything in this module is a pure function over plain data (strings,
Decimals and core model objects). It deliberately imports no Streamlit
symbols so the helpers can be unit-tested without a Streamlit runtime
(``tests/unit/test_ui_helpers.py``); ``app.py`` owns all rendering.

Formula discipline (PROJECT_BOOK §5.2, plan P050-T008 completion
definition): the UI never re-implements core pricing. Inputs are handed
to ``validation.parse_trade`` for field-level validation, results come
from ``core.ledger.calculate_trade`` /
``core.ledger.compare_spread_conventions`` / ``core.stops.calculate_stop``
(called from ``app.py``), and downloads are serialized by the ``io``
package. The only arithmetic here is display formatting (fixed-decimal
money rendering) and the percent/fraction unit conversion for the stop
input field; neither computes a price, a cost or a P&L figure.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from frictionledger.core.fees import round_currency
from frictionledger.core.stops import calculate_stop
from frictionledger.io import (
    calculate_batch as _io_calculate_batch,
    decimal_str,
    ledger_csv_text,
    load_trade_json,
    report_to_json_text,
)
from frictionledger.models import (
    SCHEMA_TRADE,
    ConventionComparison,
    StopAnchor,
    StopLedger,
    StopRule,
    TradeInput,
    TradeLedger,
)
from frictionledger.validation import InvalidInputError, parse_decimal, parse_trade

# --- presets -----------------------------------------------------------------

PRESET_FILES: dict[str, str] = {
    "FL-A": "FL-A.json",
    "FL-B": "FL-B.json",
    "FL-C": "FL-C.json",
    "FL-D-stop": "FL-D-stop.json",
}

DEFAULT_PRESET = "FL-A"


def preset_names() -> list[str]:
    """Preset names offered by the Load preset control (§5.1)."""
    return list(PRESET_FILES)


def load_preset_trade(name: str, examples_dir: str | Path) -> TradeInput:
    """Load a bundled synthetic preset through the io loader (§7.2)."""
    return load_trade_json(Path(examples_dir) / PRESET_FILES[name])


# --- widget state <-> trade dict ---------------------------------------------
#
# Widget state is a flat dict of strings (plus ``currency_decimals`` as int
# and ``stop_enabled`` as bool). Decimal fields stay as text end to end so
# no binary float ever becomes an authoritative value (§7.2).

STATE_KEYS: tuple[str, ...] = (
    "trade_id",
    "currency",
    "side",
    "quantity",
    "multiplier",
    "tick_size",
    "currency_decimals",
    "spread_convention",
    "entry_mid",
    "entry_spread",
    "entry_slippage",
    "exit_mid",
    "exit_spread",
    "exit_slippage",
    "ce_fixed",
    "ce_per_unit",
    "ce_notional",
    "ce_minimum",
    "cx_fixed",
    "cx_per_unit",
    "cx_notional",
    "cx_minimum",
    "stop_enabled",
    "stop_loss_percent",
    "stop_anchor",
)


def _shift_exponent(value: Decimal, delta: int) -> Decimal:
    """Multiply by ``10**delta`` as a pure exponent shift (FIX-T011-7).

    Rebuilding the Decimal from its tuple with an adjusted exponent
    is context-free: unlike ``value / 100``, ``value * 100`` or even
    ``scaleb`` (which rounds to the ambient context precision), it
    preserves every coefficient digit at any width, so a 29+-digit
    percent round-trips exactly.
    """
    sign, digits, exponent = value.as_tuple()
    return Decimal((sign, digits, exponent + delta))


def percent_to_fraction_str(percent_text: str) -> str:
    """Convert a stop-loss percent input (``"1"`` means 1%) to a fraction string.

    Input-unit conversion only: the core stop rule stores ``loss_pct`` as a
    fraction in [0, 0.5] (§6.6) while the panel asks for a percent (§5.1).
    Parsing reuses the core decimal parser so malformed text fails with the
    same field-level error the core would raise. The conversion itself is
    a pure exponent shift, exact at any digit width (FIX-T011-7 / R02).
    """
    percent = parse_decimal(percent_text, "stop.loss_pct")
    return decimal_str(_shift_exponent(percent, -2))


def fraction_to_percent_str(fraction: Decimal) -> str:
    """Render a core stop fraction as a bare percent number string (display).

    Pure exponent shift (FIX-T011-7): exact at any digit width.
    """
    return decimal_str(_shift_exponent(fraction, 2))


def state_from_trade(trade: TradeInput) -> dict[str, object]:
    """Flatten a TradeInput into widget state (preset loading / reset)."""
    stop = trade.stop
    return {
        "trade_id": trade.trade_id,
        "currency": trade.currency,
        "side": trade.side.value,
        "quantity": decimal_str(trade.quantity),
        "multiplier": decimal_str(trade.multiplier),
        "tick_size": decimal_str(trade.tick_size),
        "currency_decimals": trade.currency_decimals,
        "spread_convention": trade.spread_convention.value,
        "entry_mid": decimal_str(trade.entry.mid_price),
        "entry_spread": decimal_str(trade.entry.spread_bps),
        "entry_slippage": decimal_str(trade.entry.slippage_bps),
        "exit_mid": decimal_str(trade.exit.mid_price),
        "exit_spread": decimal_str(trade.exit.spread_bps),
        "exit_slippage": decimal_str(trade.exit.slippage_bps),
        "ce_fixed": decimal_str(trade.commission_entry.fixed_per_order),
        "ce_per_unit": decimal_str(trade.commission_entry.per_unit),
        "ce_notional": decimal_str(trade.commission_entry.notional_rate),
        "ce_minimum": decimal_str(trade.commission_entry.minimum),
        "cx_fixed": decimal_str(trade.commission_exit.fixed_per_order),
        "cx_per_unit": decimal_str(trade.commission_exit.per_unit),
        "cx_notional": decimal_str(trade.commission_exit.notional_rate),
        "cx_minimum": decimal_str(trade.commission_exit.minimum),
        "stop_enabled": stop is not None,
        "stop_loss_percent": fraction_to_percent_str(stop.loss_pct) if stop else "1",
        "stop_anchor": stop.anchor.value if stop else StopAnchor.ENTRY_MID.value,
    }


def _text(state: dict[str, object], key: str) -> str:
    value = state.get(key, "")
    return value.strip() if isinstance(value, str) else str(value)


def build_trade_dict(state: dict[str, object]) -> dict:
    """Build a ``frictionledger.trade/v1`` dict from widget state.

    Raises ``InvalidInputError`` (field ``stop.loss_pct``) only for a
    malformed stop percent; every other field is passed through as text
    for ``parse_trade`` to validate, so the core remains the single
    source of validation truth.
    """
    data: dict = {
        "schema": SCHEMA_TRADE,
        "trade_id": _text(state, "trade_id"),
        "currency": _text(state, "currency"),
        "side": _text(state, "side"),
        "quantity": _text(state, "quantity"),
        "multiplier": _text(state, "multiplier"),
        "spread_convention": _text(state, "spread_convention"),
        "entry": {
            "mid_price": _text(state, "entry_mid"),
            "spread_bps": _text(state, "entry_spread"),
            "slippage_bps": _text(state, "entry_slippage"),
        },
        "exit": {
            "mid_price": _text(state, "exit_mid"),
            "spread_bps": _text(state, "exit_spread"),
            "slippage_bps": _text(state, "exit_slippage"),
        },
        "commission_entry": {
            "fixed_per_order": _text(state, "ce_fixed"),
            "per_unit": _text(state, "ce_per_unit"),
            "notional_rate": _text(state, "ce_notional"),
            "minimum": _text(state, "ce_minimum"),
        },
        "commission_exit": {
            "fixed_per_order": _text(state, "cx_fixed"),
            "per_unit": _text(state, "cx_per_unit"),
            "notional_rate": _text(state, "cx_notional"),
            "minimum": _text(state, "cx_minimum"),
        },
        "tick_size": _text(state, "tick_size"),
        "currency_decimals": int(state.get("currency_decimals", 2)),  # type: ignore[arg-type]
    }
    if state.get("stop_enabled"):
        data["stop"] = {
            "loss_pct": percent_to_fraction_str(_text(state, "stop_loss_percent")),
            "anchor": _text(state, "stop_anchor"),
        }
    return data


def try_build_trade(
    state: dict[str, object],
) -> tuple[TradeInput | None, dict[str, str]]:
    """Validate widget state via the core parser.

    Returns ``(trade, {})`` on success and ``(None, {field: reason})`` on
    failure. The caller must clear any previous results when errors are
    returned (§5.2: never present stale results as new ones).
    """
    side = state.get("side")
    if side not in ("LONG", "SHORT"):
        return None, {"side": "select a direction (LONG or SHORT)"}
    try:
        return parse_trade(build_trade_dict(state)), {}
    except InvalidInputError as exc:
        return None, {exc.field: exc.reason}


# --- field labels for error display ------------------------------------------

FIELD_LABELS: dict[str, str] = {
    "trade_id": "Trade ID",
    "currency": "Currency",
    "side": "Direction",
    "quantity": "Quantity",
    "multiplier": "Multiplier",
    "tick_size": "Tick size",
    "currency_decimals": "Currency decimals",
    "spread_convention": "Spread convention",
    "entry.mid_price": "Entry mid price",
    "entry.spread_bps": "Entry spread (bps)",
    "entry.slippage_bps": "Entry slippage (bps)",
    "entry": "Entry leg",
    "exit.mid_price": "Exit mid price",
    "exit.spread_bps": "Exit spread (bps)",
    "exit.slippage_bps": "Exit slippage (bps)",
    "exit": "Exit leg",
    "commission_entry.fixed_per_order": "Entry commission — fixed per order",
    "commission_entry.per_unit": "Entry commission — per unit",
    "commission_entry.notional_rate": "Entry commission — notional rate",
    "commission_entry.minimum": "Entry commission — minimum",
    "commission_exit.fixed_per_order": "Exit commission — fixed per order",
    "commission_exit.per_unit": "Exit commission — per unit",
    "commission_exit.notional_rate": "Exit commission — notional rate",
    "commission_exit.minimum": "Exit commission — minimum",
    "stop.loss_pct": "Stop loss percent",
    "stop.anchor": "Stop anchor",
}


def field_label(field: str) -> str:
    """Human label for a dotted core field path (falls back to the path)."""
    return FIELD_LABELS.get(field, field)


# --- resident semantics text (§5.2 labels) ------------------------------------

CONVENTION_SEMANTICS: dict[str, str] = {
    "QUOTE_WIDTH": (
        "QUOTE_WIDTH — the spread input is the full bid-ask quote width. "
        "Each fill (entry and exit) is charged half of that width, so a "
        "flat round trip pays about one full width in spread cost."
    ),
    "PER_FILL_ADVERSE": (
        "PER_FILL_ADVERSE — the spread input is the adverse spread cost "
        "of a single fill. Each fill (entry and exit) is charged the full "
        "input, so a flat round trip pays about twice the input rate in "
        "spread cost."
    ),
}

CONVENTION_SHARED_NOTE = (
    "The two conventions are different input meanings, not two displays "
    "of one number. Check which definition your venue or backtest engine "
    "uses before comparing figures."
)

STOP_WORDING_NOTE = (
    "The trigger reference price (mid basis) is a strategy reference "
    "expressed in mid terms. It is not an exchange trigger definition "
    "and it is not an executed price. The simulated exit fill price is "
    "what the exit leg would pay at that reference after exit spread, "
    "slippage, tick rounding and commission, so the net P&L at stop is "
    "not simply the stop percent of notional."
)


def convention_semantics(convention: str) -> str:
    """Resident semantics line for one spread convention (§5.1/§5.2)."""
    return CONVENTION_SEMANTICS.get(convention, convention)


def anchor_basis_text(anchor: StopAnchor) -> str:
    """What the stop percent is measured from, per anchor (§6.6)."""
    if anchor is StopAnchor.ENTRY_MID:
        return (
            "Entry mid price — entry-side spread, slippage and tick "
            "rounding do not move the trigger reference price"
        )
    return (
        "Entry fill price (simulated entry execution price) — entry-side "
        "spread, slippage and tick rounding move the trigger reference price"
    )


# --- Decimal display formatting (presentation only) ---------------------------


def format_money(value: Decimal, currency: str, decimals: int) -> str:
    """Fixed-decimal money string, e.g. ``-4.00 USD``.

    Display rounding only (ROUND_HALF_UP to the currency decimals); the
    core value stays exact and downloads carry exact decimal strings.
    The quantize goes through the core ``round_currency`` helper, whose
    precision widens with the amount, so a large value formats instead
    of raising ``InvalidOperation`` (FIX-T011-1 / F04).
    """
    rounded = round_currency(value, decimals)
    return f"{rounded:,.{decimals}f} {currency}"


def format_price(value: Decimal) -> str:
    """Exact price string (normalized decimal, no display rounding)."""
    return decimal_str(value)


def format_bps(value: Decimal) -> str:
    """Basis-point string with its unit always attached (§5.3)."""
    return f"{decimal_str(value)} bps"


# --- result table builders (core outputs only, no recomputation) --------------


def kpi_values(
    ledger: TradeLedger, currency: str, decimals: int
) -> list[tuple[str, str]]:
    """The four KPI cards of §5.1, in display order."""
    return [
        ("Gross P&L", format_money(ledger.gross_pnl, currency, decimals)),
        ("Total Friction", format_money(ledger.total_friction, currency, decimals)),
        ("Net P&L", format_money(ledger.net_pnl, currency, decimals)),
        ("Friction bps", format_bps(ledger.friction_bps)),
    ]


def ledger_table_rows(
    ledger: TradeLedger, currency: str, decimals: int
) -> list[dict[str, str]]:
    """Per-leg ledger rows: Entry then Exit (§5.1 per-leg ledger table)."""
    rows: list[dict[str, str]] = []
    for leg_name, leg in (
        ("Entry", ledger.entry_ledger),
        ("Exit", ledger.exit_ledger),
    ):
        rows.append(
            {
                "Leg": leg_name,
                "Order side": leg.order_side.value,
                "Mid price": format_price(leg.mid_price),
                "Spread per fill": format_bps(leg.spread_per_fill_bps),
                "Spread cost": format_money(leg.spread_cost, currency, decimals),
                "Slippage cost": format_money(leg.slippage_cost, currency, decimals),
                "Tick rounding cost": format_money(
                    leg.rounding_cost, currency, decimals
                ),
                "Fill price (simulated)": format_price(leg.fill_price),
                "Commission": format_money(leg.commission, currency, decimals),
            }
        )
    return rows


def price_ladder_rows(
    trade: TradeInput, ledger: TradeLedger, currency: str, decimals: int
) -> list[dict[str, str]]:
    """Two-sided price ladder: Mid, Spread, Slippage, Tick rounding, Fill.

    The core forms the intermediate prices; this table lists each booked
    component exactly as the core reports it (per-fill bps and currency
    cost), so the UI performs no price arithmetic of its own.
    """

    def spread_cell(leg) -> str:
        return (
            f"{format_bps(leg.spread_per_fill_bps)} per fill · "
            f"cost {format_money(leg.spread_cost, currency, decimals)}"
        )

    def slippage_cell(leg, leg_input) -> str:
        return (
            f"{format_bps(leg_input.slippage_bps)} · "
            f"cost {format_money(leg.slippage_cost, currency, decimals)}"
        )

    def rounding_cell(leg) -> str:
        if trade.tick_size == 0:
            return "no tick rounding (tick size 0) · cost " + format_money(
                leg.rounding_cost, currency, decimals
            )
        return (
            "adverse tick rounding · cost "
            + format_money(leg.rounding_cost, currency, decimals)
        )

    entry, exit_leg = ledger.entry_ledger, ledger.exit_ledger
    return [
        {
            "Step": "1 · Mid price (reference)",
            "Entry": format_price(entry.mid_price),
            "Exit": format_price(exit_leg.mid_price),
        },
        {
            "Step": "2 · Spread component",
            "Entry": spread_cell(entry),
            "Exit": spread_cell(exit_leg),
        },
        {
            "Step": "3 · Slippage component",
            "Entry": slippage_cell(entry, trade.entry),
            "Exit": slippage_cell(exit_leg, trade.exit),
        },
        {
            "Step": "4 · Tick rounding",
            "Entry": rounding_cell(entry),
            "Exit": rounding_cell(exit_leg),
        },
        {
            "Step": "5 · Fill price (simulated)",
            "Entry": format_price(entry.fill_price),
            "Exit": format_price(exit_leg.fill_price),
        },
    ]


def convention_comparison_rows(
    comparison: ConventionComparison, currency: str, decimals: int
) -> list[dict[str, str]]:
    """Side-by-side QUOTE_WIDTH vs PER_FILL_ADVERSE results (§8.2)."""
    quote, per_fill = comparison.quote_width, comparison.per_fill_adverse

    def row(item: str, quote_text: str, per_fill_text: str) -> dict[str, str]:
        return {
            "Item": item,
            "QUOTE_WIDTH": quote_text,
            "PER_FILL_ADVERSE": per_fill_text,
        }

    return [
        row(
            "Gross P&L",
            format_money(quote.gross_pnl, currency, decimals),
            format_money(per_fill.gross_pnl, currency, decimals),
        ),
        row(
            "Total friction",
            format_money(quote.total_friction, currency, decimals),
            format_money(per_fill.total_friction, currency, decimals),
        ),
        row(
            "Net P&L",
            format_money(quote.net_pnl, currency, decimals),
            format_money(per_fill.net_pnl, currency, decimals),
        ),
        row(
            "Friction bps",
            format_bps(quote.friction_bps),
            format_bps(per_fill.friction_bps),
        ),
        row(
            "Entry spread per fill",
            format_bps(quote.entry_ledger.spread_per_fill_bps),
            format_bps(per_fill.entry_ledger.spread_per_fill_bps),
        ),
        row(
            "Exit spread per fill",
            format_bps(quote.exit_ledger.spread_per_fill_bps),
            format_bps(per_fill.exit_ledger.spread_per_fill_bps),
        ),
        row(
            "Entry fill price (simulated)",
            format_price(quote.entry_ledger.fill_price),
            format_price(per_fill.entry_ledger.fill_price),
        ),
        row(
            "Exit fill price (simulated)",
            format_price(quote.exit_ledger.fill_price),
            format_price(per_fill.exit_ledger.fill_price),
        ),
    ]


def stop_anchor_results(
    trade: TradeInput,
    selected_stop: StopLedger,
) -> tuple[dict[StopAnchor, StopLedger | None], dict[StopAnchor, str]]:
    """Stop results for both anchors, with the comparison isolated (F06).

    The selected anchor's result is the one ``calculate_trade`` already
    produced (``selected_stop``); it is the primary result and is never
    recomputed. The other anchor is a comparison only: if its
    calculation fails (e.g. its exit fill would round to zero), the
    failure is captured as an unavailable reason instead of
    interrupting the selected result.
    """
    if trade.stop is None:
        raise ValueError("stop_anchor_results requires a trade with a stop rule")
    selected = trade.stop.anchor
    by_anchor: dict[StopAnchor, StopLedger | None] = {selected: selected_stop}
    unavailable: dict[StopAnchor, str] = {}
    for anchor in (StopAnchor.ENTRY_MID, StopAnchor.ENTRY_FILL):
        if anchor is selected:
            continue
        try:
            by_anchor[anchor] = calculate_stop(
                trade, StopRule(loss_pct=trade.stop.loss_pct, anchor=anchor)
            )
        except InvalidInputError as exc:
            by_anchor[anchor] = None
            unavailable[anchor] = f"{field_label(exc.field)} — {exc.reason}"
    return by_anchor, unavailable


def stop_comparison_rows(
    by_anchor: dict[StopAnchor, StopLedger | None],
    selected: StopAnchor,
    currency: str,
    decimals: int,
    unavailable: dict[StopAnchor, str] | None = None,
) -> list[dict[str, str]]:
    """Both stop anchors side by side (§5.2 comparison, §8.3).

    Trigger and fill stay in separate, explicitly named rows: the trigger
    is a mid-basis reference, the fill is the simulated exit execution
    price at that reference. An anchor whose comparison calculation
    failed renders as "对照不可用：<reason>" in its column (F06); the
    selected anchor's column always carries its computed values.
    """
    mid_stop = by_anchor.get(StopAnchor.ENTRY_MID)
    fill_stop = by_anchor.get(StopAnchor.ENTRY_FILL)
    unavailable = unavailable or {}

    def unavailable_text(anchor: StopAnchor) -> str:
        reason = unavailable.get(anchor)
        return f"对照不可用：{reason}" if reason else "对照不可用"

    def price_cell(stop: StopLedger | None, anchor: StopAnchor, value) -> str:
        return format_price(value) if stop is not None else unavailable_text(anchor)

    def money_cell(stop: StopLedger | None, anchor: StopAnchor, value) -> str:
        return (
            format_money(value, currency, decimals)
            if stop is not None
            else unavailable_text(anchor)
        )

    def header(anchor: StopAnchor) -> str:
        suffix = " (selected)" if anchor is selected else ""
        return f"{anchor.value}{suffix}"

    def row(item: str, mid_text: str, fill_text: str) -> dict[str, str]:
        return {
            "Item": item,
            header(StopAnchor.ENTRY_MID): mid_text,
            header(StopAnchor.ENTRY_FILL): fill_text,
        }

    return [
        row(
            "Anchor basis",
            anchor_basis_text(StopAnchor.ENTRY_MID),
            anchor_basis_text(StopAnchor.ENTRY_FILL),
        ),
        row(
            "Anchor price",
            price_cell(mid_stop, StopAnchor.ENTRY_MID, mid_stop.anchor_price if mid_stop else None),
            price_cell(fill_stop, StopAnchor.ENTRY_FILL, fill_stop.anchor_price if fill_stop else None),
        ),
        row(
            "Trigger reference price (mid basis)",
            price_cell(mid_stop, StopAnchor.ENTRY_MID, mid_stop.stop_trigger_mid if mid_stop else None),
            price_cell(fill_stop, StopAnchor.ENTRY_FILL, fill_stop.stop_trigger_mid if fill_stop else None),
        ),
        row(
            "Simulated exit fill price",
            price_cell(mid_stop, StopAnchor.ENTRY_MID, mid_stop.exit_fill_price if mid_stop else None),
            price_cell(fill_stop, StopAnchor.ENTRY_FILL, fill_stop.exit_fill_price if fill_stop else None),
        ),
        row(
            "Exit spread cost at stop",
            money_cell(mid_stop, StopAnchor.ENTRY_MID, mid_stop.exit_spread_cost if mid_stop else None),
            money_cell(fill_stop, StopAnchor.ENTRY_FILL, fill_stop.exit_spread_cost if fill_stop else None),
        ),
        row(
            "Exit slippage cost at stop",
            money_cell(mid_stop, StopAnchor.ENTRY_MID, mid_stop.exit_slippage_cost if mid_stop else None),
            money_cell(fill_stop, StopAnchor.ENTRY_FILL, fill_stop.exit_slippage_cost if fill_stop else None),
        ),
        row(
            "Exit tick rounding cost at stop",
            money_cell(mid_stop, StopAnchor.ENTRY_MID, mid_stop.exit_rounding_cost if mid_stop else None),
            money_cell(fill_stop, StopAnchor.ENTRY_FILL, fill_stop.exit_rounding_cost if fill_stop else None),
        ),
        row(
            "Exit commission at stop",
            money_cell(mid_stop, StopAnchor.ENTRY_MID, mid_stop.exit_commission if mid_stop else None),
            money_cell(fill_stop, StopAnchor.ENTRY_FILL, fill_stop.exit_commission if fill_stop else None),
        ),
        row(
            "Net P&L at stop",
            money_cell(mid_stop, StopAnchor.ENTRY_MID, mid_stop.net_pnl_at_stop if mid_stop else None),
            money_cell(fill_stop, StopAnchor.ENTRY_FILL, fill_stop.net_pnl_at_stop if fill_stop else None),
        ),
    ]


# --- downloads (io serializers; nothing is written to disk here) ---------------


def report_downloads(trade: TradeInput) -> tuple[str, str]:
    """Return ``(report.json text, ledger.csv text)`` for one trade.

    Serialization is delegated to the io package (§7.2); the texts are
    handed to ``st.download_button`` so a file is produced only when the
    user clicks (§5.1 export area).
    """
    report = _io_calculate_batch([trade])
    return report_to_json_text(report), ledger_csv_text(report)


__all__ = [
    "CONVENTION_SEMANTICS",
    "CONVENTION_SHARED_NOTE",
    "DEFAULT_PRESET",
    "FIELD_LABELS",
    "PRESET_FILES",
    "STATE_KEYS",
    "STOP_WORDING_NOTE",
    "anchor_basis_text",
    "build_trade_dict",
    "convention_comparison_rows",
    "convention_semantics",
    "field_label",
    "format_bps",
    "format_money",
    "format_price",
    "fraction_to_percent_str",
    "kpi_values",
    "ledger_table_rows",
    "load_preset_trade",
    "percent_to_fraction_str",
    "preset_names",
    "price_ladder_rows",
    "report_downloads",
    "state_from_trade",
    "stop_anchor_results",
    "stop_comparison_rows",
    "try_build_trade",
]
```
