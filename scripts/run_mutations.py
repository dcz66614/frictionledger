"""Mutation self-check (P050-T007, IMPLEMENTATION_PLAN section 9.3).

Each of the 8 semantic mutations is applied to the *oracle* (producing
the output a defective main implementation would give) and then
confronted with two detectors:

1. golden parity -- mutated oracle vs the correct main implementation
   on the 7 valid golden fixtures;
2. generated parity -- the same comparison over generated cases.

A mutation is KILLED when at least one detector reports a mismatch.
Exit code 0 if and only if all 8 mutations are killed. The printed
table is the reproducible log (seed and case count included).

    python scripts/run_mutations.py --seed 20261129 --cases 200
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "oracle"))
sys.path.insert(0, str(ROOT / "src"))

import casegen  # noqa: E402
import fraction_oracle as fo  # noqa: E402
import parity_lib  # noqa: E402

DESCRIPTIONS = {
    "M1_quote_width_no_half": "QUOTE_WIDTH: /2 deleted",
    "M2_per_fill_halved": "PER_FILL_ADVERSE: wrongly /2",
    "M3_entry_only_spread": "spread charged on entry only",
    "M4_exit_only_commission": "commission charged on exit only",
    "M5_short_sign_inverted": "SHORT entry/exit signs inverted",
    "M6_entry_fill_uses_mid": "ENTRY_FILL anchor uses ENTRY_MID",
    "M7_favourable_slippage": "slippage favours the user",
    "M8_tick_rounding_reversed": "BUY down / SELL up tick rounding",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=casegen.DEFAULT_SEED)
    parser.add_argument("--cases", type=int, default=200)
    args = parser.parse_args()

    golden_dir = ROOT / "tests" / "golden"
    goldens = [
        (gid, json.loads((golden_dir / f"{gid}.json").read_text(encoding="utf-8"))["input"])
        for gid in ["FL-A", "FL-B", "FL-C", "FL-D", "FL-E", "FL-F", "FL-G"]
    ]
    generated = casegen.generate_cases(seed=args.seed, count=args.cases)

    print(f"seed={args.seed} generated_cases={args.cases} golden_cases={len(goldens)}")
    all_killed = True
    for mutation in fo.MUTATIONS:
        golden_witness = None
        for gid, case in goldens:
            errors, _ = parity_lib.compare_case(case, mutation=mutation)
            if errors:
                golden_witness = f"{gid}: {errors[0]}"
                break
        generated_witness = None
        for case in generated:
            errors, _ = parity_lib.compare_case(case, mutation=mutation)
            if errors:
                generated_witness = f"{case['trade_id']}: {errors[0]}"
                break
        killed = golden_witness is not None or generated_witness is not None
        all_killed = all_killed and killed
        print(f"{mutation} [{DESCRIPTIONS[mutation]}]: {'KILLED' if killed else 'SURVIVED'}")
        if golden_witness:
            print(f"  golden witness: {golden_witness}")
        if generated_witness:
            print(f"  generated witness: {generated_witness}")
    print("RESULT:", "all 8 mutations killed" if all_killed else "SURVIVING MUTATIONS PRESENT")
    return 0 if all_killed else 1


if __name__ == "__main__":
    raise SystemExit(main())
