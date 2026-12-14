"""10,000-trade core benchmark (P050-T010, V09).

    python scripts/benchmark_10k.py

Generates 10,000 deterministic synthetic trades (seed 20261129,
integer-only generation, decimal-string inputs), parses them once,
then times the core ``calculate_batch`` three times and reports the
median against the frozen threshold of 3 seconds. The VM
environment (CPU, RAM, Python) is recorded with the result. The
threshold is never adjusted here: a median above 3 s writes FAIL
and exits non-zero for the coordinator to route into a FIX task.

Outputs: ``evidence/performance/BENCHMARK.md`` and
``evidence/performance/benchmark_10k.json``.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import random
import statistics
import sys
import time
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from frictionledger.core.ledger import calculate_batch  # noqa: E402
from frictionledger.io import decimal_str  # noqa: E402
from frictionledger.validation import parse_trade  # noqa: E402

SEED = 20261129
TRADE_COUNT = 10_000
RUNS = 3
THRESHOLD_SECONDS = 3.0


def _money(rng: random.Random, lo_cents: int, hi_cents: int) -> str:
    cents = rng.randint(lo_cents, hi_cents)
    return f"{cents // 100}.{cents % 100:02d}"


def _bps(rng: random.Random, hi: int) -> str:
    if rng.random() < 0.08:
        return "0"
    value = rng.randint(0, hi * 2)
    return str(value // 2) if value % 2 == 0 else f"{value // 2}.5"


def _commission(rng: random.Random) -> dict:
    return {
        "fixed_per_order": rng.choice(["0", "0", "0.25", "0.50", "1", "1.99"]),
        "per_unit": rng.choice(["0", "0", "0.001", "0.01", "0.02"]),
        "notional_rate": rng.choice(["0", "0.0001", "0.0005", "0.001", "0.0025"]),
        "minimum": rng.choice(["0", "0", "0.50", "1.00", "2.50"]),
    }


def generate_trade_dicts(seed: int = SEED, count: int = TRADE_COUNT) -> list[dict]:
    rng = random.Random(seed)
    dicts: list[dict] = []
    for index in range(count):
        case = {
            "schema": "frictionledger.trade/v1",
            "trade_id": f"BENCH-{index:05d}",
            "currency": "USD",
            "side": rng.choice(["LONG", "SHORT"]),
            "quantity": str(rng.randint(1, 500)),
            "multiplier": rng.choice(["1", "1", "1", "10", "100", "0.5", "2.5"]),
            "spread_convention": rng.choice(["QUOTE_WIDTH", "PER_FILL_ADVERSE"]),
            "entry": {
                "mid_price": _money(rng, 1000, 200000),
                "spread_bps": _bps(rng, 200),
                "slippage_bps": _bps(rng, 100),
            },
            "exit": {
                "mid_price": _money(rng, 1000, 200000),
                "spread_bps": _bps(rng, 200),
                "slippage_bps": _bps(rng, 100),
            },
            "commission_entry": _commission(rng),
            "commission_exit": _commission(rng),
            "tick_size": rng.choice(["0", "0", "0.01", "0.05", "0.10", "0.25"]),
            "currency_decimals": rng.choice([2, 2, 2, 0, 3, 4]),
        }
        if rng.random() < 0.3:
            case["stop"] = {
                "loss_pct": rng.choice(["0.005", "0.01", "0.02", "0.05", "0.1"]),
                "anchor": rng.choice(["ENTRY_MID", "ENTRY_FILL"]),
            }
        dicts.append(case)
    return dicts


def environment() -> dict:
    cpu_model = "unknown"
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("model name"):
                cpu_model = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    ram_total = "unknown"
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemTotal:"):
                ram_total = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    return {
        "platform": platform.platform(),
        "cpu_model": cpu_model,
        "cpu_count": os.cpu_count(),
        "ram_total": ram_total,
        "python": platform.python_version(),
        "python_executable": sys.executable,
    }


def main() -> int:
    env = environment()
    trade_dicts = generate_trade_dicts()

    parse_start = time.perf_counter()
    trades = [parse_trade(data) for data in trade_dicts]
    parse_seconds = time.perf_counter() - parse_start

    timings: list[float] = []
    checksums: list[str] = []
    for _ in range(RUNS):
        start = time.perf_counter()
        report = calculate_batch(trades)
        timings.append(time.perf_counter() - start)
        assert report.trade_count == TRADE_COUNT
        for row in report.rows:
            assert row.gross_pnl - row.net_pnl == row.total_friction, row.trade_id
        checksum_source = "|".join(
            decimal_str(value)
            for value in (
                report.totals.gross_pnl,
                report.totals.total_friction,
                report.totals.net_pnl,
            )
        )
        checksums.append(hashlib.sha256(checksum_source.encode("utf-8")).hexdigest())

    median = statistics.median(timings)
    passed = median <= THRESHOLD_SECONDS and len(set(checksums)) == 1
    result = {
        "seed": SEED,
        "trades": TRADE_COUNT,
        "runs": RUNS,
        "threshold_seconds": THRESHOLD_SECONDS,
        "parse_seconds": round(parse_seconds, 4),
        "calculate_seconds": [round(value, 4) for value in timings],
        "median_seconds": round(median, 4),
        "totals_checksum_sha256": checksums[0],
        "checksums_identical": len(set(checksums)) == 1,
        "conservation_rows_checked": TRADE_COUNT,
        "environment": env,
        "verdict": "PASS" if passed else "FAIL",
    }

    out_dir = ROOT / "evidence" / "performance"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "benchmark_10k.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "# Benchmark — 10,000-trade core calculation (V09)",
        "",
        f"- Verdict: **{result['verdict']}** (median {result['median_seconds']}s "
        f"vs threshold {THRESHOLD_SECONDS}s)",
        f"- Seed: {SEED}; trades: {TRADE_COUNT}; runs: {RUNS} (median reported)",
        f"- Parse time (excluded from gate): {result['parse_seconds']}s",
        "- Calculate times: " + ", ".join(f"{value}s" for value in result["calculate_seconds"]),
        f"- Totals checksum (SHA-256, identical across runs): `{checksums[0]}`",
        f"- Conservation checked on all {TRADE_COUNT} rows per run: "
        "`gross_pnl - net_pnl == total_friction`",
        "",
        "## VM environment",
        "",
        f"- Platform: {env['platform']}",
        f"- CPU: {env['cpu_model']} ({env['cpu_count']} logical cores)",
        f"- RAM total: {env['ram_total']}",
        f"- Python: {env['python']} ({env['python_executable']})",
        "",
        "Generation is deterministic (seed 20261129, integer-only); "
        "inputs mix LONG/SHORT, both spread conventions, tick on/off, "
        "stop on/off and varied commissions. Reproduce with "
        "`python scripts/benchmark_10k.py`.",
        "",
    ]
    (out_dir / "BENCHMARK.md").write_text("\n".join(lines), encoding="utf-8")

    print(json.dumps(result, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
