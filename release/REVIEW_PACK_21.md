# REVIEW_PACK_21.md — P050 FrictionLedger T011 review pack 21/22

## FILE: tests/unit/test_ui_helpers.py LINES 1-439 FILE_SHA256 2072603f3dc7382b9f56e842068e3e2591d42e32768717e9d2a6cfb13b5aba70 FILE_BYTES 16320

```text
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
```

## FILE: tests/unit/test_validation.py LINES 1-202 FILE_SHA256 eae32ffb67a10abee331ce091b02dea7c8f1975ccd07dc8133d48c23ca35b1d0 FILE_BYTES 7359

```text
"""P050-T002 validation tests: enums, decimal-string parsing, ranges, examples.

Anchored to PROJECT_BOOK §6.1/§6.2/§6.4/§6.6/§7.2 and plan §9.1.
"""

import dataclasses
import json
from decimal import Decimal
from pathlib import Path

import pytest

from frictionledger.models import (
    SCHEMA_BATCH,
    SCHEMA_TRADE,
    LegInput,
    Side,
    SpreadConvention,
    StopAnchor,
    StopLedger,
)
from frictionledger.validation import InvalidInputError, parse_batch, parse_trade

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples"
GOLDEN = ROOT / "tests" / "golden"


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _fl_a() -> dict:
    return _load(EXAMPLES / "FL-A.json")


def test_enums_match_frozen_spec():
    assert {s.value for s in Side} == {"LONG", "SHORT"}
    assert {s.value for s in SpreadConvention} == {"QUOTE_WIDTH", "PER_FILL_ADVERSE"}
    assert {s.value for s in StopAnchor} == {"ENTRY_MID", "ENTRY_FILL"}
    assert Side.LONG.d == 1 and Side.SHORT.d == -1


def test_no_ambiguous_spread_parameter():
    field_names = {f.name for f in dataclasses.fields(LegInput)}
    assert "spread" not in field_names
    assert "spread_bps" in field_names


def test_fl_a_parses_with_decimal_fields():
    trade = parse_trade(_fl_a())
    assert trade.trade_id == "FL-A"
    assert trade.side is Side.LONG
    assert trade.spread_convention is SpreadConvention.QUOTE_WIDTH
    assert trade.quantity == Decimal("10")
    assert isinstance(trade.entry.mid_price, Decimal)
    assert isinstance(trade.commission_entry.notional_rate, Decimal)
    assert trade.stop is None


def test_both_convention_examples_exist_and_parse():
    quote_width = parse_trade(_load(EXAMPLES / "FL-A.json"))
    per_fill = parse_trade(_load(EXAMPLES / "FL-C.json"))
    assert quote_width.spread_convention is SpreadConvention.QUOTE_WIDTH
    assert per_fill.spread_convention is SpreadConvention.PER_FILL_ADVERSE
    short = parse_trade(_load(EXAMPLES / "FL-B.json"))
    assert short.side is Side.SHORT


@pytest.mark.parametrize("mutate", [
    lambda d: d.update(quantity=10.5),
    lambda d: d.update(quantity=10.0),
    lambda d: d["entry"].update(mid_price=100.0),
    lambda d: d["commission_entry"].update(notional_rate=0.0005),
    lambda d: d.update(tick_size=0.05),
])
def test_json_float_rejected(mutate):
    data = _fl_a()
    mutate(data)
    with pytest.raises(InvalidInputError) as excinfo:
        parse_trade(data)
    assert "INVALID_INPUT" in str(excinfo.value)


@pytest.mark.parametrize("mutate,field", [
    (lambda d: d.update(quantity="0"), "quantity"),
    (lambda d: d.update(quantity="-1"), "quantity"),
    (lambda d: d.update(multiplier="0"), "multiplier"),
    (lambda d: d["entry"].update(mid_price="0"), "entry.mid_price"),
    (lambda d: d["entry"].update(spread_bps="-5"), "entry.spread_bps"),
    (lambda d: d["exit"].update(slippage_bps="-1"), "exit.slippage_bps"),
    (lambda d: d.update(tick_size="-0.01"), "tick_size"),
    (lambda d: d["commission_exit"].update(minimum="-1"), "commission_exit.minimum"),
    (lambda d: d.update(schema="frictionledger.trade/v2"), "schema"),
    (lambda d: d.update(side="FLAT"), "side"),
    (lambda d: d.update(spread_convention="HALF"), "spread_convention"),
    (lambda d: d.update(unknown_field="1"), "unknown_field"),
])
def test_range_and_shape_rejections_carry_field_path(mutate, field):
    data = _fl_a()
    mutate(data)
    with pytest.raises(InvalidInputError) as excinfo:
        parse_trade(data)
    assert excinfo.value.field == field


def test_missing_field_reports_path():
    data = _fl_a()
    del data["entry"]["spread_bps"]
    with pytest.raises(InvalidInputError) as excinfo:
        parse_trade(data)
    assert excinfo.value.field == "entry.spread_bps"


@pytest.mark.parametrize("value", ["0.6", "-0.01", "1"])
def test_stop_loss_pct_out_of_range_rejected(value):
    data = _fl_a()
    data["stop"] = {"loss_pct": value, "anchor": "ENTRY_MID"}
    with pytest.raises(InvalidInputError) as excinfo:
        parse_trade(data)
    assert excinfo.value.field == "stop.loss_pct"


@pytest.mark.parametrize("value", ["0", "0.01", "0.5"])
def test_stop_loss_pct_boundaries_accepted(value):
    data = _fl_a()
    data["stop"] = {"loss_pct": value, "anchor": "ENTRY_FILL"}
    trade = parse_trade(data)
    assert trade.stop is not None and trade.stop.anchor is StopAnchor.ENTRY_FILL


@pytest.mark.parametrize("value", [9, -1, 2.0, "2"])
def test_currency_decimals_range(value):
    data = _fl_a()
    data["currency_decimals"] = value
    with pytest.raises(InvalidInputError) as excinfo:
        parse_trade(data)
    assert excinfo.value.field == "currency_decimals"


def test_non_positive_fill_rejected():
    # Exit leg is a SELL: adverse rate 1 forms raw_fill = mid*(1-1) = 0,
    # which §6.2 rejects. (A BUY leg at adverse rate 1 forms
    # mid*(1+1) > 0 and is valid — see the FIX-T011-5 F07 tests.)
    data = _fl_a()
    data["spread_convention"] = "PER_FILL_ADVERSE"
    data["exit"]["spread_bps"] = "9000"
    data["exit"]["slippage_bps"] = "1000"
    with pytest.raises(InvalidInputError) as excinfo:
        parse_trade(data)
    assert excinfo.value.field == "exit"


def test_stop_ledger_trigger_and_fill_fields_are_independent():
    names = {f.name for f in dataclasses.fields(StopLedger)}
    assert "stop_trigger_mid" in names
    assert "exit_fill_price" in names
    assert "stop_trigger_mid" != "exit_fill_price"


def test_stop_example_parses():
    trade = parse_trade(_load(EXAMPLES / "FL-D-stop.json"))
    assert trade.stop is not None
    assert trade.stop.anchor is StopAnchor.ENTRY_MID
    assert trade.stop.loss_pct == Decimal("0.01")


def test_batch_100_parses():
    trades = parse_batch(_load(EXAMPLES / "batch-100.json"))
    assert len(trades) == 100
    assert trades[0].trade_id == "B-001"


def test_batch_over_limit_rejected():
    one = _fl_a()
    data = {"schema": SCHEMA_BATCH, "trades": [one] * 10001}
    with pytest.raises(InvalidInputError) as excinfo:
        parse_batch(data)
    assert excinfo.value.field == "trades"


def test_golden_inputs_present():
    for gid in ["FL-A", "FL-B", "FL-C", "FL-D", "FL-E", "FL-F", "FL-G", "FL-H"]:
        spec = _load(GOLDEN / f"{gid}.json")
        assert spec["id"] == gid
        assert spec["input"]["schema"] == SCHEMA_TRADE
    assert _load(GOLDEN / "FL-A.json")["expected"]["net_pnl"] == "-4.00"
    assert _load(GOLDEN / "FL-C.json")["expected"]["net_pnl"] == "-6.00"
    assert _load(GOLDEN / "FL-F.json")["expected"]["stop_trigger_mid"] == "99.00"
    assert _load(GOLDEN / "FL-G.json")["expected"]["stop_trigger_mid"] == "99.1485"
    for gid in ["FL-A", "FL-B", "FL-C", "FL-D", "FL-E", "FL-F", "FL-G"]:
        parse_trade(_load(GOLDEN / f"{gid}.json")["input"])
    with pytest.raises(InvalidInputError):
        parse_trade(_load(GOLDEN / "FL-H.json")["input"])


def test_schema_files_are_draft_2020_12_with_decimal_patterns():
    for name in ["trade.schema.json", "batch.schema.json", "report.schema.json"]:
        schema = _load(EXAMPLES / "schema" / name)
        assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    trade_schema = _load(EXAMPLES / "schema" / "trade.schema.json")
    assert trade_schema["properties"]["quantity"]["pattern"].startswith("^-?")
```

## FILE: ui/__init__.py LINES 1-1 FILE_SHA256 2e8204c6ac487444347c91260a8ddc04753ff6d59c68a80d75fb859124c23729 FILE_BYTES 63

```text
"""UI helpers package placeholder. Owned by P050-T008/T009."""
```

## FILE: ui/charts.py LINES 1-173 FILE_SHA256 ba3c4a20b595d1085d86bc0b181abc524e0b0bc3a6c1887030445f26a7783ec9 FILE_BYTES 6618

```text
"""Plotly chart builders for FrictionLedger (P050-T009).

Implements the two §5.1 main-area figures:

- the cost waterfall (Gross P&L minus each booked cost line item
  equals Net P&L), built from ``core.sensitivity.waterfall_data``;
- the scenario sensitivity heatmap (x = spread bps, y = slippage bps,
  colour and cell labels = net P&L), built from a
  ``core.sensitivity.SensitivityMatrix``.

Discipline:

- Pure functions returning ``plotly.graph_objects.Figure`` objects.
  No Streamlit import, so the builders are unit-testable without a
  Streamlit runtime (``tests/unit/test_charts.py``); ``app.py`` owns
  rendering via ``st.plotly_chart``.
- No pricing formula is re-implemented here. Every plotted number
  comes from the core (``calculate_trade`` through
  ``sensitivity_matrix`` / ``waterfall_data``). The only numeric
  conversion is ``Decimal`` -> ``float`` for Plotly coordinates, a
  display-only step: exact decimal strings ride along in bar/cell
  labels and hover text, and the downloadable report/CSV carry the
  exact values.
- Every figure title names the trade and its spread convention
  (§5.2: a screenshot must never lose its semantics), and axis and
  colour-bar titles carry their units (§5.3).
"""

from __future__ import annotations

from decimal import Decimal

import plotly.graph_objects as go

from frictionledger.core.sensitivity import (
    SensitivityMatrix,
    waterfall_data,
)
from frictionledger.io import decimal_str
from frictionledger.models import TradeLedger
from frictionledger.validation import InvalidInputError, parse_decimal


def parse_bps_grid(text: str, field: str) -> tuple[Decimal, ...]:
    """Parse a comma-separated bps axis typed in the UI (e.g. ``"0,10,20"``).

    Each token goes through the core decimal parser, so malformed or
    float-style input fails with the same field-level
    ``InvalidInputError`` as trade input. Axis size limits are
    enforced by ``sensitivity_matrix``, not here.
    """
    tokens = [token.strip() for token in text.split(",")]
    if not tokens or any(token == "" for token in tokens):
        raise InvalidInputError(
            field, "enter bps values separated by commas, e.g. 0,10,20,40,80"
        )
    return tuple(parse_decimal(token, field) for token in tokens)


def _signed_text(value: Decimal) -> str:
    """Exact signed decimal string for labels (``+1.5`` / ``-4`` / ``0``)."""
    text = decimal_str(value)
    return f"+{text}" if value > 0 else text


def waterfall_chart(ledger: TradeLedger, *, currency: str | None = None) -> go.Figure:
    """Cost waterfall for one ledger: Gross, cost steps, Net (§5.1).

    The title carries the trade id and the spread convention; the
    y-axis title carries the currency when known. Bar labels and
    hover text show exact decimal amounts.
    """
    data = waterfall_data(ledger)
    convention = data.spread_convention.value
    labels = [item.label for item in data.items]
    figure = go.Figure(
        go.Waterfall(
            name=f"{data.trade_id} · {convention}",
            x=labels,
            y=[float(item.value) for item in data.items],
            measure=[item.measure for item in data.items],
            text=[_signed_text(item.value) for item in data.items],
            textposition="outside",
            customdata=[
                [decimal_str(item.value), decimal_str(item.cumulative)]
                for item in data.items
            ],
            hovertemplate=(
                "%{x}<br>Step: %{customdata[0]}"
                "<br>Running P&L: %{customdata[1]}"
                f"<br>Spread convention: {convention}<extra></extra>"
            ),
            connector={"line": {"color": "rgba(128,128,128,0.5)"}},
        )
    )
    amount_title = f"Amount ({currency})" if currency else "Amount"
    figure.update_layout(
        title=(
            f"Cost waterfall — {data.trade_id} · "
            f"Spread convention: {convention}"
        ),
        xaxis_title="P&L component (Gross P&L minus each cost equals Net P&L)",
        yaxis_title=amount_title,
        showlegend=False,
    )
    return figure


def sensitivity_heatmap(
    matrix: SensitivityMatrix, *, currency: str | None = None
) -> go.Figure:
    """Scenario sensitivity heatmap: net P&L over spread x slippage (§5.1).

    x = spread input bps (both legs), y = slippage bps (both legs),
    colour and cell labels = net P&L. The title and colour bar name
    the spread convention and currency so the figure stays
    self-describing outside the app (§5.2).
    """
    convention = matrix.spread_convention.value
    grid = matrix.net_pnl_grid()
    net_title = f"Net P&L ({currency})" if currency else "Net P&L"
    figure = go.Figure(
        go.Heatmap(
            name=f"{matrix.trade_id} · {convention}",
            x=[float(value) for value in matrix.spread_bps_values],
            y=[float(value) for value in matrix.slippage_bps_values],
            z=[[float(value) for value in row] for row in grid],
            text=[[decimal_str(value) for value in row] for row in grid],
            texttemplate="%{text}",
            customdata=[
                [
                    [
                        decimal_str(cell.spread_bps),
                        decimal_str(cell.slippage_bps),
                        decimal_str(cell.total_friction),
                        decimal_str(cell.friction_bps),
                    ]
                    for cell in matrix.cells[
                        row * len(matrix.spread_bps_values) : (row + 1)
                        * len(matrix.spread_bps_values)
                    ]
                ]
                for row in range(len(matrix.slippage_bps_values))
            ],
            hovertemplate=(
                "Spread input: %{customdata[0]} bps (both legs)"
                "<br>Slippage: %{customdata[1]} bps (both legs)"
                "<br>Net P&L: %{text}"
                "<br>Total friction: %{customdata[2]}"
                "<br>Friction: %{customdata[3]} bps"
                f"<br>Spread convention: {convention}<extra></extra>"
            ),
            colorscale="RdYlGn",
            zmid=0,
            colorbar={"title": f"{net_title} · {convention}"},
        )
    )
    figure.update_layout(
        title=(
            f"Scenario sensitivity — {matrix.trade_id} · "
            f"Spread convention: {convention}"
        ),
        xaxis_title="Spread input (bps, both legs)",
        yaxis_title="Slippage (bps, both legs)",
    )
    return figure


__all__ = [
    "parse_bps_grid",
    "sensitivity_heatmap",
    "waterfall_chart",
]
```
