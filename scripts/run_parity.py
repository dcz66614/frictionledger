"""Parity report runner (P050-T007 acceptance command).

    python scripts/run_parity.py --seed 20261129 --cases 1000

Runs the 7 valid golden fixtures plus ``--cases`` generated cases
through the Decimal main implementation and the independent Fraction
oracle. Prints a deterministic report (case counts, pass counts,
exact-match counts, max absolute error, seed, and the SHA-256 of the
canonical per-case result lines). Exit code 0 if and only if parity
is 100% and the main implementation reproduces every Golden expected
value exactly (F10: zero tolerance against Golden files).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "oracle"))
sys.path.insert(0, str(ROOT / "src"))

import casegen  # noqa: E402
import parity_lib  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=casegen.DEFAULT_SEED)
    parser.add_argument("--cases", type=int, default=1000)
    parser.add_argument("--out", type=Path, default=None, help="also write the report JSON here")
    args = parser.parse_args()

    golden_dir = ROOT / "tests" / "golden"
    goldens = []
    for gid in ["FL-A", "FL-B", "FL-C", "FL-D", "FL-E", "FL-F", "FL-G"]:
        goldens.append(json.loads((golden_dir / f"{gid}.json").read_text(encoding="utf-8")))
    generated = casegen.generate_cases(seed=args.seed, count=args.cases)

    lines: list[str] = []
    failures: list[dict] = []
    worst = Fraction(0)
    passed = 0
    exact_match_cases = 0
    golden_exact_match_cases = 0
    golden_exact_failures: list[dict] = []
    for golden in goldens:
        exact_errors = parity_lib.compare_main_to_expected(golden["input"], golden["expected"])
        if not exact_errors:
            golden_exact_match_cases += 1
        else:
            golden_exact_failures.append({"trade_id": golden["input"]["trade_id"], "errors": exact_errors})
    for group, cases in (("golden", [g["input"] for g in goldens]), ("generated", generated)):
        for case in cases:
            errors, case_worst = parity_lib.compare_case(case)
            worst = max(worst, case_worst)
            exact = case_worst == 0
            if exact:
                exact_match_cases += 1
            status = "PASS" if not errors else "FAIL"
            if not errors:
                passed += 1
            else:
                failures.append({"trade_id": case["trade_id"], "errors": errors})
            lines.append(
                f"{group}\t{case['trade_id']}\t{status}\t"
                f"exact={'yes' if exact else 'no'}\t"
                f"max_err={case_worst.numerator}/{case_worst.denominator}\t"
                f"oracle_sha256={parity_lib.canonical_hash(case)}"
            )

    total = len(goldens) + len(generated)
    report_sha = hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()
    report = {
        "seed": args.seed,
        "golden_cases": len(goldens),
        "generated_cases": len(generated),
        "total_cases": total,
        "passed": passed,
        "failed": total - passed,
        "parity_percent": "100" if passed == total else str(round(passed / total * 100, 4)),
        "exact_match_cases": exact_match_cases,
        "golden_exact_match_cases": golden_exact_match_cases,
        "max_abs_error": parity_lib.fraction_to_decimal_string(worst),
        "max_abs_error_fraction": f"{worst.numerator}/{worst.denominator}",
        "tolerance": "1e-12",
        "report_sha256": report_sha,
        "failures": failures[:10],
        "golden_exact_failures": golden_exact_failures[:10],
    }
    print(json.dumps(report, indent=2))
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 0 if passed == total and golden_exact_match_cases == len(goldens) else 1


if __name__ == "__main__":
    raise SystemExit(main())
