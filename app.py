"""FrictionLedger Streamlit main interface (P050-T008).

Implements PROJECT_BOOK §5.1 (layout) and §5.2 (interaction rules):
top status bar, left input area, KPI cards, two-sided price ladder,
per-leg ledger, stop explanation with both anchors side by side, the
§8.2 spread-convention comparison, and report/ledger downloads.

Discipline:
- The UI calls only public APIs — ``parse_trade`` (via
  ``ui.components.try_build_trade``), ``calculate_trade``,
  ``compare_spread_conventions``, ``calculate_stop`` and the io
  serializers. No pricing formula is re-implemented here.
- Every result section carries the active spread-convention label.
- The stop trigger is always named "trigger reference price (mid
  basis)" and the stop execution price "simulated exit fill price";
  the two are never conflated.
- Invalid input clears the result area and shows field-level errors;
  stale results are never presented as new ones.
- Fully offline: no external requests, fonts or assets are loaded.
  Run with: streamlit run app.py --server.address 127.0.0.1
  --server.headless true
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for _candidate in (ROOT, ROOT / "src"):
    if str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))

import streamlit as st  # noqa: E402

import frictionledger  # noqa: E402
from frictionledger.core.ledger import (  # noqa: E402
    calculate_trade,
    compare_spread_conventions,
)
from frictionledger.core.sensitivity import (  # noqa: E402
    DEFAULT_SLIPPAGE_BPS,
    DEFAULT_SPREAD_BPS,
    sensitivity_matrix,
)
from frictionledger.io import CALCULATION_VERSION  # noqa: E402
from frictionledger.models import (  # noqa: E402
    SCHEMA_REPORT,
    SCHEMA_TRADE,
)
from frictionledger.validation import InvalidInputError  # noqa: E402
from ui import components as ui  # noqa: E402
from ui.charts import parse_bps_grid, sensitivity_heatmap, waterfall_chart  # noqa: E402

EXAMPLES_DIR = ROOT / "examples"

st.set_page_config(
    page_title="FrictionLedger — LOCAL / OFFLINE",
    layout="wide",
)


# --- session state -----------------------------------------------------------


def _apply_preset(name: str) -> None:
    trade = ui.load_preset_trade(name, EXAMPLES_DIR)
    state = ui.state_from_trade(trade)
    for key, value in state.items():
        st.session_state[key] = value
    st.session_state["preset_name"] = name
    st.session_state["preset_snapshot"] = ui.build_trade_dict(state)


def _on_load_preset() -> None:
    _apply_preset(st.session_state["preset_choice"])


def _on_reset() -> None:
    st.session_state["preset_choice"] = ui.DEFAULT_PRESET
    _apply_preset(ui.DEFAULT_PRESET)


if "preset_name" not in st.session_state:
    st.session_state["preset_choice"] = ui.DEFAULT_PRESET
    _apply_preset(ui.DEFAULT_PRESET)


def _current_state() -> dict[str, object]:
    return {key: st.session_state.get(key) for key in ui.STATE_KEYS}


def _is_modified(state: dict[str, object]) -> bool:
    snapshot = st.session_state.get("preset_snapshot")
    if snapshot is None:
        return False
    try:
        return ui.build_trade_dict(state) != snapshot
    except InvalidInputError:
        return True


# --- left input area (§5.1) ----------------------------------------------------

error_slots: dict[str, object] = {}

with st.sidebar:
    st.header("Inputs")

    st.selectbox(
        "Synthetic preset",
        ui.preset_names(),
        key="preset_choice",
        help="Bundled synthetic samples. Loading replaces all inputs.",
    )
    load_col, reset_col, calc_col = st.columns(3)
    load_col.button("Load preset", on_click=_on_load_preset)
    reset_col.button("Reset", on_click=_on_reset)
    calc_col.button("Calculate")
    st.caption(
        "Results also recompute automatically whenever any input "
        "changes. Decimal fields are text so values stay exact."
    )

    st.subheader("Direction")
    st.segmented_control(
        "Direction",
        ["LONG", "SHORT"],
        key="side",
        label_visibility="collapsed",
    )
    error_slots["side"] = st.empty()

    st.subheader("Contract")
    st.text_input("Trade ID", key="trade_id")
    st.text_input("Currency", key="currency")
    st.text_input("Quantity", key="quantity", help="Must be > 0.")
    st.text_input("Multiplier", key="multiplier", help="Must be > 0.")
    st.text_input(
        "Tick size",
        key="tick_size",
        help="0 disables tick rounding; otherwise fills round adversely to the tick.",
    )
    st.number_input(
        "Currency decimals",
        min_value=0,
        max_value=8,
        step=1,
        key="currency_decimals",
        help="Commission rounding and money display decimals (0-8).",
    )
    error_slots["contract"] = st.empty()

    st.subheader("Spread convention")
    st.selectbox(
        "Spread convention",
        ["QUOTE_WIDTH", "PER_FILL_ADVERSE"],
        key="spread_convention",
        label_visibility="collapsed",
    )
    st.caption(ui.convention_semantics(st.session_state["spread_convention"]))
    st.caption(ui.CONVENTION_SHARED_NOTE)
    error_slots["spread_convention"] = st.empty()

    st.subheader("Entry")
    st.text_input("Entry mid price", key="entry_mid", help="Reference mid; must be > 0.")
    st.text_input("Entry spread (bps)", key="entry_spread", help="Must be >= 0.")
    st.text_input("Entry slippage (bps)", key="entry_slippage", help="Must be >= 0.")
    error_slots["entry"] = st.empty()

    st.subheader("Exit")
    st.text_input("Exit mid price", key="exit_mid", help="Reference mid; must be > 0.")
    st.text_input("Exit spread (bps)", key="exit_spread", help="Must be >= 0.")
    st.text_input("Exit slippage (bps)", key="exit_slippage", help="Must be >= 0.")
    error_slots["exit"] = st.empty()

    st.subheader("Entry commission")
    st.text_input("Entry fixed per order", key="ce_fixed")
    st.text_input("Entry per unit", key="ce_per_unit")
    st.text_input("Entry notional rate", key="ce_notional")
    st.text_input("Entry minimum", key="ce_minimum")
    error_slots["commission_entry"] = st.empty()

    st.subheader("Exit commission")
    st.text_input("Exit fixed per order", key="cx_fixed")
    st.text_input("Exit per unit", key="cx_per_unit")
    st.text_input("Exit notional rate", key="cx_notional")
    st.text_input("Exit minimum", key="cx_minimum")
    error_slots["commission_exit"] = st.empty()

    st.subheader("Stop loss")
    st.toggle("Enable stop-loss calculation", key="stop_enabled")
    st.text_input(
        "Stop loss percent (%)",
        key="stop_loss_percent",
        help="Percent of the anchor price; 1 means 1%. Allowed range 0% to 50%.",
        disabled=not st.session_state.get("stop_enabled", False),
    )
    st.selectbox(
        "Stop anchor",
        ["ENTRY_MID", "ENTRY_FILL"],
        key="stop_anchor",
        help="ENTRY_MID anchors at the entry mid; ENTRY_FILL at the simulated entry fill.",
        disabled=not st.session_state.get("stop_enabled", False),
    )
    st.caption(
        "Both anchors are always shown side by side in the results. "
        "The trigger reference price (mid basis) is not an executed "
        "price; the simulated exit fill price applies exit-leg costs."
    )
    error_slots["stop"] = st.empty()
    error_slots["summary"] = st.empty()


def _slot_for(field: str):
    for prefix in (
        "commission_entry",
        "commission_exit",
        "spread_convention",
        "entry",
        "exit",
        "stop",
        "side",
    ):
        if field == prefix or field.startswith(prefix + "."):
            return error_slots[prefix]
    return error_slots["contract"]


# --- validate, then compute (never show stale results) -------------------------

state = _current_state()
trade, errors = ui.try_build_trade(state)

for field, reason in errors.items():
    _slot_for(field).error(f"{ui.field_label(field)}: {reason}")
if errors:
    error_slots["summary"].error(
        "Fix the highlighted field(s). No results are shown for invalid inputs."
    )

# --- top status bar (§5.1) -----------------------------------------------------

preset_name = st.session_state["preset_name"]
preset_label = preset_name + (" (modified)" if _is_modified(state) else "")
convention_now = str(state.get("spread_convention") or "")

header_left, header_right = st.columns([3, 2])
with header_left:
    st.title("FrictionLedger")
    st.caption(
        f"Version {frictionledger.__version__} · LOCAL / OFFLINE · "
        "per-leg transaction-cost ledger with explicit spread semantics"
    )
with header_right:
    st.markdown(f"**Preset / sample:** {preset_label}")
    st.markdown(f"**Trade ID:** {state.get('trade_id') or '—'}")
    st.markdown(f"**Spread convention:** {convention_now or '—'}")

st.divider()

if errors or trade is None:
    st.error(
        "Invalid inputs — the result area is cleared until every field "
        "is valid. Previous results are not shown as new results."
    )
    for field, reason in errors.items():
        st.markdown(f"- **{ui.field_label(field)}** (`{field}`): {reason}")
    st.stop()

# --- compute through the public core API ---------------------------------------

try:
    ledger = calculate_trade(trade)
except InvalidInputError as exc:
    # Calculation-time input failures (e.g. a tick-rounded fill that
    # would be non-positive, §6.2) surface as field errors, never as
    # an uncaught exception (F05).
    _slot_for(exc.field).error(f"{ui.field_label(exc.field)}: {exc.reason}")
    st.error(
        "Calculation rejected these inputs — the result area is cleared. "
        f"**{ui.field_label(exc.field)}** (`{exc.field}`): {exc.reason}"
    )
    st.stop()
currency = trade.currency
decimals = trade.currency_decimals
convention = trade.spread_convention.value

st.info(
    f"Spread convention for every figure below: **{convention}** — "
    f"{ui.convention_semantics(convention)}"
)

# KPI cards (§5.1)
st.subheader("Key figures")
kpi_cols = st.columns(4)
for col, (label, value) in zip(kpi_cols, ui.kpi_values(ledger, currency, decimals)):
    col.metric(label, value)
st.caption(
    f"Convention: {convention} · Currency: {currency} · Money shown to "
    f"{decimals} decimals (display rounding only; core values are exact). "
    "Friction bps uses the entry reference notional as its denominator."
)

# Price ladder (§5.1: Mid → Spread → Slippage → Tick rounding → Fill)
st.subheader("Price ladder (per leg)")
st.dataframe(
    ui.price_ladder_rows(trade, ledger, currency, decimals),
    hide_index=True,
    width="stretch",
)
st.caption(
    f"Convention: {convention}. The core forms the intermediate prices; "
    "each step lists the booked component (per-fill bps and currency "
    "cost) exactly as the core reports it. Fill prices are simulated."
)

# Cost waterfall (§5.1: Gross P&L minus each cost equals Net P&L)
st.subheader("Cost waterfall")
st.plotly_chart(waterfall_chart(ledger, currency=currency), width="stretch")
st.caption(
    f"Convention: {convention}. Each cost bar is a booked ledger line "
    "item (tick rounding combines both legs); the bars sum exactly to "
    "Total Friction, so Gross P&L minus Total Friction equals Net P&L."
)

# Per-leg ledger (§5.1)
st.subheader("Per-leg ledger")
st.dataframe(
    ui.ledger_table_rows(ledger, currency, decimals),
    hide_index=True,
    width="stretch",
)
st.caption(
    f"Convention: {convention}. Conservation: Gross P&L − Net P&L = "
    "Total Friction. Spread, slippage, tick rounding and commission "
    "are separate line items on each leg."
)

# Spread-convention comparison (§8.2, side by side)
st.subheader("Spread-convention comparison")
try:
    comparison = compare_spread_conventions(trade)
except InvalidInputError as exc:
    st.warning(
        "The convention comparison is unavailable for these inputs: "
        f"{ui.field_label(exc.field)} — {exc.reason}. The figures above "
        f"remain valid under {convention}."
    )
else:
    st.dataframe(
        ui.convention_comparison_rows(comparison, currency, decimals),
        hide_index=True,
        width="stretch",
    )
    st.caption(
        "Same inputs priced under both conventions. Friction difference "
        "(PER_FILL_ADVERSE − QUOTE_WIDTH): "
        f"{ui.format_money(comparison.friction_delta, currency, decimals)}. "
        "This shows the result of two different input meanings; it does "
        "not say either convention is correct for a given venue."
    )

# Stop explanation (§5.1 stop card, §5.2 both anchors)
if trade.stop is not None and ledger.stop_ledger is not None:
    st.subheader("Stop-loss explanation")
    selected = trade.stop.anchor
    # The selected anchor's result comes from calculate_trade above;
    # the other anchor is a comparison whose failure degrades to
    # "对照不可用" instead of interrupting the selected result (F06).
    by_anchor, unavailable = ui.stop_anchor_results(trade, ledger.stop_ledger)
    for anchor, reason in unavailable.items():
        st.warning(f"对照不可用：{anchor.value} — {reason}")
    st.dataframe(
        ui.stop_comparison_rows(by_anchor, selected, currency, decimals, unavailable),
        hide_index=True,
        width="stretch",
    )
    st.caption(
        f"Convention: {convention} · Stop loss: "
        f"{ui.fraction_to_percent_str(trade.stop.loss_pct)}% · Selected "
        f"anchor: {selected.value}. Both anchors are shown for "
        "comparison; switching the anchor updates the selected column."
    )
    st.markdown(ui.STOP_WORDING_NOTE)
else:
    st.subheader("Stop-loss explanation")
    st.markdown(
        "Stop-loss calculation is off. Enable it in the left panel to "
        "see the trigger reference price (mid basis), the simulated "
        "exit fill price and the net P&L at stop for both anchors."
    )

# Scenario sensitivity (§5.1 heatmap, FR11): both legs share each grid
# value; every cell is recomputed by the core API.
st.subheader("Scenario sensitivity")
sens_spread_col, sens_slippage_col = st.columns(2)
sens_spread_col.text_input(
    "Sensitivity spread values (bps, both legs)",
    value=",".join(str(value) for value in DEFAULT_SPREAD_BPS),
    key="sens_spread_bps",
    help="Comma-separated spread inputs applied to both legs in each scenario.",
)
sens_slippage_col.text_input(
    "Sensitivity slippage values (bps, both legs)",
    value=",".join(str(value) for value in DEFAULT_SLIPPAGE_BPS),
    key="sens_slippage_bps",
    help="Comma-separated slippage values applied to both legs in each scenario.",
)
try:
    sens_matrix = sensitivity_matrix(
        trade,
        parse_bps_grid(
            st.session_state["sens_spread_bps"], "sensitivity.spread_bps_values"
        ),
        parse_bps_grid(
            st.session_state["sens_slippage_bps"], "sensitivity.slippage_bps_values"
        ),
    )
except InvalidInputError as exc:
    st.error(
        "Sensitivity grid rejected: "
        f"{ui.field_label(exc.field)} — {exc.reason}. The results above "
        f"remain valid under {convention}."
    )
else:
    st.plotly_chart(
        sensitivity_heatmap(sens_matrix, currency=currency), width="stretch"
    )
    st.dataframe(
        [
            {
                "Spread input (both legs)": ui.format_bps(cell.spread_bps),
                "Slippage (both legs)": ui.format_bps(cell.slippage_bps),
                "Total friction": ui.format_money(
                    cell.total_friction, currency, decimals
                ),
                "Net P&L": ui.format_money(cell.net_pnl, currency, decimals),
                "Friction bps": ui.format_bps(cell.friction_bps),
            }
            for cell in sens_matrix.cells
        ],
        hide_index=True,
        width="stretch",
    )
    st.caption(
        f"Convention: {convention}. Each cell replaces the spread and "
        "slippage of both legs with the grid values and recomputes the "
        "trade through the core API; mid prices, commissions, tick size "
        "and the stop rule are unchanged. Colour and labels show net P&L."
    )

# --- downloads + footer (§5.1) ---------------------------------------------------

st.divider()
st.subheader("Downloads")
report_text, ledger_text = ui.report_downloads(trade)
download_left, download_right = st.columns(2)
download_left.download_button(
    "Download report.json",
    data=report_text,
    file_name="report.json",
    mime="application/json",
)
download_right.download_button(
    "Download ledger.csv",
    data=ledger_text,
    file_name="ledger.csv",
    mime="text/csv",
)
st.caption(
    f"Convention: {convention}. Both files carry the spread convention "
    "with every result (report.json per trade row, ledger.csv per leg "
    "row), so exported figures keep their semantics. Files are "
    "generated only when a download button is clicked; nothing is "
    "written to your folders automatically."
)

st.divider()
st.caption(
    f"Input schema: {SCHEMA_TRADE} · Report schema: {SCHEMA_REPORT} · "
    f"Calculation version: {CALCULATION_VERSION} · Sample ID: "
    f"{trade.trade_id} · Preset: {preset_label}"
)
st.caption(
    "Precision: all money math uses Decimal arithmetic in the core "
    "(context precision at least 28); no binary floating point is used. "
    "Displayed money is rounded to the currency decimals for reading; "
    "downloaded files carry exact decimal strings."
)
st.caption(
    "Offline: this app runs entirely on this machine and makes no "
    "network requests. Simulated fill prices are model outputs, not "
    "market executions."
)
