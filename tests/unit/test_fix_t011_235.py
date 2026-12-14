"""FIX-T011-2/3/5 regression tests (findings F05-F09, F11-F14).

Each test pins one review finding from ``evidence/review/REVIEW_REPORT.md``
to its fixed behaviour:

- F12: Decimal numeric bounds reject unbounded exponents fast.
- F05: validation guarantees a positive final (tick-rounded) fill.
- F06: the unselected stop anchor degrades instead of interrupting.
- F07: BUY adverse rate >= 1 is valid under the §6.2 formula.
- F08: the core batch API enforces the 10,000-trade limit itself.
- F09: the JSON parser matches the published schemas (no JSON
  numbers, no ``stop: null``).
- F11: every output row carries the calculation version.
- F13: batch double export writes both temp files before renaming.
- F14: rounding cost never carries a negative-zero representation.
"""

import dataclasses
import importlib.util
import json
import time
from decimal import Decimal
from pathlib import Path

import pytest

from frictionledger.cli import main as cli_main
from frictionledger.core.ledger import calculate_batch as core_calculate_batch
from frictionledger.core.ledger import calculate_trade
from frictionledger.core.rounding import rounding_cost
from frictionledger.io.csv_export import CSV_HEADER, ledger_csv_text
from frictionledger.io.json_io import (
    CALCULATION_VERSION,
    atomic_write_many,
    calculate_batch,
    decimal_str,
    parse_report,
    report_to_dict,
    report_to_json_text,
)
from frictionledger.models import MAX_BATCH_TRADES, OrderSide, StopAnchor
from frictionledger.validation import InvalidInputError, parse_trade

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples"


def _fl_a() -> dict:
    return json.loads((EXAMPLES / "FL-A.json").read_text(encoding="utf-8"))


def _load_oracle():
    spec = importlib.util.spec_from_file_location(
        "fraction_oracle_fix235", ROOT / "tests" / "oracle" / "fraction_oracle.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --- F12: numeric bounds ------------------------------------------------------


@pytest.mark.parametrize("mid", ["1e999999999", "1e100000", "1e101", "1e-101", "0e-999999999"])
def test_f12_extreme_exponents_rejected_fast(mid):
    data = _fl_a()
    data["entry"]["mid_price"] = mid
    started = time.monotonic()
    with pytest.raises(InvalidInputError) as excinfo:
        parse_trade(data)
    assert time.monotonic() - started < 1.0
    assert excinfo.value.field == "entry.mid_price"
    # Exponents beyond 3 digits are now rejected at the lexical layer
    # (FIX-T011-9 grammar, identical to the schema pattern); exponents
    # within the grammar but out of range hit the numeric bounds.
    assert (
        "numeric bounds" in excinfo.value.reason
        or "not a decimal string" in excinfo.value.reason
    )


@pytest.mark.parametrize("mid", ["1e100", "1e-100", "9" * 50, "0." + "0" * 99 + "1"])
def test_f12_boundary_values_accepted(mid):
    data = _fl_a()
    data["entry"]["mid_price"] = mid
    data["exit"]["mid_price"] = mid
    trade = parse_trade(data)
    assert trade.entry.mid_price == Decimal(mid)


def test_f12_too_many_significant_digits_rejected():
    data = _fl_a()
    data["quantity"] = "1" * 51
    with pytest.raises(InvalidInputError) as excinfo:
        parse_trade(data)
    assert excinfo.value.field == "quantity"
    assert "significant digits" in excinfo.value.reason


def test_f12_bounds_apply_to_programmatic_trades():
    trade = parse_trade(_fl_a())
    huge = dataclasses.replace(
        trade, entry=dataclasses.replace(trade.entry, mid_price=Decimal("1e100000"))
    )
    with pytest.raises(InvalidInputError) as excinfo:
        calculate_trade(huge)
    assert excinfo.value.field == "entry.mid_price"


def test_f12_serialization_is_bounded():
    with pytest.raises(ValueError):
        decimal_str(Decimal("1e100000"))
    data = _fl_a()
    data["entry"]["mid_price"] = "1e100"
    data["exit"]["mid_price"] = "1e100"
    text = report_to_json_text(calculate_batch([parse_trade(data)]))
    assert len(text) < 100_000


def test_f12_output_values_round_trip_beyond_input_digit_bound():
    # friction_bps is a division result and legitimately carries more
    # than 50 significant digits; report parsing bounds outputs by
    # serialized length, not by the input digit limit.
    from frictionledger.io.json_io import load_batch_json

    report = calculate_batch(load_batch_json(EXAMPLES / "batch-100.json"))
    assert any(
        len(row.friction_bps.as_tuple().digits) > 50 for row in report.rows
    )
    assert parse_report(report_to_dict(report)) == report
    absurd = report_to_dict(report)
    absurd["rows"][0]["friction_bps"] = "1e999999999"
    with pytest.raises(InvalidInputError):
        parse_report(absurd)


# --- F05: validation guarantees positive final fill ---------------------------


def test_f05_tick_101_rejected_at_parse_time():
    data = _fl_a()
    data["tick_size"] = "101"
    with pytest.raises(InvalidInputError) as excinfo:
        parse_trade(data)
    assert excinfo.value.field == "exit"
    assert "tick rounding" in excinfo.value.reason


def test_f05_cli_validate_exits_nonzero_on_tick_101(tmp_path):
    data = _fl_a()
    data["tick_size"] = "101"
    path = tmp_path / "tick101.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert cli_main(["validate", str(path)]) == 2
    assert cli_main(["calculate", str(path)]) == 2


def test_f05_selected_stop_exit_fill_checked_at_parse_time():
    # ENTRY_MID anchor: trigger 0.55 on tick 1 floors the exit fill to 0.
    data = _fl_a()
    data["entry"] = {"mid_price": "1.1", "spread_bps": "0", "slippage_bps": "0"}
    data["exit"] = {"mid_price": "1.1", "spread_bps": "0", "slippage_bps": "0"}
    data["tick_size"] = "1"
    data["stop"] = {"loss_pct": "0.5", "anchor": "ENTRY_MID"}
    with pytest.raises(InvalidInputError) as excinfo:
        parse_trade(data)
    assert excinfo.value.field == "exit"
    # The same trade with ENTRY_FILL selected is valid (anchor 2,
    # trigger 1.0, exit fill 1) and must pass validation.
    data["stop"] = {"loss_pct": "0.5", "anchor": "ENTRY_FILL"}
    ledger = calculate_trade(parse_trade(data))
    assert ledger.stop_ledger is not None
    assert ledger.stop_ledger.exit_fill_price == Decimal("1")


# --- F06: unselected anchor degrades ------------------------------------------


def _f06_trade():
    data = _fl_a()
    data["entry"] = {"mid_price": "1.1", "spread_bps": "0", "slippage_bps": "0"}
    data["exit"] = {"mid_price": "1.1", "spread_bps": "0", "slippage_bps": "0"}
    data["tick_size"] = "1"
    data["stop"] = {"loss_pct": "0.5", "anchor": "ENTRY_FILL"}
    return parse_trade(data)


def test_f06_unselected_anchor_failure_is_isolated():
    from ui import components as ui

    trade = _f06_trade()
    ledger = calculate_trade(trade)
    assert ledger.stop_ledger is not None
    by_anchor, unavailable = ui.stop_anchor_results(trade, ledger.stop_ledger)
    assert by_anchor[StopAnchor.ENTRY_FILL] is ledger.stop_ledger
    assert by_anchor[StopAnchor.ENTRY_MID] is None
    assert "tick rounding" in unavailable[StopAnchor.ENTRY_MID]

    rows = ui.stop_comparison_rows(
        by_anchor, StopAnchor.ENTRY_FILL, "USD", 2, unavailable
    )
    mid_column = "ENTRY_MID"
    fill_column = "ENTRY_FILL (selected)"
    assert rows[1][mid_column].startswith("对照不可用：")
    assert rows[1][fill_column] == "2"
    assert rows[3][fill_column] == "1"


def test_f06_both_anchors_available_in_normal_case():
    from ui import components as ui

    data = _fl_a()
    data["stop"] = {"loss_pct": "0.01", "anchor": "ENTRY_MID"}
    trade = parse_trade(data)
    ledger = calculate_trade(trade)
    by_anchor, unavailable = ui.stop_anchor_results(trade, ledger.stop_ledger)
    assert unavailable == {}
    assert by_anchor[StopAnchor.ENTRY_MID] is not None
    assert by_anchor[StopAnchor.ENTRY_FILL] is not None


# --- F07: BUY adverse >= 1 follows the §6.2 formula ---------------------------


def test_f07_buy_adverse_rate_one_accepted():
    data = _fl_a()
    data["entry"] = {"mid_price": "100", "spread_bps": "20", "slippage_bps": "9990"}
    ledger = calculate_trade(parse_trade(data))
    # h = 10, a = (10 + 9990)/10000 = 1; BUY fill = 100 * (1 + 1) = 200.
    assert ledger.entry_ledger.fill_price == Decimal("200")


def test_f07_buy_adverse_rate_above_one_accepted():
    data = _fl_a()
    data["entry"] = {"mid_price": "100", "spread_bps": "20", "slippage_bps": "19990"}
    ledger = calculate_trade(parse_trade(data))
    assert ledger.entry_ledger.fill_price == Decimal("300")


def test_f07_sell_adverse_rate_one_still_rejected():
    data = _fl_a()
    data["spread_convention"] = "PER_FILL_ADVERSE"
    data["exit"] = {"mid_price": "100", "spread_bps": "10000", "slippage_bps": "0"}
    with pytest.raises(InvalidInputError) as excinfo:
        parse_trade(data)
    assert excinfo.value.field == "exit"


def test_f07_short_entry_sell_adverse_rejected():
    data = _fl_a()
    data["side"] = "SHORT"
    data["spread_convention"] = "PER_FILL_ADVERSE"
    data["entry"] = {"mid_price": "100", "spread_bps": "10000", "slippage_bps": "0"}
    with pytest.raises(InvalidInputError) as excinfo:
        parse_trade(data)
    assert excinfo.value.field == "entry"


def test_f07_oracle_agrees_on_buy_adverse_one():
    oracle = _load_oracle()
    data = _fl_a()
    data["entry"] = {"mid_price": "100", "spread_bps": "20", "slippage_bps": "9990"}
    result = oracle.calculate(data)
    assert result["entry"]["fill_price"] == 200
    data["spread_convention"] = "PER_FILL_ADVERSE"
    data["exit"] = {"mid_price": "100", "spread_bps": "10000", "slippage_bps": "0"}
    with pytest.raises(oracle.OracleInvalidInput):
        oracle.calculate(data)


# --- F08: core batch limit ------------------------------------------------------


def test_f08_core_calculate_batch_enforces_limit():
    trade = parse_trade(_fl_a())
    with pytest.raises(InvalidInputError) as excinfo:
        core_calculate_batch([trade] * (MAX_BATCH_TRADES + 1))
    assert excinfo.value.field == "trades"


def test_f08_core_calculate_batch_at_limit_ok():
    trade = parse_trade(_fl_a())
    report = core_calculate_batch([trade] * MAX_BATCH_TRADES)
    assert report.trade_count == MAX_BATCH_TRADES


# --- F09: parser matches published schemas --------------------------------------


@pytest.mark.parametrize(
    "mutate,field",
    [
        (lambda d: d.update(quantity=10), "quantity"),
        (lambda d: d.update(multiplier=1), "multiplier"),
        (lambda d: d["entry"].update(mid_price=100), "entry.mid_price"),
        (lambda d: d["commission_exit"].update(minimum=0), "commission_exit.minimum"),
        (lambda d: d.update(tick_size=0), "tick_size"),
        (lambda d: d.update(stop=None), "stop"),
    ],
)
def test_f09_json_numbers_and_null_stop_rejected(mutate, field):
    data = _fl_a()
    mutate(data)
    with pytest.raises(InvalidInputError) as excinfo:
        parse_trade(data)
    assert excinfo.value.field == field


def test_f09_schema_and_parser_agree_on_int_and_null():
    schema = json.loads(
        (EXAMPLES / "schema" / "trade.schema.json").read_text(encoding="utf-8")
    )
    assert schema["properties"]["quantity"]["type"] == "string"
    assert schema["properties"]["stop"]["type"] == "object"
    # The same documents the schema rejects are rejected by the parser.
    data = _fl_a()
    data["quantity"] = 10
    with pytest.raises(InvalidInputError):
        parse_trade(data)
    data = _fl_a()
    data["stop"] = None
    with pytest.raises(InvalidInputError):
        parse_trade(data)
    # And a schema-conforming document parses.
    parse_trade(_fl_a())


# --- F11: calculation version on every row ---------------------------------------


def test_f11_report_rows_carry_calculation_version():
    report = calculate_batch([parse_trade(_fl_a())])
    assert report.rows[0].calculation_version == CALCULATION_VERSION
    row = report_to_dict(report)["rows"][0]
    assert row["calculation_version"] == CALCULATION_VERSION


def test_f11_report_schema_requires_calculation_version():
    schema = json.loads(
        (EXAMPLES / "schema" / "report.schema.json").read_text(encoding="utf-8")
    )
    items = schema["properties"]["rows"]["items"]
    assert "calculation_version" in items["required"]
    assert items["properties"]["calculation_version"]["const"] == CALCULATION_VERSION


def test_f11_parse_report_rejects_missing_or_wrong_version():
    report = calculate_batch([parse_trade(_fl_a())])
    data = report_to_dict(report)
    missing = json.loads(json.dumps(data))
    del missing["rows"][0]["calculation_version"]
    with pytest.raises(InvalidInputError):
        parse_report(missing)
    wrong = json.loads(json.dumps(data))
    wrong["rows"][0]["calculation_version"] = "frictionledger.calc/v999"
    with pytest.raises(InvalidInputError) as excinfo:
        parse_report(wrong)
    assert excinfo.value.field == "rows[0].calculation_version"
    # Round-trip still exact with the version present.
    assert parse_report(json.loads(json.dumps(data))) == report


def test_f11_csv_rows_carry_calculation_version():
    report = calculate_batch([parse_trade(_fl_a())])
    lines = ledger_csv_text(report).splitlines()
    assert lines[0] == ",".join(CSV_HEADER)
    assert "calculation_version" in CSV_HEADER
    for line in lines[1:]:
        assert line.endswith(CALCULATION_VERSION)


# --- F13: batch double export -----------------------------------------------------


def test_f13_atomic_write_many_failure_leaves_targets_untouched(tmp_path):
    first = tmp_path / "ledger.csv"
    first.write_text("previous\n", encoding="utf-8")
    blocked = tmp_path / "report.json"
    blocked.mkdir()  # a directory target cannot be replaced
    with pytest.raises(OSError):
        atomic_write_many([(first, "new csv\n"), (blocked, "new json\n")])
    assert first.read_text(encoding="utf-8") == "previous\n"
    assert list(tmp_path.glob("*.tmp")) == []


def test_f13_atomic_write_many_success_writes_both(tmp_path):
    csv_path = tmp_path / "ledger.csv"
    json_path = tmp_path / "report.json"
    atomic_write_many([(csv_path, "csv\n"), (json_path, "json\n")])
    assert csv_path.read_text(encoding="utf-8") == "csv\n"
    assert json_path.read_text(encoding="utf-8") == "json\n"


def test_f13_cli_batch_failed_second_export_leaves_no_csv(tmp_path):
    csv_path = tmp_path / "ledger.csv"
    blocked = tmp_path / "report.json"
    blocked.mkdir()
    rc = cli_main(
        [
            "batch",
            str(EXAMPLES / "batch-100.json"),
            "--csv",
            str(csv_path),
            "--json",
            str(blocked),
        ]
    )
    assert rc == 2
    assert not csv_path.exists()


# --- F14: negative-zero rounding cost ---------------------------------------------


def test_f14_sell_rounding_cost_is_positive_zero():
    data = _fl_a()
    data["entry"] = {"mid_price": "100", "spread_bps": "0", "slippage_bps": "0"}
    data["exit"] = {"mid_price": "100", "spread_bps": "0", "slippage_bps": "0"}
    data["tick_size"] = "0.05"
    ledger = calculate_trade(parse_trade(data))
    for leg in (ledger.entry_ledger, ledger.exit_ledger):
        assert leg.rounding_cost == 0
        assert not leg.rounding_cost.is_signed()
        assert str(leg.rounding_cost) == "0"


def test_f14_rounding_cost_helper_folds_negative_zero():
    cost = rounding_cost(
        Decimal("10"), Decimal("1"), OrderSide.SELL, Decimal("100.00"), Decimal("100.00")
    )
    assert cost == 0
    assert not cost.is_signed()


# --- FL-A values unchanged ----------------------------------------------------------


def test_fl_a_values_unchanged():
    ledger = calculate_trade(parse_trade(_fl_a()))
    assert ledger.gross_pnl == Decimal("0")
    assert ledger.total_friction == Decimal("4.00")
    assert ledger.net_pnl == Decimal("-4.00")
    assert ledger.friction_bps == Decimal("40")
    assert ledger.entry_ledger.fill_price == Decimal("100.15")
    assert ledger.exit_ledger.fill_price == Decimal("99.85")
