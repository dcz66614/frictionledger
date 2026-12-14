"""Regenerate golden ``expected`` values from the independent oracle.

Provenance rule (P050-T007): expected values come only from
``tests/oracle/fraction_oracle.py`` (PROJECT_BOOK section 6 formulas).
Before writing, the section-8 book-given values for FL-A (8.1), FL-C
(8.2) and FL-F/FL-G (8.3 triggers) are checked item-for-item against
the oracle; any disagreement aborts the generation instead of bending
the expectation. FL-H stays a rejection case (INVALID_INPUT).

Usage: python scripts/gen_golden.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "oracle"))

import fraction_oracle as fo  # noqa: E402

GOLDEN_DIR = ROOT / "tests" / "golden"


def fmt(value) -> str:
    """Book-style rendering: terminating decimals padded to >= 2 places
    (the section-8 tables write 100.15 / -4.00 / 99.00); non-terminating
    values keep the exact ``p/q`` form."""
    text = fo.fmt_fraction(value)
    if "/" in text:
        return text
    if "." not in text:
        return text + ".00"
    whole, frac = text.split(".")
    return whole + "." + frac.ljust(2, "0")

# PROJECT_BOOK section-8 values, transcribed from the book (not from code).
BOOK_CHECKS = {
    "FL-A": {  # section 8.1 table
        "entry_fill": "100.15", "exit_fill": "99.85", "spread_per_fill_bps": "10",
        "entry_spread_cost": "1", "exit_spread_cost": "1",
        "entry_slippage_cost": "0.5", "exit_slippage_cost": "0.5",
        "entry_commission": "0.5", "exit_commission": "0.5",
        "gross_pnl": "0", "total_friction": "4", "net_pnl": "-4", "friction_bps": "40",
    },
    "FL-C": {  # section 8.2
        "entry_fill": "100.25", "exit_fill": "99.75", "spread_per_fill_bps": "20",
        "round_trip_spread_cost": "4", "round_trip_slippage_cost": "1",
        "round_trip_commission": "1", "gross_pnl": "0", "net_pnl": "-6",
    },
    "FL-F": {"entry_fill": "100.15", "stop_trigger_mid": "99"},        # section 8.3 ENTRY_MID
    "FL-G": {"entry_fill": "100.15", "stop_trigger_mid": "99.1485"},   # section 8.3 ENTRY_FILL
}


def full_expected(oracle: dict) -> dict:
    e, x = oracle["entry"], oracle["exit"]
    expected = {
        "entry_order_side": e["order_side"],
        "exit_order_side": x["order_side"],
        "entry_fill": fmt(e["fill_price"]),
        "exit_fill": fmt(x["fill_price"]),
        "entry_spread_per_fill_bps": fmt(e["spread_per_fill_bps"]),
        "exit_spread_per_fill_bps": fmt(x["spread_per_fill_bps"]),
        "spread_per_fill_bps": fmt(e["spread_per_fill_bps"]),
        "entry_spread_cost": fmt(e["spread_cost"]),
        "exit_spread_cost": fmt(x["spread_cost"]),
        "entry_slippage_cost": fmt(e["slippage_cost"]),
        "exit_slippage_cost": fmt(x["slippage_cost"]),
        "entry_rounding_cost": fmt(e["rounding_cost"]),
        "exit_rounding_cost": fmt(x["rounding_cost"]),
        "entry_commission": fmt(e["commission"]),
        "exit_commission": fmt(x["commission"]),
        "round_trip_spread_cost": fmt(e["spread_cost"] + x["spread_cost"]),
        "round_trip_slippage_cost": fmt(e["slippage_cost"] + x["slippage_cost"]),
        "round_trip_commission": fmt(e["commission"] + x["commission"]),
        "gross_pnl": fmt(oracle["gross_pnl"]),
        "total_friction": fmt(oracle["total_friction"]),
        "net_pnl": fmt(oracle["net_pnl"]),
        "friction_bps": fmt(oracle["friction_bps"]),
    }
    if oracle["stop"] is not None:
        s = oracle["stop"]
        expected.update({
            "stop_anchor": s["anchor"],
            "stop_anchor_price": fmt(s["anchor_price"]),
            "stop_trigger_mid": fmt(s["stop_trigger_mid"]),
            "stop_exit_fill": fmt(s["exit_fill_price"]),
            "stop_exit_spread_cost": fmt(s["exit_spread_cost"]),
            "stop_exit_slippage_cost": fmt(s["exit_slippage_cost"]),
            "stop_exit_rounding_cost": fmt(s["exit_rounding_cost"]),
            "stop_exit_commission": fmt(s["exit_commission"]),
            "net_pnl_at_stop": fmt(s["net_pnl_at_stop"]),
        })
    return expected


def main() -> int:
    failures = []
    for path in sorted(GOLDEN_DIR.glob("FL-*.json")):
        golden = json.loads(path.read_text(encoding="utf-8"))
        gid = golden["id"]
        if gid == "FL-H":
            try:
                fo.calculate(golden["input"])
                failures.append("FL-H: oracle accepted an input the book rejects")
            except fo.OracleInvalidInput as exc:
                if exc.field != golden["expected"]["field"]:
                    failures.append(f"FL-H: oracle field {exc.field} != expected {golden['expected']['field']}")
                else:
                    print(f"{gid}: rejection confirmed ({exc})")
            continue

        expected = full_expected(fo.calculate(golden["input"]))
        for key, book_value in BOOK_CHECKS.get(gid, {}).items():
            if fo.parse_expected(expected[key]) != fo.parse_expected(book_value):
                failures.append(f"{gid}.{key}: oracle={expected[key]} book={book_value}")
        golden["expected"] = expected
        golden["expected_source"] = (
            "tests/oracle/fraction_oracle.py (PROJECT_BOOK section 6); "
            "section-8 book values verified item-for-item by scripts/gen_golden.py"
        )
        path.write_text(json.dumps(golden, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{gid}: expected written ({len(expected)} fields)")

    if failures:
        print("BOOK-CHECK FAILURES (generation aborted values kept for inspection):")
        for failure in failures:
            print(" -", failure)
        return 1
    print("All section-8 book checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
