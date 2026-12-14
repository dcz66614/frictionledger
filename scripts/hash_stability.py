"""100-run hash-stability evidence runner (P050-T010, V12).

    python scripts/hash_stability.py

Repeats load -> calculate -> export 100 times for batch-100 and
for the FL-D-stop single trade, hashing the canonical report JSON
(sorted keys, compact separators) each time. Writes the archived
log to ``evidence/tests/hash_stability.log`` and exits non-zero
unless every iteration produced the identical hash.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from frictionledger.io import (  # noqa: E402
    calculate_batch,
    ledger_csv_text,
    load_batch_json,
    load_trade_json,
    report_to_json_text,
)

ITERATIONS = 100


def canonical_sha256(report_text: str) -> str:
    canonical = json.dumps(
        json.loads(report_text),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def run_case(name: str, load_and_report) -> dict:
    canonical: list[str] = []
    raw: list[str] = []
    csv_hashes: list[str] = []
    for _ in range(ITERATIONS):
        report = load_and_report()
        text = report_to_json_text(report)
        canonical.append(canonical_sha256(text))
        raw.append(hashlib.sha256(text.encode("utf-8")).hexdigest())
        csv_hashes.append(
            hashlib.sha256(ledger_csv_text(report).encode("utf-8")).hexdigest()
        )
    return {
        "case": name,
        "iterations": ITERATIONS,
        "canonical_unique": len(set(canonical)),
        "canonical_sha256": canonical[0],
        "raw_unique": len(set(raw)),
        "raw_sha256": raw[0],
        "csv_unique": len(set(csv_hashes)),
        "csv_sha256": csv_hashes[0],
        "passed": len(set(canonical)) == len(set(raw)) == len(set(csv_hashes)) == 1,
    }


def main() -> int:
    cases = [
        run_case(
            "batch-100",
            lambda: calculate_batch(load_batch_json(ROOT / "examples" / "batch-100.json")),
        ),
        run_case(
            "FL-D-stop",
            lambda: calculate_batch([load_trade_json(ROOT / "examples" / "FL-D-stop.json")]),
        ),
    ]
    passed = all(case["passed"] for case in cases)
    lines = [
        f"hash-stability iterations={ITERATIONS} seed_inputs=examples/batch-100.json,examples/FL-D-stop.json",
    ]
    for case in cases:
        lines.append(
            f"{case['case']}: canonical_unique={case['canonical_unique']} "
            f"canonical_sha256={case['canonical_sha256']} "
            f"raw_unique={case['raw_unique']} raw_sha256={case['raw_sha256']} "
            f"csv_unique={case['csv_unique']} csv_sha256={case['csv_sha256']} "
            f"{'PASS' if case['passed'] else 'FAIL'}"
        )
    lines.append(f"RESULT: {'PASS' if passed else 'FAIL'}")
    log_text = "\n".join(lines) + "\n"
    out = ROOT / "evidence" / "tests" / "hash_stability.log"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(log_text, encoding="utf-8")
    print(log_text, end="")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
