"""P050-T004 full-value assertions against PROJECT_BOOK §8.1/§8.2.

T003 asserted the §8.1 table through an injected fee stand-in because
commission was still a zero placeholder. T004 lands the real §6.4 fee
and §6.2 tick rounding, so these tests assert the complete table
through the default ``calculate_trade`` path (no injection): FL-A
commission 0.50 per leg, total friction 4.00, net -4.00, 40 bps;
PER_FILL_ADVERSE friction 6.00, net -6.00.
"""

import json
from decimal import Decimal
from pathlib import Path

from frictionledger.core.ledger import calculate_trade, compare_spread_conventions
from frictionledger.validation import parse_trade

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples"
GOLDEN = ROOT / "tests" / "golden"

D = Decimal


def _trade(name: str):
    return parse_trade(json.loads((EXAMPLES / name).read_text(encoding="utf-8")))


def test_fl_a_full_table_section_8_1_default_path():
    ledger = calculate_trade(_trade("FL-A.json"))
    # Entry leg (§8.1 table).
    assert ledger.entry_ledger.mid_price == D("100")
    assert ledger.entry_ledger.spread_per_fill_bps == D("10")
    assert ledger.entry_ledger.fill_price == D("100.15")
    assert ledger.entry_ledger.spread_cost == D("1.00")
    assert ledger.entry_ledger.slippage_cost == D("0.50")
    assert ledger.entry_ledger.rounding_cost == D("0")
    assert ledger.entry_ledger.commission == D("0.50")
    # Exit leg (§8.1 table).
    assert ledger.exit_ledger.mid_price == D("100")
    assert ledger.exit_ledger.spread_per_fill_bps == D("10")
    assert ledger.exit_ledger.fill_price == D("99.85")
    assert ledger.exit_ledger.spread_cost == D("1.00")
    assert ledger.exit_ledger.slippage_cost == D("0.50")
    assert ledger.exit_ledger.rounding_cost == D("0")
    assert ledger.exit_ledger.commission == D("0.50")
    # Totals (§8.1 table).
    assert ledger.entry_ledger.commission + ledger.exit_ledger.commission == D("1.00")
    assert ledger.gross_pnl == D("0.00")
    assert ledger.total_friction == D("4.00")
    assert ledger.net_pnl == D("-4.00")
    assert ledger.friction_bps == D("40")
    assert ledger.gross_pnl - ledger.net_pnl == ledger.total_friction


def test_fl_a_matches_golden_expected_values():
    golden = json.loads((GOLDEN / "FL-A.json").read_text(encoding="utf-8"))
    expected = golden["expected"]
    ledger = calculate_trade(_trade("FL-A.json"))
    assert ledger.entry_ledger.fill_price == D(expected["entry_fill"])
    assert ledger.exit_ledger.fill_price == D(expected["exit_fill"])
    assert ledger.entry_ledger.spread_per_fill_bps == D(expected["spread_per_fill_bps"])
    assert ledger.entry_ledger.spread_cost == D(expected["entry_spread_cost"])
    assert ledger.exit_ledger.spread_cost == D(expected["exit_spread_cost"])
    assert ledger.entry_ledger.slippage_cost == D(expected["entry_slippage_cost"])
    assert ledger.exit_ledger.slippage_cost == D(expected["exit_slippage_cost"])
    assert ledger.entry_ledger.commission == D(expected["entry_commission"])
    assert ledger.exit_ledger.commission == D(expected["exit_commission"])
    assert ledger.gross_pnl == D(expected["gross_pnl"])
    assert ledger.total_friction == D(expected["total_friction"])
    assert ledger.net_pnl == D(expected["net_pnl"])
    assert ledger.friction_bps == D(expected["friction_bps"])


def test_per_fill_adverse_full_table_section_8_2_default_path():
    ledger = calculate_trade(_trade("FL-C.json"))
    assert ledger.entry_ledger.fill_price == D("100.25")
    assert ledger.exit_ledger.fill_price == D("99.75")
    assert ledger.entry_ledger.spread_cost + ledger.exit_ledger.spread_cost == D("4.00")
    assert ledger.entry_ledger.slippage_cost + ledger.exit_ledger.slippage_cost == D("1.00")
    assert ledger.entry_ledger.commission == D("0.50")
    assert ledger.exit_ledger.commission == D("0.50")
    assert ledger.entry_ledger.commission + ledger.exit_ledger.commission == D("1.00")
    assert ledger.gross_pnl == D("0.00")
    assert ledger.total_friction == D("6.00")
    assert ledger.net_pnl == D("-6.00")
    assert ledger.friction_bps == D("60")


def test_convention_comparison_default_path():
    comparison = compare_spread_conventions(_trade("FL-A.json"))
    assert comparison.quote_width.total_friction == D("4.00")
    assert comparison.quote_width.net_pnl == D("-4.00")
    assert comparison.per_fill_adverse.total_friction == D("6.00")
    assert comparison.per_fill_adverse.net_pnl == D("-6.00")
    assert comparison.friction_delta == D("2.00")


def test_fl_b_short_full_table_default_path():
    ledger = calculate_trade(_trade("FL-B.json"))
    assert ledger.entry_ledger.fill_price == D("99.85")
    assert ledger.exit_ledger.fill_price == D("100.15")
    assert ledger.entry_ledger.commission == D("0.50")
    assert ledger.exit_ledger.commission == D("0.50")
    assert ledger.gross_pnl == D("0.00")
    assert ledger.total_friction == D("4.00")
    assert ledger.net_pnl == D("-4.00")
    assert ledger.friction_bps == D("40")
