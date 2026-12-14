"""FR01-FR12 functional-requirement evidence (P050-T010).

One named test per requirement of PROJECT_BOOK §3.1, exercised
end-to-end through the public core/io APIs (parse -> calculate ->
export). ``docs/FR_EVIDENCE_MAP.md`` maps every FR to these tests
plus the unit/oracle coverage from earlier tasks. Expected values
are the frozen §8 book values or hand-derived Decimal identities,
never copied from the implementation's own output at runtime.
"""

from __future__ import annotations

import copy
import csv
import io
import json
from decimal import Decimal
from pathlib import Path

from frictionledger.core.ledger import calculate_trade, compare_spread_conventions
from frictionledger.core.sensitivity import sensitivity_csv_text, sensitivity_matrix
from frictionledger.core.stops import calculate_stop
from frictionledger.io import (
    calculate_batch,
    ledger_csv_text,
    load_trade_json,
    report_to_dict,
)
from frictionledger.models import OrderSide, SpreadConvention, StopAnchor, StopRule
from frictionledger.validation import parse_trade

REPO_ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = REPO_ROOT / "examples"


def fl_a_dict() -> dict:
    return json.loads((EXAMPLES / "FL-A.json").read_text(encoding="utf-8"))


def fl_a():
    return parse_trade(fl_a_dict())


# --- FR01: LONG and SHORT -----------------------------------------------------


def test_fr01_long_and_short_directions() -> None:
    long_ledger = calculate_trade(fl_a())
    assert long_ledger.entry_ledger.order_side is OrderSide.BUY
    assert long_ledger.exit_ledger.order_side is OrderSide.SELL

    short_data = fl_a_dict()
    short_data["side"] = "SHORT"
    short_ledger = calculate_trade(parse_trade(short_data))
    assert short_ledger.entry_ledger.order_side is OrderSide.SELL
    assert short_ledger.exit_ledger.order_side is OrderSide.BUY
    # Flat market: both directions pay the same friction, gross is 0.
    assert short_ledger.gross_pnl == Decimal(0)
    assert short_ledger.total_friction == long_ledger.total_friction == Decimal(4)
    assert short_ledger.net_pnl == Decimal(-4)
    # SHORT fills mirror: sell entry below mid, buy exit above mid.
    assert short_ledger.entry_ledger.fill_price == Decimal("99.85")
    assert short_ledger.exit_ledger.fill_price == Decimal("100.15")


# --- FR02: one complete round trip (entry leg + exit leg) ---------------------


def test_fr02_round_trip_entry_and_exit_legs() -> None:
    ledger = calculate_trade(fl_a())
    # §8.1: entry BUY fill 100.15, exit SELL fill 99.85.
    assert ledger.entry_ledger.fill_price == Decimal("100.15")
    assert ledger.exit_ledger.fill_price == Decimal("99.85")
    assert ledger.entry_ledger.mid_price == Decimal(100)
    assert ledger.exit_ledger.mid_price == Decimal(100)
    assert ledger.gross_pnl - ledger.net_pnl == ledger.total_friction


# --- FR03: quantity, multiplier, currency, mids, optional tick ----------------


def test_fr03_quantity_multiplier_currency_mid_and_tick() -> None:
    base = calculate_trade(fl_a())

    doubled = fl_a_dict()
    doubled["quantity"] = "20"
    doubled_ledger = calculate_trade(parse_trade(doubled))
    # No tick and purely proportional costs: friction doubles exactly.
    assert doubled_ledger.total_friction == base.total_friction * 2

    multiplied = fl_a_dict()
    multiplied["multiplier"] = "10"
    multiplied_ledger = calculate_trade(parse_trade(multiplied))
    assert multiplied_ledger.total_friction == base.total_friction * 10

    ticked = fl_a_dict()
    ticked["tick_size"] = "0.05"
    ticked["entry"]["spread_bps"] = "21"  # raw fill 100.155 -> BUY rounds up
    ticked_ledger = calculate_trade(parse_trade(ticked))
    assert ticked_ledger.entry_ledger.rounding_cost > 0
    # BUY fill sits on a tick multiple and never below the raw fill.
    assert ticked_ledger.entry_ledger.fill_price % Decimal("0.05") == 0
    assert ticked_ledger.entry_ledger.fill_price >= Decimal("100.155")
    assert ticked_ledger.exit_ledger.rounding_cost >= 0

    report = report_to_dict(calculate_batch([fl_a()]))
    assert report["rows"][0]["trade_id"] == "FL-A"  # currency rides in input schema
    assert fl_a().currency == "USD"


# --- FR04: both spread conventions ---------------------------------------------


def test_fr04_both_spread_conventions() -> None:
    comparison = compare_spread_conventions(fl_a())
    # §8.1 QUOTE_WIDTH friction 4; §8.2 PER_FILL_ADVERSE friction 6.
    assert comparison.quote_width.total_friction == Decimal(4)
    assert comparison.per_fill_adverse.total_friction == Decimal(6)
    assert comparison.friction_delta == Decimal(2)
    assert comparison.quote_width.entry_ledger.spread_per_fill_bps == Decimal(10)
    assert comparison.per_fill_adverse.entry_ledger.spread_per_fill_bps == Decimal(20)
    assert comparison.quote_width.spread_convention is SpreadConvention.QUOTE_WIDTH
    assert (
        comparison.per_fill_adverse.spread_convention
        is SpreadConvention.PER_FILL_ADVERSE
    )


# --- FR05: per-leg spread and slippage inputs ----------------------------------


def test_fr05_per_leg_spread_and_slippage_inputs() -> None:
    changed = fl_a_dict()
    changed["entry"]["spread_bps"] = "40"
    changed["entry"]["slippage_bps"] = "10"
    ledger = calculate_trade(parse_trade(changed))
    base = calculate_trade(fl_a())
    # Entry costs move, exit costs are untouched.
    assert ledger.entry_ledger.spread_cost == Decimal(2)  # 20 bps/fill on 1000
    assert ledger.entry_ledger.slippage_cost == Decimal(1)
    assert ledger.exit_ledger.spread_cost == base.exit_ledger.spread_cost
    assert ledger.exit_ledger.slippage_cost == base.exit_ledger.slippage_cost


# --- FR06: per-leg commission schedule (fixed/per-unit/notional/minimum) -------


def test_fr06_per_leg_commission_schedule_components() -> None:
    data = fl_a_dict()
    data["commission_entry"] = {
        "fixed_per_order": "1",
        "per_unit": "0.10",
        "notional_rate": "0.001",
        "minimum": "0",
    }
    data["commission_exit"] = {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0001",
        "minimum": "3",
    }
    ledger = calculate_trade(parse_trade(data))
    # Entry: 1 + 10*0.10 + 1001.50*0.001 = 3.0015 -> 3.00 (2dp half-up).
    assert ledger.entry_ledger.commission == Decimal("3.00")
    # Exit raw fee 0.09985 is below the 3.00 minimum: minimum binds.
    assert ledger.exit_ledger.commission == Decimal("3.00")


# --- FR07: itemized cost outputs ------------------------------------------------


def test_fr07_itemized_cost_outputs() -> None:
    ledger = calculate_trade(fl_a())
    items = [
        ledger.entry_ledger.spread_cost,
        ledger.exit_ledger.spread_cost,
        ledger.entry_ledger.slippage_cost,
        ledger.exit_ledger.slippage_cost,
        ledger.entry_ledger.rounding_cost,
        ledger.exit_ledger.rounding_cost,
        ledger.entry_ledger.commission,
        ledger.exit_ledger.commission,
    ]
    assert sum(items, Decimal(0)) == ledger.total_friction == Decimal(4)

    report = report_to_dict(calculate_batch([fl_a()]))
    entry = report["rows"][0]["entry_ledger"]
    for field in ("spread_cost", "slippage_cost", "rounding_cost", "commission"):
        assert field in entry
    assert entry["spread_cost"] == "1"
    assert entry["slippage_cost"] == "0.5"
    assert entry["commission"] == "0.5"

    rows = list(csv.DictReader(io.StringIO(ledger_csv_text(calculate_batch([fl_a()])))))
    assert [row["leg"] for row in rows] == ["entry", "exit"]
    assert rows[0]["spread_cost"] == "1"
    assert rows[1]["commission"] == "0.5"


# --- FR08: stop-loss percent with ENTRY_MID / ENTRY_FILL anchors ----------------


def test_fr08_stop_anchors_entry_mid_and_entry_fill() -> None:
    trade = load_trade_json(EXAMPLES / "FL-D-stop.json")
    assert trade.stop is not None
    loss_pct = trade.stop.loss_pct

    mid_stop = calculate_stop(trade, StopRule(loss_pct=loss_pct, anchor=StopAnchor.ENTRY_MID))
    fill_stop = calculate_stop(
        trade, StopRule(loss_pct=loss_pct, anchor=StopAnchor.ENTRY_FILL)
    )
    # Trigger (mid basis) and simulated exit fill are separate fields.
    assert mid_stop.stop_trigger_mid != mid_stop.exit_fill_price
    assert mid_stop.net_pnl_at_stop < 0
    # LONG with adverse entry fill above mid: ENTRY_FILL trigger is higher.
    assert fill_stop.stop_trigger_mid > mid_stop.stop_trigger_mid

    # ENTRY_MID trigger must not move when entry costs change; ENTRY_FILL must.
    wider = copy.deepcopy(json.loads((EXAMPLES / "FL-D-stop.json").read_text("utf-8")))
    wider["entry"]["spread_bps"] = "60"
    wider_trade = parse_trade(wider)
    wider_mid = calculate_stop(
        wider_trade, StopRule(loss_pct=loss_pct, anchor=StopAnchor.ENTRY_MID)
    )
    wider_fill = calculate_stop(
        wider_trade, StopRule(loss_pct=loss_pct, anchor=StopAnchor.ENTRY_FILL)
    )
    assert wider_mid.stop_trigger_mid == mid_stop.stop_trigger_mid
    assert wider_fill.stop_trigger_mid != fill_stop.stop_trigger_mid


# --- FR09: single calculation and batch up to 10,000 ----------------------------


def test_fr09_single_and_batch_calculation() -> None:
    single = calculate_batch([fl_a()])
    assert single.trade_count == 1
    assert single.rows[0].net_pnl == Decimal(-4)

    doubled_batch = calculate_batch([fl_a(), fl_a()])
    assert doubled_batch.trade_count == 2
    assert doubled_batch.totals.total_friction == Decimal(8)
    # The 10,000 limit itself is proven in
    # test_batch_pipeline_e2e.test_fr09_batch_limit_10000_accepted_10001_rejected
    # and at full scale by scripts/benchmark_10k.py.


# --- FR10: JSON report and CSV ledger export ------------------------------------


def test_fr10_json_and_csv_export() -> None:
    report = calculate_batch([fl_a()])
    as_dict = report_to_dict(report)
    assert as_dict["schema"] == "frictionledger.report/v1"
    assert as_dict["totals"] == {
        "gross_pnl": "0",
        "total_friction": "4",
        "net_pnl": "-4",
    }
    # JSON round-trip through text keeps exact decimal strings.
    reparsed = json.loads(json.dumps(as_dict))
    assert reparsed["rows"][0]["friction_bps"] == "40"

    csv_text = ledger_csv_text(report)
    assert csv_text.splitlines()[0].startswith("trade_id,leg,order_side")
    assert "QUOTE_WIDTH" in csv_text


# --- FR11: scenario sensitivity comparison and charts data ----------------------


def test_fr11_sensitivity_matrix_and_export() -> None:
    matrix = sensitivity_matrix(
        fl_a(),
        [Decimal(0), Decimal(20), Decimal(40)],
        [Decimal(0), Decimal(5)],
    )
    cell = matrix.cell_at(Decimal(20), Decimal(5))
    assert cell.net_pnl == Decimal(-4)  # FL-A operating point, §8.1
    assert cell.total_friction == Decimal(4)
    zero = matrix.cell_at(Decimal(0), Decimal(0))
    # No spread/slippage: only the two 0.50 commissions remain.
    assert zero.total_friction == Decimal(1)
    assert zero.net_pnl == Decimal(-1)

    csv_text = sensitivity_csv_text(matrix)
    rows = list(csv.DictReader(io.StringIO(csv_text)))
    assert len(rows) == 6
    assert {row["spread_convention"] for row in rows} == {"QUOTE_WIDTH"}


# --- FR12: CLI and local UI, no network needed ----------------------------------


def test_fr12_public_surfaces_exist_and_compute_offline() -> None:
    # CLI surface is exercised in test_cli_subprocess_e2e.py and the UI
    # in test_ui_flow_e2e.py; here the shared computation path both
    # surfaces call is proven importable and deterministic in-process.
    from frictionledger.cli import main as cli_main

    assert cli_main(["validate", str(EXAMPLES / "FL-A.json")]) == 0
    assert (REPO_ROOT / "app.py").is_file()
    first = calculate_trade(fl_a())
    second = calculate_trade(fl_a())
    assert first == second
