"""End-to-end CLI tests (P050-T010, PROJECT_BOOK §7.3 / V13).

Unlike ``tests/unit/test_cli.py`` (in-process ``main()`` calls), these
tests drive the real interpreter entry point
``python -m frictionledger ...`` in a subprocess, exactly as a user
runs it, and assert on exit codes, stdout/stderr and the files the
commands write. Covers FR12 (CLI surface) and FR10 (exports).
"""

from __future__ import annotations

import csv
import io
import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = REPO_ROOT / "examples"


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    src = str(REPO_ROOT / "src")
    env["PYTHONPATH"] = src + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run(
        [sys.executable, "-m", "frictionledger", *args],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_fr12_cli_validate_trade_subprocess() -> None:
    result = run_cli("validate", str(EXAMPLES / "FL-A.json"))
    assert result.returncode == 0, result.stderr
    assert "OK FL-A" in result.stdout


def test_fr12_cli_validate_batch_subprocess() -> None:
    result = run_cli("validate", str(EXAMPLES / "batch-100.json"))
    assert result.returncode == 0, result.stderr
    assert "OK batch trades=100" in result.stdout


def test_fr12_cli_calculate_subprocess_writes_report(tmp_path: Path) -> None:
    out = tmp_path / "FL-A.report.json"
    result = run_cli("calculate", str(EXAMPLES / "FL-A.json"), "--out", str(out))
    assert result.returncode == 0, result.stderr
    # §8.1 FL-A: gross 0, friction 4, net -4, 40 bps.
    assert "gross_pnl=0" in result.stdout
    assert "total_friction=4" in result.stdout
    assert "net_pnl=-4" in result.stdout
    assert "friction_bps=40" in result.stdout
    assert "spread_convention=QUOTE_WIDTH" in result.stdout

    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["schema"] == "frictionledger.report/v1"
    assert report["trade_count"] == 1
    row = report["rows"][0]
    assert row["trade_id"] == "FL-A"
    assert row["net_pnl"] == "-4"
    assert row["entry_ledger"]["fill_price"] == "100.15"
    assert row["exit_ledger"]["fill_price"] == "99.85"


def test_fr12_cli_calculate_stop_subprocess() -> None:
    result = run_cli("calculate", str(EXAMPLES / "FL-D-stop.json"))
    assert result.returncode == 0, result.stderr
    assert "stop_anchor=" in result.stdout
    assert "stop_trigger_mid=" in result.stdout
    assert "net_pnl_at_stop=" in result.stdout


def test_fr10_cli_batch_subprocess_exports(tmp_path: Path) -> None:
    csv_path = tmp_path / "ledger.csv"
    json_path = tmp_path / "report.json"
    result = run_cli(
        "batch",
        str(EXAMPLES / "batch-100.json"),
        "--csv",
        str(csv_path),
        "--json",
        str(json_path),
    )
    assert result.returncode == 0, result.stderr
    assert "trades=100" in result.stdout

    report = json.loads(json_path.read_text(encoding="utf-8"))
    assert report["trade_count"] == 100
    assert len(report["rows"]) == 100

    rows = list(csv.reader(io.StringIO(csv_path.read_text(encoding="utf-8"))))
    assert rows[0][0] == "trade_id"
    assert "spread_convention" in rows[0]
    # Header + two leg rows per trade.
    assert len(rows) == 1 + 2 * 100


def test_cli_invalid_input_subprocess_exit_2(tmp_path: Path) -> None:
    data = json.loads((EXAMPLES / "FL-A.json").read_text(encoding="utf-8"))
    data["entry"]["spread_bps"] = "-5"
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(data), encoding="utf-8")
    result = run_cli("validate", str(bad))
    assert result.returncode == 2
    assert "INVALID_INPUT" in result.stderr
    assert "entry.spread_bps" in result.stderr


def test_cli_missing_file_subprocess_exit_2(tmp_path: Path) -> None:
    result = run_cli("calculate", str(tmp_path / "does-not-exist.json"))
    assert result.returncode == 2
    assert result.stderr.strip() != ""
