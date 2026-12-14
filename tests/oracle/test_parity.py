"""Oracle parity suite (P050-T007).

Covers IMPLEMENTATION_PLAN section 9.1-9.3 and PROJECT_BOOK V01-V08:
- the 8 golden fixtures: main Decimal output must equal the Golden
  expected values exactly (section 5.3, zero tolerance, F10); the
  Fraction-oracle conversion comparison keeps the section 5.3 1e-12
  tolerance, with tick and fee rounding exact;
- 1,000 fixed-seed (20261129) generated cases at 100% parity;
- property assertions on the goldens and all 1,000 generated cases:
  conservation, non-negative cost components, ENTRY_MID trigger
  invariance vs ENTRY_FILL trigger sensitivity, LONG/SHORT
  flat-market symmetry, 100x canonical-hash stability;
- the 8 section-9.3 semantic mutations, each required to be detected.
"""

from __future__ import annotations

import copy
import json
import sys
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import casegen  # noqa: E402
import fraction_oracle as fo  # noqa: E402
import parity_lib  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
GOLDEN_DIR = ROOT / "tests" / "golden"
VALID_GOLDENS = ["FL-A", "FL-B", "FL-C", "FL-D", "FL-E", "FL-F", "FL-G"]


def _golden(gid: str) -> dict:
    return json.loads((GOLDEN_DIR / f"{gid}.json").read_text(encoding="utf-8"))


def _expected_map(oracle: dict) -> dict[str, Fraction]:
    e, x = oracle["entry"], oracle["exit"]
    values = {
        "entry_fill": e["fill_price"], "exit_fill": x["fill_price"],
        "entry_spread_per_fill_bps": e["spread_per_fill_bps"],
        "exit_spread_per_fill_bps": x["spread_per_fill_bps"],
        "spread_per_fill_bps": e["spread_per_fill_bps"],
        "entry_spread_cost": e["spread_cost"], "exit_spread_cost": x["spread_cost"],
        "entry_slippage_cost": e["slippage_cost"], "exit_slippage_cost": x["slippage_cost"],
        "entry_rounding_cost": e["rounding_cost"], "exit_rounding_cost": x["rounding_cost"],
        "entry_commission": e["commission"], "exit_commission": x["commission"],
        "round_trip_spread_cost": e["spread_cost"] + x["spread_cost"],
        "round_trip_slippage_cost": e["slippage_cost"] + x["slippage_cost"],
        "round_trip_commission": e["commission"] + x["commission"],
        "gross_pnl": oracle["gross_pnl"], "total_friction": oracle["total_friction"],
        "net_pnl": oracle["net_pnl"], "friction_bps": oracle["friction_bps"],
    }
    if oracle["stop"] is not None:
        s = oracle["stop"]
        values.update({
            "stop_anchor_price": s["anchor_price"],
            "stop_trigger_mid": s["stop_trigger_mid"],
            "stop_exit_fill": s["exit_fill_price"],
            "stop_exit_spread_cost": s["exit_spread_cost"],
            "stop_exit_slippage_cost": s["exit_slippage_cost"],
            "stop_exit_rounding_cost": s["exit_rounding_cost"],
            "stop_exit_commission": s["exit_commission"],
            "net_pnl_at_stop": s["net_pnl_at_stop"],
        })
    return values


# --- independence -----------------------------------------------------------

def test_oracle_module_imports_no_main_implementation():
    source = (Path(__file__).resolve().parent / "fraction_oracle.py").read_text(encoding="utf-8")
    for line in source.splitlines():
        stripped = line.strip()
        if stripped.startswith(("import ", "from ")):
            assert "frictionledger" not in stripped, f"oracle imports main implementation: {line}"


# --- golden fixtures (V01, V04, V06, V07) -----------------------------------

@pytest.mark.parametrize("gid", VALID_GOLDENS)
def test_golden_expected_matches_oracle(gid):
    golden = _golden(gid)
    oracle_values = _expected_map(fo.calculate(golden["input"]))
    for key, text in golden["expected"].items():
        if key in ("entry_order_side", "exit_order_side", "stop_anchor"):
            continue
        assert fo.parse_expected(text) == oracle_values[key], f"{gid}.{key}"


@pytest.mark.parametrize("gid", VALID_GOLDENS)
def test_golden_main_vs_oracle_parity(gid):
    errors, worst = parity_lib.compare_case(_golden(gid)["input"])
    assert errors == [], f"{gid}: {errors}"
    assert worst <= parity_lib.TOLERANCE


@pytest.mark.parametrize("gid", VALID_GOLDENS)
def test_golden_main_matches_golden_expected_exactly(gid):
    """F10 / PLAN section 5.3: Decimal main output must equal the Golden
    expected decimal strings exactly — zero tolerance, every key."""
    golden = _golden(gid)
    errors = parity_lib.compare_main_to_expected(golden["input"], golden["expected"])
    assert errors == [], f"{gid}: {errors}"


@pytest.mark.parametrize("gid", ["FL-A", "FL-E", "FL-G"])
def test_golden_exact_gate_detects_1e13_corruption(gid):
    """F10 acceptance: corrupting any Golden value by 1e-13 turns the
    exact gate red (the old 1e-12-tolerance gate would have passed).
    FL-E covers the fraction-valued friction_bps entry."""
    golden = _golden(gid)
    for key, text in golden["expected"].items():
        if key in ("entry_order_side", "exit_order_side", "stop_anchor"):
            continue
        corrupted = dict(golden["expected"])
        shifted = Fraction(text) + Fraction(1, 10 ** 13)
        corrupted[key] = f"{shifted.numerator}/{shifted.denominator}"
        errors = parity_lib.compare_main_to_expected(golden["input"], corrupted)
        assert errors, f"{gid}.{key}: 1e-13 corruption not detected"


def test_golden_fl_h_rejected_by_oracle_and_main():
    from frictionledger.validation import InvalidInputError, parse_trade

    golden = _golden("FL-H")
    assert golden["expected"] == {"error": "INVALID_INPUT", "field": "entry.spread_bps"}
    with pytest.raises(fo.OracleInvalidInput) as oracle_exc:
        fo.calculate(golden["input"])
    assert oracle_exc.value.field == "entry.spread_bps"
    with pytest.raises(InvalidInputError) as main_exc:
        parse_trade(golden["input"])
    assert main_exc.value.field == "entry.spread_bps"


def test_section_8_book_values():
    """PROJECT_BOOK 8.1 / 8.2 / 8.3 pinned independently of golden files."""
    fl_a = fo.calculate(_golden("FL-A")["input"])
    assert fl_a["entry"]["fill_price"] == Fraction("100.15")
    assert fl_a["exit"]["fill_price"] == Fraction("99.85")
    assert fl_a["total_friction"] == Fraction(4)
    assert fl_a["net_pnl"] == Fraction(-4)
    assert fl_a["friction_bps"] == Fraction(40)

    fl_c = fo.calculate(_golden("FL-C")["input"])
    assert fl_c["entry"]["fill_price"] == Fraction("100.25")
    assert fl_c["exit"]["fill_price"] == Fraction("99.75")
    assert fl_c["net_pnl"] == Fraction(-6)

    assert fo.calculate(_golden("FL-F")["input"])["stop"]["stop_trigger_mid"] == Fraction(99)
    assert fo.calculate(_golden("FL-G")["input"])["stop"]["stop_trigger_mid"] == Fraction("99.1485")


# --- generated parity (V02) --------------------------------------------------

def test_generated_1000_cases_parity_100_percent():
    cases = casegen.generate_cases(seed=20261129, count=1000)
    failures = []
    worst = Fraction(0)
    for case in cases:
        errors, case_worst = parity_lib.compare_case(case)
        worst = max(worst, case_worst)
        if errors:
            failures.append((case["trade_id"], errors))
    assert failures == [], f"{len(failures)} failing cases, first: {failures[:1]}"
    assert worst <= parity_lib.TOLERANCE


# --- properties (V03, V05, V06, V12) -----------------------------------------

def _assert_properties(case: dict) -> None:
    from frictionledger.core.ledger import calculate_trade
    from frictionledger.validation import parse_trade

    oracle = fo.calculate(case)
    ledger = calculate_trade(parse_trade(case))

    # Conservation, exact on both sides (section 6.5).
    assert oracle["gross_pnl"] - oracle["net_pnl"] == oracle["total_friction"]
    assert ledger.gross_pnl - ledger.net_pnl == ledger.total_friction
    components = (
        ledger.entry_ledger.spread_cost + ledger.exit_ledger.spread_cost
        + ledger.entry_ledger.slippage_cost + ledger.exit_ledger.slippage_cost
        + ledger.entry_ledger.rounding_cost + ledger.exit_ledger.rounding_cost
        + ledger.entry_ledger.commission + ledger.exit_ledger.commission
    )
    assert components == ledger.total_friction

    # Every cost component is non-negative (sections 6.3-6.4).
    for leg in (oracle["entry"], oracle["exit"]):
        for field_name in ("spread_cost", "slippage_cost", "rounding_cost", "commission"):
            assert leg[field_name] >= 0, (case["trade_id"], field_name)
    for main_leg in (ledger.entry_ledger, ledger.exit_ledger):
        assert main_leg.spread_cost >= 0 and main_leg.slippage_cost >= 0
        assert main_leg.rounding_cost >= 0 and main_leg.commission >= 0

    # Tick fills sit exactly on the tick grid when a tick is set.
    tick = Fraction(case.get("tick_size", "0"))
    if tick > 0:
        for leg in (oracle["entry"], oracle["exit"]):
            assert (leg["fill_price"] / tick).denominator == 1
        if oracle["stop"] is not None:
            assert (oracle["stop"]["exit_fill_price"] / tick).denominator == 1


def test_properties_on_goldens_and_all_generated_cases():
    """F10 / V03: conservation (gross-net == total_friction, exact) and the
    other properties are asserted on every Golden and all 1,000 generated
    cases — no 200-case sample."""
    for gid in VALID_GOLDENS:
        _assert_properties(_golden(gid)["input"])
    for case in casegen.generate_cases(seed=20261129, count=1000):
        _assert_properties(case)


def test_stop_anchor_trigger_sensitivity():
    """ENTRY_MID trigger ignores entry costs; ENTRY_FILL follows entry fill."""
    base = _golden("FL-F")["input"]
    dearer = copy.deepcopy(base)
    dearer["entry"]["spread_bps"] = "80"
    dearer["entry"]["slippage_bps"] = "40"

    mid_before = fo.calculate(base)["stop"]
    mid_after = fo.calculate(dearer)["stop"]
    assert mid_before["stop_trigger_mid"] == mid_after["stop_trigger_mid"]
    assert mid_before["net_pnl_at_stop"] != mid_after["net_pnl_at_stop"]

    fill_base = copy.deepcopy(base)
    fill_base["stop"]["anchor"] = "ENTRY_FILL"
    fill_dearer = copy.deepcopy(dearer)
    fill_dearer["stop"]["anchor"] = "ENTRY_FILL"
    assert (fo.calculate(fill_base)["stop"]["stop_trigger_mid"]
            != fo.calculate(fill_dearer)["stop"]["stop_trigger_mid"])

    # Same properties through the main implementation.
    from frictionledger.core.ledger import calculate_trade
    from frictionledger.validation import parse_trade

    def main_trigger(case):
        return calculate_trade(parse_trade(case)).stop_ledger.stop_trigger_mid

    assert main_trigger(base) == main_trigger(dearer)
    assert main_trigger(fill_base) != main_trigger(fill_dearer)


def test_long_short_flat_market_symmetry():
    """Tick-free flat market: LONG and SHORT pay identical friction (V05)."""
    long_case = _golden("FL-A")["input"]
    short_case = _golden("FL-B")["input"]
    long_oracle, short_oracle = fo.calculate(long_case), fo.calculate(short_case)
    assert long_oracle["total_friction"] == short_oracle["total_friction"]
    assert long_oracle["net_pnl"] == short_oracle["net_pnl"]
    mid = Fraction(100)
    assert long_oracle["entry"]["fill_price"] - mid == mid - short_oracle["entry"]["fill_price"]
    assert long_oracle["exit"]["fill_price"] - mid == mid - short_oracle["exit"]["fill_price"]
    assert long_oracle["entry"]["order_side"] == "BUY"
    assert short_oracle["entry"]["order_side"] == "SELL"


def test_canonical_hash_stable_over_100_repetitions():
    case = _golden("FL-G")["input"]
    hashes = {parity_lib.canonical_hash(case) for _ in range(100)}
    assert len(hashes) == 1


# --- mutations (V08, plan section 9.3) ---------------------------------------

# Each mutation must be exposed by at least one golden parity check or
# generated-case parity check (mutated oracle vs correct main).
_MUTATION_WITNESSES = {
    "M1_quote_width_no_half": ["FL-A"],
    "M2_per_fill_halved": ["FL-C"],
    "M3_entry_only_spread": ["FL-A"],
    "M4_exit_only_commission": ["FL-A"],
    "M5_short_sign_inverted": ["FL-B"],
    "M6_entry_fill_uses_mid": ["FL-G"],
    "M7_favourable_slippage": ["FL-A"],
    "M8_tick_rounding_reversed": ["FL-E"],
}


@pytest.mark.parametrize("mutation", fo.MUTATIONS)
def test_mutation_detected_by_golden_parity(mutation):
    detected = False
    for gid in _MUTATION_WITNESSES[mutation]:
        errors, _ = parity_lib.compare_case(_golden(gid)["input"], mutation=mutation)
        if errors:
            detected = True
    assert detected, f"mutation {mutation} survived its golden witnesses"


@pytest.mark.parametrize("mutation", fo.MUTATIONS)
def test_mutation_detected_by_generated_parity(mutation):
    detected = False
    for case in casegen.generate_cases(seed=20261129, count=200):
        errors, _ = parity_lib.compare_case(case, mutation=mutation)
        if errors:
            detected = True
            break
    assert detected, f"mutation {mutation} survived 200 generated cases"
