"""CLI tests for FrictionLedger (P050-T006, PROJECT_BOOK §7.3).

Covers the three acceptance commands plus the failure contract: invalid
input exits non-zero with the field-level error on stderr.
"""

from __future__ import annotations

import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from frictionledger.cli import main

REPO_ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = REPO_ROOT / "examples"


def _invalid_trade_file(tmp_path: Path) -> Path:
    data = json.loads((EXAMPLES / "FL-A.json").read_text(encoding="utf-8"))
    data["quantity"] = 10.5  # JSON float: rejected at field "quantity"
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_validate_trade_exit_zero(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["validate", str(EXAMPLES / "FL-A.json")]) == 0
    out = capsys.readouterr().out
    assert "OK FL-A" in out


def test_validate_batch_exit_zero(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["validate", str(EXAMPLES / "batch-100.json")]) == 0
    assert "OK batch trades=100" in capsys.readouterr().out


def test_validate_invalid_exit_nonzero_field_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _invalid_trade_file(tmp_path)
    assert main(["validate", str(path)]) != 0
    err = capsys.readouterr().err
    assert "INVALID_INPUT" in err
    assert "quantity" in err


def test_validate_missing_file_exit_nonzero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["validate", str(tmp_path / "nope.json")]) != 0
    assert "INVALID_INPUT" in capsys.readouterr().err


def test_calculate_writes_report_and_prints_summary(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out_path = tmp_path / "build" / "FL-A.report.json"
    code = main(
        ["calculate", str(EXAMPLES / "FL-A.json"), "--out", str(out_path)]
    )
    assert code == 0
    stdout = capsys.readouterr().out
    assert "net_pnl=-4" in stdout
    assert "total_friction=4" in stdout
    assert "calculation_version=frictionledger.calc/v1" in stdout

    report = json.loads(out_path.read_text(encoding="utf-8"))
    assert report["schema"] == "frictionledger.report/v1"
    assert report["trade_count"] == 1
    row = report["rows"][0]
    assert row["trade_id"] == "FL-A"
    assert Decimal(row["net_pnl"]) == Decimal("-4.00")
    assert Decimal(row["total_friction"]) == Decimal("4.00")


def test_calculate_without_out_still_prints_summary(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["calculate", str(EXAMPLES / "FL-A.json")]) == 0
    assert "net_pnl=-4" in capsys.readouterr().out


def test_calculate_stop_trade_prints_stop_line(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["calculate", str(EXAMPLES / "FL-D-stop.json")]) == 0
    out = capsys.readouterr().out
    assert "stop_trigger_mid=99" in out
    assert "exit_fill_price=" in out
    assert "net_pnl_at_stop=" in out


def test_calculate_invalid_exit_nonzero_no_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bad = _invalid_trade_file(tmp_path)
    out_path = tmp_path / "should-not-exist.json"
    assert main(["calculate", str(bad), "--out", str(out_path)]) != 0
    assert "quantity" in capsys.readouterr().err
    assert not out_path.exists()


def test_batch_writes_csv_and_json_and_prints_totals(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    csv_path = tmp_path / "build" / "ledger.csv"
    json_path = tmp_path / "build" / "report.json"
    code = main(
        [
            "batch",
            str(EXAMPLES / "batch-100.json"),
            "--csv",
            str(csv_path),
            "--json",
            str(json_path),
        ]
    )
    assert code == 0
    stdout = capsys.readouterr().out
    assert "trades=100" in stdout

    report = json.loads(json_path.read_text(encoding="utf-8"))
    assert report["schema"] == "frictionledger.report/v1"
    assert report["trade_count"] == 100
    totals = report["totals"]
    assert f"gross_pnl={totals['gross_pnl']}" in stdout
    assert f"total_friction={totals['total_friction']}" in stdout
    assert f"net_pnl={totals['net_pnl']}" in stdout
    assert (
        Decimal(totals["gross_pnl"]) - Decimal(totals["net_pnl"])
        == Decimal(totals["total_friction"])
    )

    csv_lines = csv_path.read_text(encoding="utf-8").splitlines()
    assert csv_lines[0].startswith("trade_id,leg,order_side,")
    assert len(csv_lines) == 1 + 2 * 100


def test_batch_invalid_exit_nonzero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = json.loads((EXAMPLES / "batch-100.json").read_text(encoding="utf-8"))
    data["trades"][3]["side"] = "SIDEWAYS"
    bad = tmp_path / "bad-batch.json"
    bad.write_text(json.dumps(data), encoding="utf-8")
    assert main(["batch", str(bad), "--json", str(tmp_path / "r.json")]) != 0
    err = capsys.readouterr().err
    assert "trades[3].side" in err
    assert not (tmp_path / "r.json").exists()


def test_unknown_subcommand_exits_nonzero() -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(["frobnicate"])
    assert excinfo.value.code != 0


def test_module_entry_point_subprocess() -> None:
    """`python -m frictionledger` (§7.3) works as a real process."""
    ok = subprocess.run(
        [sys.executable, "-m", "frictionledger", "validate", "examples/FL-A.json"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert ok.returncode == 0, ok.stderr
    assert "OK FL-A" in ok.stdout

    bad = subprocess.run(
        [sys.executable, "-m", "frictionledger", "validate", "examples/nope.json"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert bad.returncode != 0
    assert "INVALID_INPUT" in bad.stderr
