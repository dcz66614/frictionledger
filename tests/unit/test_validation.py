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
