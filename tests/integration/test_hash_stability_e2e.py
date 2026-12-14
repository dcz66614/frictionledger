"""Hash-stability / reproducibility tests (P050-T010, V12).

The same input is loaded, calculated and exported 100 times; the
canonical SHA-256 of the report (JSON re-serialized with sorted keys
and compact separators, so only content matters) and the raw export
bytes must be identical on every iteration. The standalone runner
``scripts/hash_stability.py`` produces the archived log under
``evidence/tests/``.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from frictionledger.io import (
    calculate_batch,
    ledger_csv_text,
    load_batch_json,
    load_trade_json,
    report_to_json_text,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = REPO_ROOT / "examples"
ITERATIONS = 100


def canonical_sha256(report_text: str) -> str:
    canonical = json.dumps(
        json.loads(report_text),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def test_v12_report_hash_stable_100_runs_batch100() -> None:
    canonical_hashes: set[str] = set()
    raw_hashes: set[str] = set()
    csv_hashes: set[str] = set()
    for _ in range(ITERATIONS):
        trades = load_batch_json(EXAMPLES / "batch-100.json")
        report = calculate_batch(trades)
        text = report_to_json_text(report)
        canonical_hashes.add(canonical_sha256(text))
        raw_hashes.add(hashlib.sha256(text.encode("utf-8")).hexdigest())
        csv_hashes.add(
            hashlib.sha256(ledger_csv_text(report).encode("utf-8")).hexdigest()
        )
    assert len(canonical_hashes) == 1, canonical_hashes
    assert len(raw_hashes) == 1, raw_hashes
    assert len(csv_hashes) == 1, csv_hashes


def test_v12_report_hash_stable_100_runs_single_trade() -> None:
    hashes = {
        canonical_sha256(
            report_to_json_text(
                calculate_batch([load_trade_json(EXAMPLES / "FL-D-stop.json")])
            )
        )
        for _ in range(ITERATIONS)
    }
    assert len(hashes) == 1, hashes
