"""UI helper and Streamlit smoke tests for FrictionLedger (P050-T008).

Covers PROJECT_BOOK §5.1/§5.2 and the T008 completion definition:
- pure helpers in ``ui/components.py`` (input-dict building, Decimal
  display formatting, ledger/ladder/comparison/stop row building);
- source scans proving the UI copies no core formula (no bps
  denominator constant or price arithmetic in ``app.py`` /
  ``ui/components.py``), calls only the public APIs, keeps the
  convention label resident, and never conflates the stop trigger
  reference price with a fill price;
- Streamlit ``AppTest`` smoke runs: default FL-A load shows the §8.1
  KPIs (friction 4, net -4), invalid input clears the results, the
  stop panel shows both anchors, and downloads are offered;
- the offline Streamlit config (127.0.0.1, headless, no usage stats).
"""

from __future__ import annotations

import json
import re
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from frictionledger.core.ledger import calculate_trade, compare_spread_conventions
from frictionledger.core.stops import calculate_stop
from frictionledger.models import StopAnchor, StopRule
from frictionledger.validation import parse_trade
from ui import components as ui

EXAMPLES = ROOT / "examples"


def fla_state() -> dict[str, object]:
    return ui.state_from_trade(ui.load_preset_trade("FL-A", EXAMPLES))


def fla_trade():
    return ui.load_preset_trade("FL-A", EXAMPLES)


# --- state / dict building -----------------------------------------------------


def test_preset_names_cover_fl_a_to_fl_d_stop():
    assert ui.preset_names() == ["FL-A", "FL-B", "FL-C", "FL-D-stop"]
    for name in ui.preset_names():
        trade = ui.load_preset_trade(name, EXAMPLES)
        assert trade.trade_id == name


def test_build_trade_dict_round_trips_through_parse_trade():
    trade, errors = ui.try_build_trade(fla_state())
    assert errors == {}
    assert trade is not None
    assert trade.trade_id == "FL-A"
    assert trade.quantity == Decimal("10")
    assert trade.stop is None


def test_build_trade_dict_includes_stop_only_when_enabled():
    state = fla_state()
    assert "stop" not in ui.build_trade_dict(state)
    state["stop_enabled"] = True
    state["stop_loss_percent"] = "1"
    state["stop_anchor"] = "ENTRY_FILL"
    data = ui.build_trade_dict(state)
    assert data["stop"] == {"loss_pct": "0.01", "anchor": "ENTRY_FILL"}
    trade, errors = ui.try_build_trade(state)
    assert errors == {}
    assert trade is not None and trade.stop is not None
    assert trade.stop.loss_pct == Decimal("0.01")
    assert trade.stop.anchor is StopAnchor.ENTRY_FILL


def test_percent_fraction_conversion_is_exact():
    assert ui.percent_to_fraction_str("1") == "0.01"
    assert ui.percent_to_fraction_str("0.5") == "0.005"
    assert ui.percent_to_fraction_str("50") == "0.5"
    assert ui.fraction_to_percent_str(Decimal("0.01")) == "1"
    assert ui.fraction_to_percent_str(Decimal("0.005")) == "0.5"


def test_state_from_fl_d_stop_preset_restores_stop_panel():
    trade = ui.load_preset_trade("FL-D-stop", EXAMPLES)
    state = ui.state_from_trade(trade)
    assert state["stop_enabled"] is True
    assert state["stop_loss_percent"] == "1"
    assert state["stop_anchor"] == "ENTRY_MID"
    rebuilt, errors = ui.try_build_trade(state)
    assert errors == {}
    assert rebuilt == trade


@pytest.mark.parametrize(
    ("key", "value", "field"),
    [
        ("entry_spread", "-1", "entry.spread_bps"),
        ("exit_slippage", "-0.5", "exit.slippage_bps"),
        ("quantity", "0", "quantity"),
        ("quantity", "-3", "quantity"),
        ("entry_mid", "0", "entry.mid_price"),
        ("tick_size", "-0.05", "tick_size"),
        ("ce_fixed", "-1", "commission_entry.fixed_per_order"),
        ("entry_mid", "not-a-number", "entry.mid_price"),
        ("entry_mid", "", "entry.mid_price"),
    ],
)
def test_invalid_inputs_yield_field_level_errors(key, value, field):
    state = fla_state()
    state[key] = value
    trade, errors = ui.try_build_trade(state)
    assert trade is None
    assert field in errors


def test_invalid_stop_percent_yields_stop_field_error():
    state = fla_state()
    state["stop_enabled"] = True
    state["stop_loss_percent"] = "60"  # 60% exceeds the [0, 0.5] fraction cap
    trade, errors = ui.try_build_trade(state)
    assert trade is None
    assert "stop.loss_pct" in errors


def test_missing_direction_is_a_field_error():
    state = fla_state()
    state["side"] = None
    trade, errors = ui.try_build_trade(state)
    assert trade is None
    assert "side" in errors


def test_field_labels_cover_core_fields():
    assert ui.field_label("entry.spread_bps") == "Entry spread (bps)"
    assert ui.field_label("stop.loss_pct") == "Stop loss percent"
    assert ui.field_label("unknown.field") == "unknown.field"


# --- formatting ----------------------------------------------------------------


def test_format_money_fixed_decimals_and_currency():
    assert ui.format_money(Decimal("-4"), "USD", 2) == "-4.00 USD"
    assert ui.format_money(Decimal("4"), "USD", 2) == "4.00 USD"
    assert ui.format_money(Decimal("0"), "USD", 2) == "0.00 USD"
    assert ui.format_money(Decimal("1234.5"), "EUR", 2) == "1,234.50 EUR"
    assert ui.format_money(Decimal("2.5"), "USD", 0) == "3 USD"  # display HALF_UP


def test_format_price_and_bps_keep_exact_values_and_units():
    assert ui.format_price(Decimal("99.1485")) == "99.1485"
    assert ui.format_price(Decimal("100.00")) == "100"
    assert ui.format_bps(Decimal("40")) == "40 bps"
    assert ui.format_bps(Decimal("10.00")) == "10 bps"


def test_convention_semantics_text_distinguishes_the_two_meanings():
    quote = ui.convention_semantics("QUOTE_WIDTH")
    per_fill = ui.convention_semantics("PER_FILL_ADVERSE")
    assert "full bid-ask quote width" in quote
    assert "half" in quote
    assert "single fill" in per_fill
    assert "not two displays of one number" in ui.CONVENTION_SHARED_NOTE


# --- result rows (values must match the published §8 ledgers) ------------------


def test_kpi_values_match_fl_a_published_ledger():
    ledger = calculate_trade(fla_trade())
    assert ui.kpi_values(ledger, "USD", 2) == [
        ("Gross P&L", "0.00 USD"),
        ("Total Friction", "4.00 USD"),
        ("Net P&L", "-4.00 USD"),
        ("Friction bps", "40 bps"),
    ]


def test_ledger_table_rows_match_fl_a_published_ledger():
    rows = ui.ledger_table_rows(calculate_trade(fla_trade()), "USD", 2)
    assert [row["Leg"] for row in rows] == ["Entry", "Exit"]
    entry, exit_row = rows
    assert entry["Order side"] == "BUY"
    assert entry["Fill price (simulated)"] == "100.15"
    assert entry["Spread cost"] == "1.00 USD"
    assert entry["Slippage cost"] == "0.50 USD"
    assert entry["Commission"] == "0.50 USD"
    assert exit_row["Order side"] == "SELL"
    assert exit_row["Fill price (simulated)"] == "99.85"


def test_price_ladder_rows_follow_mid_spread_slippage_rounding_fill():
    trade = fla_trade()
    rows = ui.price_ladder_rows(trade, calculate_trade(trade), "USD", 2)
    steps = [row["Step"] for row in rows]
    assert steps == [
        "1 · Mid price (reference)",
        "2 · Spread component",
        "3 · Slippage component",
        "4 · Tick rounding",
        "5 · Fill price (simulated)",
    ]
    assert rows[0]["Entry"] == "100"
    assert "10 bps per fill" in rows[1]["Entry"]
    assert "5 bps" in rows[2]["Entry"]
    assert "no tick rounding" in rows[3]["Entry"]
    assert rows[4]["Entry"] == "100.15"
    assert rows[4]["Exit"] == "99.85"


def test_convention_comparison_rows_match_section_8_2():
    comparison = compare_spread_conventions(fla_trade())
    rows = ui.convention_comparison_rows(comparison, "USD", 2)
    by_item = {row["Item"]: row for row in rows}
    assert by_item["Net P&L"]["QUOTE_WIDTH"] == "-4.00 USD"
    assert by_item["Net P&L"]["PER_FILL_ADVERSE"] == "-6.00 USD"
    assert by_item["Total friction"]["PER_FILL_ADVERSE"] == "6.00 USD"
    assert by_item["Entry fill price (simulated)"]["PER_FILL_ADVERSE"] == "100.25"
    assert by_item["Exit fill price (simulated)"]["PER_FILL_ADVERSE"] == "99.75"
    assert comparison.friction_delta == Decimal("2")


def test_stop_comparison_rows_match_section_8_3_and_keep_trigger_separate():
    trade = ui.load_preset_trade("FL-D-stop", EXAMPLES)
    by_anchor = {
        anchor: calculate_stop(trade, StopRule(Decimal("0.01"), anchor))
        for anchor in (StopAnchor.ENTRY_MID, StopAnchor.ENTRY_FILL)
    }
    rows = ui.stop_comparison_rows(by_anchor, StopAnchor.ENTRY_MID, "USD", 2)
    by_item = {row["Item"]: row for row in rows}
    trigger = by_item["Trigger reference price (mid basis)"]
    assert trigger["ENTRY_MID (selected)"] == "99"
    assert trigger["ENTRY_FILL"] == "99.1485"
    fill = by_item["Simulated exit fill price"]
    # The simulated fill must differ from the trigger reference on both anchors.
    assert fill["ENTRY_MID (selected)"] != trigger["ENTRY_MID (selected)"]
    assert fill["ENTRY_FILL"] != trigger["ENTRY_FILL"]
    assert "Net P&L at stop" in by_item
    assert "not an executed price" in ui.STOP_WORDING_NOTE


def test_report_downloads_are_io_serialized_and_exact():
    report_text, ledger_text = ui.report_downloads(fla_trade())
    report = json.loads(report_text)
    assert report["schema"] == "frictionledger.report/v1"
    assert report["trade_count"] == 1
    row = report["rows"][0]
    assert row["trade_id"] == "FL-A"
    assert row["spread_convention"] == "QUOTE_WIDTH"
    assert Decimal(row["net_pnl"]) == Decimal("-4")
    assert Decimal(row["total_friction"]) == Decimal("4")
    lines = ledger_text.strip().splitlines()
    assert lines[0].startswith("trade_id,leg,order_side")
    assert len(lines) == 3  # header + entry + exit
    assert "100.15" in lines[1]
    assert "99.85" in lines[2]


def test_ui_results_agree_with_direct_core_calculation():
    # The helpers must not drift from the core: rebuild a trade from UI
    # state, price it through the core, and compare every displayed KPI
    # against the core ledger of the equivalent preset trade.
    trade, errors = ui.try_build_trade(fla_state())
    assert errors == {} and trade is not None
    via_ui = calculate_trade(trade)
    direct = calculate_trade(parse_trade(json.loads((EXAMPLES / "FL-A.json").read_text())))
    assert via_ui == direct


# --- source scans: no copied formulas, public APIs only, wording rules ---------

APP_SOURCE = (ROOT / "app.py").read_text(encoding="utf-8")
COMPONENTS_SOURCE = (ROOT / "ui" / "components.py").read_text(encoding="utf-8")
UI_SOURCE = APP_SOURCE + "\n" + COMPONENTS_SOURCE


@pytest.mark.parametrize("source_name", ["app.py", "ui/components.py"])
def test_ui_source_contains_no_bps_formula_constant(source_name):
    source = (ROOT / source_name).read_text(encoding="utf-8")
    # The bps denominator of the core pricing formulas must not appear
    # in UI code at all (display formatting needs no such constant).
    assert "10000" not in source
    assert "10_000" not in source
    assert "BPS_DENOMINATOR" not in source


def test_ui_source_copies_no_core_price_arithmetic():
    forbidden = [
        "compute_leg_price",
        "adverse_rate",
        "raw_fill",
        "spread_per_fill_bps(",
        "round_to_tick",
        "calculate_fee",
    ]
    for token in forbidden:
        assert token not in UI_SOURCE, token
    # No spread-halving or cost multiplication re-implemented in the UI.
    assert not re.search(r"spread_bps\s*/\s*2", UI_SOURCE)
    assert not re.search(r"quantity\s*\*\s*multiplier", UI_SOURCE)
    assert "float(" not in UI_SOURCE


def test_ui_calls_only_the_public_apis():
    assert "parse_trade" in COMPONENTS_SOURCE
    assert "calculate_trade" in APP_SOURCE
    assert "compare_spread_conventions" in APP_SOURCE
    assert "calculate_stop" in APP_SOURCE
    # Downloads go through the io serializers, not hand-built payloads.
    assert "report_to_json_text" in COMPONENTS_SOURCE
    assert "ledger_csv_text" in COMPONENTS_SOURCE
    assert "download_button" in APP_SOURCE


def test_trigger_and_fill_wording_never_conflated():
    assert "trigger reference price (mid basis)" in UI_SOURCE.lower()
    assert "simulated exit fill price" in UI_SOURCE.lower()
    lowered = UI_SOURCE.lower()
    assert "actual fill" not in lowered
    assert "actual execution price" not in lowered
    assert "实际成交价" not in UI_SOURCE


def test_ui_makes_no_external_requests():
    assert "http://" not in UI_SOURCE
    assert "https://" not in UI_SOURCE
    assert "urlopen" not in UI_SOURCE
    assert "import requests" not in UI_SOURCE
    assert "requests.get" not in UI_SOURCE
    assert "requests.post" not in UI_SOURCE


def test_streamlit_config_is_local_headless_and_silent():
    config = (ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    assert "gatherUsageStats = false" in config
    assert 'address = "127.0.0.1"' in config
    assert "headless = true" in config


# --- Streamlit AppTest smoke runs ------------------------------------------------

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest


def run_app():
    at = AppTest.from_file(str(ROOT / "app.py")).run(timeout=180)
    assert not at.exception, [str(exc.value) for exc in at.exception]
    return at


def metric_map(at) -> dict[str, str]:
    return {metric.label: metric.value for metric in at.metric}


def test_apptest_default_load_shows_fl_a_kpis():
    at = run_app()
    metrics = metric_map(at)
    assert metrics["Gross P&L"] == "0.00 USD"
    assert metrics["Total Friction"] == "4.00 USD"
    assert metrics["Net P&L"] == "-4.00 USD"
    assert metrics["Friction bps"] == "40 bps"
    assert not at.error
    # Ladder, ledger and convention comparison tables are all present.
    assert len(at.dataframe) >= 3
    assert len(at.download_button) == 2
    infos = " ".join(info.value for info in at.info)
    assert "QUOTE_WIDTH" in infos


def test_apptest_invalid_input_clears_results():
    at = run_app()
    assert metric_map(at)["Net P&L"] == "-4.00 USD"
    for widget in at.text_input:
        if widget.key == "entry_spread":
            widget.set_value("-1")
    at.run(timeout=180)
    assert not at.exception
    assert at.metric == []  # stale KPIs must not survive an invalid edit
    assert at.dataframe == []
    errors = " ".join(error.value for error in at.error)
    assert "Entry spread" in errors


def test_apptest_convention_switch_recomputes():
    at = run_app()
    for widget in at.selectbox:
        if widget.key == "spread_convention":
            widget.set_value("PER_FILL_ADVERSE")
    at.run(timeout=180)
    assert not at.exception
    metrics = metric_map(at)
    assert metrics["Net P&L"] == "-6.00 USD"
    assert metrics["Total Friction"] == "6.00 USD"
    infos = " ".join(info.value for info in at.info)
    assert "PER_FILL_ADVERSE" in infos


def test_apptest_stop_panel_shows_both_anchors():
    at = run_app()
    for widget in at.toggle:
        if widget.key == "stop_enabled":
            widget.set_value(True)
    at.run(timeout=180)
    assert not at.exception
    frames = [frame.value.astype(str) for frame in at.dataframe]
    stop_frames = [
        frame
        for frame in frames
        if frame.apply(lambda col: col.str.contains("Trigger reference")).any().any()
    ]
    assert stop_frames, "stop comparison table missing"
    text = stop_frames[0].to_string()
    assert "99.1485" in text
    assert "Simulated exit fill price" in text
    assert "Net P&L at stop" in text


def test_apptest_load_fl_d_stop_preset():
    at = run_app()
    for widget in at.selectbox:
        if widget.key == "preset_choice":
            widget.set_value("FL-D-stop")
    for widget in at.button:
        if widget.label == "Load preset":
            widget.click()
    at.run(timeout=180)
    assert not at.exception
    toggles = {widget.key: widget.value for widget in at.toggle}
    assert toggles["stop_enabled"] is True
    text = "\n".join(frame.value.astype(str).to_string() for frame in at.dataframe)
    assert "99.1485" in text
    assert metric_map(at)["Net P&L"] == "-4.00 USD"
