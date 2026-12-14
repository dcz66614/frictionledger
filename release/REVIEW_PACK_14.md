# REVIEW_PACK_14.md — P050 FrictionLedger T011 review pack 14/22

## FILE: tests/integration/test_batch_pipeline_e2e.py LINES 1-164 FILE_SHA256 cfe688bab4056d15d38d3e2bc640cf30a57f57094e5f9cbef914d4673e5e6d78 FILE_BYTES 5854

```text
"""Batch pipeline end-to-end tests (P050-T010, FR09/FR10, V03/V13).

Full chain on ``examples/batch-100.json``: load -> calculate_batch ->
export JSON + CSV -> re-read both artifacts and prove they agree with
the in-memory report digit for digit (Decimal equality, per-row
conservation ``gross - net == total_friction``).
"""

from __future__ import annotations

import csv
import io
from decimal import Decimal
from pathlib import Path

import pytest

from frictionledger.io import (
    calculate_batch,
    export_ledger_csv,
    export_report_json,
    load_batch_json,
    load_report_json,
)
from frictionledger.models import MAX_BATCH_TRADES, Side
from frictionledger.validation import InvalidInputError, parse_batch

REPO_ROOT = Path(__file__).resolve().parents[2]
BATCH_100 = REPO_ROOT / "examples" / "batch-100.json"


@pytest.fixture(scope="module")
def batch_report():
    trades = load_batch_json(BATCH_100)
    return trades, calculate_batch(trades)


def test_fr09_batch100_loads_and_calculates(batch_report) -> None:
    trades, report = batch_report
    assert len(trades) == 100
    assert report.trade_count == 100
    assert len(report.rows) == 100
    # The synthetic batch exercises both directions (FR01 at batch scale).
    sides = {trade.side for trade in trades}
    assert sides == {Side.LONG, Side.SHORT}


def test_v03_batch100_conservation_every_row(batch_report) -> None:
    _, report = batch_report
    for row in report.rows:
        assert row.gross_pnl - row.net_pnl == row.total_friction, row.trade_id
        leg_sum = (
            row.entry_ledger.spread_cost
            + row.exit_ledger.spread_cost
            + row.entry_ledger.slippage_cost
            + row.exit_ledger.slippage_cost
            + row.entry_ledger.rounding_cost
            + row.exit_ledger.rounding_cost
            + row.entry_ledger.commission
            + row.exit_ledger.commission
        )
        assert leg_sum == row.total_friction, row.trade_id
    totals = report.totals
    assert totals.gross_pnl - totals.net_pnl == totals.total_friction
    assert totals.gross_pnl == sum((r.gross_pnl for r in report.rows), Decimal(0))
    assert totals.total_friction == sum(
        (r.total_friction for r in report.rows), Decimal(0)
    )
    assert totals.net_pnl == sum((r.net_pnl for r in report.rows), Decimal(0))


def test_fr10_batch100_json_export_reread_identical(batch_report, tmp_path: Path) -> None:
    _, report = batch_report
    out = tmp_path / "report.json"
    export_report_json(report, out)
    reread = load_report_json(out)
    assert reread == report


def test_fr10_batch100_csv_export_reread_consistent(batch_report, tmp_path: Path) -> None:
    _, report = batch_report
    out = tmp_path / "ledger.csv"
    export_ledger_csv(report, out)
    rows = list(csv.DictReader(io.StringIO(out.read_text(encoding="utf-8"))))
    assert len(rows) == 200

    by_trade: dict[str, dict[str, dict[str, str]]] = {}
    for row in rows:
        by_trade.setdefault(row["trade_id"], {})[row["leg"]] = row
    assert set(by_trade) == {row.trade_id for row in report.rows}

    for ledger in report.rows:
        legs = by_trade[ledger.trade_id]
        assert set(legs) == {"entry", "exit"}
        csv_friction = sum(
            Decimal(legs[leg][field])
            for leg in ("entry", "exit")
            for field in ("spread_cost", "slippage_cost", "rounding_cost", "commission")
        )
        assert csv_friction == ledger.total_friction, ledger.trade_id
        for leg_name, leg in (
            ("entry", ledger.entry_ledger),
            ("exit", ledger.exit_ledger),
        ):
            assert Decimal(legs[leg_name]["fill_price"]) == leg.fill_price
            assert legs[leg_name]["order_side"] == leg.order_side.value
            assert legs[leg_name]["spread_convention"] == ledger.spread_convention.value


def test_fr10_batch100_exports_byte_deterministic(batch_report, tmp_path: Path) -> None:
    _, report = batch_report
    first_json, second_json = tmp_path / "a.json", tmp_path / "b.json"
    first_csv, second_csv = tmp_path / "a.csv", tmp_path / "b.csv"
    export_report_json(report, first_json)
    export_report_json(report, second_json)
    export_ledger_csv(report, first_csv)
    export_ledger_csv(report, second_csv)
    assert first_json.read_bytes() == second_json.read_bytes()
    assert first_csv.read_bytes() == second_csv.read_bytes()


def _minimal_trade(trade_id: str) -> dict:
    return {
        "schema": "frictionledger.trade/v1",
        "trade_id": trade_id,
        "currency": "USD",
        "side": "LONG",
        "quantity": "1",
        "multiplier": "1",
        "spread_convention": "QUOTE_WIDTH",
        "entry": {"mid_price": "100", "spread_bps": "10", "slippage_bps": "0"},
        "exit": {"mid_price": "100", "spread_bps": "10", "slippage_bps": "0"},
        "commission_entry": {
            "fixed_per_order": "0",
            "per_unit": "0",
            "notional_rate": "0",
            "minimum": "0",
        },
        "commission_exit": {
            "fixed_per_order": "0",
            "per_unit": "0",
            "notional_rate": "0",
            "minimum": "0",
        },
        "tick_size": "0",
        "currency_decimals": 2,
    }


def test_fr09_batch_limit_10000_accepted_10001_rejected() -> None:
    assert MAX_BATCH_TRADES == 10_000
    at_limit = {
        "schema": "frictionledger.batch/v1",
        "trades": [_minimal_trade(f"L-{i:05d}") for i in range(MAX_BATCH_TRADES)],
    }
    assert len(parse_batch(at_limit)) == MAX_BATCH_TRADES

    over_limit = {
        "schema": "frictionledger.batch/v1",
        "trades": [_minimal_trade(f"L-{i:05d}") for i in range(MAX_BATCH_TRADES + 1)],
    }
    with pytest.raises(InvalidInputError) as excinfo:
        parse_batch(over_limit)
    assert excinfo.value.field == "trades"
```

## FILE: tests/integration/test_cli_subprocess_e2e.py LINES 1-118 FILE_SHA256 f12ae08ad11c00b94c6170808d25cce143749edc1bfed9df2154c94451701f83 FILE_BYTES 4080

```text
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
```

## FILE: tests/integration/test_fr_coverage_e2e.py LINES 1-305 FILE_SHA256 cd918ed83a023c6d457ea3289bdb38e73c64e87a37c900528ab98a96f4a500d5 FILE_BYTES 11843

```text
"""FR01-FR12 functional-requirement evidence (P050-T010).

One named test per requirement of PROJECT_BOOK §3.1, exercised
end-to-end through the public core/io APIs (parse -> calculate ->
export). ``docs/FR_EVIDENCE_MAP.md`` maps every FR to these tests
plus the unit/oracle coverage from earlier tasks. Expected values
are the frozen §8 book values or hand-derived Decimal identities,
never copied from the implementation's own output at runtime.
"""

from __future__ import annotations

import copy
import csv
import io
import json
from decimal import Decimal
from pathlib import Path

from frictionledger.core.ledger import calculate_trade, compare_spread_conventions
from frictionledger.core.sensitivity import sensitivity_csv_text, sensitivity_matrix
from frictionledger.core.stops import calculate_stop
from frictionledger.io import (
    calculate_batch,
    ledger_csv_text,
    load_trade_json,
    report_to_dict,
)
from frictionledger.models import OrderSide, SpreadConvention, StopAnchor, StopRule
from frictionledger.validation import parse_trade

REPO_ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = REPO_ROOT / "examples"


def fl_a_dict() -> dict:
    return json.loads((EXAMPLES / "FL-A.json").read_text(encoding="utf-8"))


def fl_a():
    return parse_trade(fl_a_dict())


# --- FR01: LONG and SHORT -----------------------------------------------------


def test_fr01_long_and_short_directions() -> None:
    long_ledger = calculate_trade(fl_a())
    assert long_ledger.entry_ledger.order_side is OrderSide.BUY
    assert long_ledger.exit_ledger.order_side is OrderSide.SELL

    short_data = fl_a_dict()
    short_data["side"] = "SHORT"
    short_ledger = calculate_trade(parse_trade(short_data))
    assert short_ledger.entry_ledger.order_side is OrderSide.SELL
    assert short_ledger.exit_ledger.order_side is OrderSide.BUY
    # Flat market: both directions pay the same friction, gross is 0.
    assert short_ledger.gross_pnl == Decimal(0)
    assert short_ledger.total_friction == long_ledger.total_friction == Decimal(4)
    assert short_ledger.net_pnl == Decimal(-4)
    # SHORT fills mirror: sell entry below mid, buy exit above mid.
    assert short_ledger.entry_ledger.fill_price == Decimal("99.85")
    assert short_ledger.exit_ledger.fill_price == Decimal("100.15")


# --- FR02: one complete round trip (entry leg + exit leg) ---------------------


def test_fr02_round_trip_entry_and_exit_legs() -> None:
    ledger = calculate_trade(fl_a())
    # §8.1: entry BUY fill 100.15, exit SELL fill 99.85.
    assert ledger.entry_ledger.fill_price == Decimal("100.15")
    assert ledger.exit_ledger.fill_price == Decimal("99.85")
    assert ledger.entry_ledger.mid_price == Decimal(100)
    assert ledger.exit_ledger.mid_price == Decimal(100)
    assert ledger.gross_pnl - ledger.net_pnl == ledger.total_friction


# --- FR03: quantity, multiplier, currency, mids, optional tick ----------------


def test_fr03_quantity_multiplier_currency_mid_and_tick() -> None:
    base = calculate_trade(fl_a())

    doubled = fl_a_dict()
    doubled["quantity"] = "20"
    doubled_ledger = calculate_trade(parse_trade(doubled))
    # No tick and purely proportional costs: friction doubles exactly.
    assert doubled_ledger.total_friction == base.total_friction * 2

    multiplied = fl_a_dict()
    multiplied["multiplier"] = "10"
    multiplied_ledger = calculate_trade(parse_trade(multiplied))
    assert multiplied_ledger.total_friction == base.total_friction * 10

    ticked = fl_a_dict()
    ticked["tick_size"] = "0.05"
    ticked["entry"]["spread_bps"] = "21"  # raw fill 100.155 -> BUY rounds up
    ticked_ledger = calculate_trade(parse_trade(ticked))
    assert ticked_ledger.entry_ledger.rounding_cost > 0
    # BUY fill sits on a tick multiple and never below the raw fill.
    assert ticked_ledger.entry_ledger.fill_price % Decimal("0.05") == 0
    assert ticked_ledger.entry_ledger.fill_price >= Decimal("100.155")
    assert ticked_ledger.exit_ledger.rounding_cost >= 0

    report = report_to_dict(calculate_batch([fl_a()]))
    assert report["rows"][0]["trade_id"] == "FL-A"  # currency rides in input schema
    assert fl_a().currency == "USD"


# --- FR04: both spread conventions ---------------------------------------------


def test_fr04_both_spread_conventions() -> None:
    comparison = compare_spread_conventions(fl_a())
    # §8.1 QUOTE_WIDTH friction 4; §8.2 PER_FILL_ADVERSE friction 6.
    assert comparison.quote_width.total_friction == Decimal(4)
    assert comparison.per_fill_adverse.total_friction == Decimal(6)
    assert comparison.friction_delta == Decimal(2)
    assert comparison.quote_width.entry_ledger.spread_per_fill_bps == Decimal(10)
    assert comparison.per_fill_adverse.entry_ledger.spread_per_fill_bps == Decimal(20)
    assert comparison.quote_width.spread_convention is SpreadConvention.QUOTE_WIDTH
    assert (
        comparison.per_fill_adverse.spread_convention
        is SpreadConvention.PER_FILL_ADVERSE
    )


# --- FR05: per-leg spread and slippage inputs ----------------------------------


def test_fr05_per_leg_spread_and_slippage_inputs() -> None:
    changed = fl_a_dict()
    changed["entry"]["spread_bps"] = "40"
    changed["entry"]["slippage_bps"] = "10"
    ledger = calculate_trade(parse_trade(changed))
    base = calculate_trade(fl_a())
    # Entry costs move, exit costs are untouched.
    assert ledger.entry_ledger.spread_cost == Decimal(2)  # 20 bps/fill on 1000
    assert ledger.entry_ledger.slippage_cost == Decimal(1)
    assert ledger.exit_ledger.spread_cost == base.exit_ledger.spread_cost
    assert ledger.exit_ledger.slippage_cost == base.exit_ledger.slippage_cost


# --- FR06: per-leg commission schedule (fixed/per-unit/notional/minimum) -------


def test_fr06_per_leg_commission_schedule_components() -> None:
    data = fl_a_dict()
    data["commission_entry"] = {
        "fixed_per_order": "1",
        "per_unit": "0.10",
        "notional_rate": "0.001",
        "minimum": "0",
    }
    data["commission_exit"] = {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0001",
        "minimum": "3",
    }
    ledger = calculate_trade(parse_trade(data))
    # Entry: 1 + 10*0.10 + 1001.50*0.001 = 3.0015 -> 3.00 (2dp half-up).
    assert ledger.entry_ledger.commission == Decimal("3.00")
    # Exit raw fee 0.09985 is below the 3.00 minimum: minimum binds.
    assert ledger.exit_ledger.commission == Decimal("3.00")


# --- FR07: itemized cost outputs ------------------------------------------------


def test_fr07_itemized_cost_outputs() -> None:
    ledger = calculate_trade(fl_a())
    items = [
        ledger.entry_ledger.spread_cost,
        ledger.exit_ledger.spread_cost,
        ledger.entry_ledger.slippage_cost,
        ledger.exit_ledger.slippage_cost,
        ledger.entry_ledger.rounding_cost,
        ledger.exit_ledger.rounding_cost,
        ledger.entry_ledger.commission,
        ledger.exit_ledger.commission,
    ]
    assert sum(items, Decimal(0)) == ledger.total_friction == Decimal(4)

    report = report_to_dict(calculate_batch([fl_a()]))
    entry = report["rows"][0]["entry_ledger"]
    for field in ("spread_cost", "slippage_cost", "rounding_cost", "commission"):
        assert field in entry
    assert entry["spread_cost"] == "1"
    assert entry["slippage_cost"] == "0.5"
    assert entry["commission"] == "0.5"

    rows = list(csv.DictReader(io.StringIO(ledger_csv_text(calculate_batch([fl_a()])))))
    assert [row["leg"] for row in rows] == ["entry", "exit"]
    assert rows[0]["spread_cost"] == "1"
    assert rows[1]["commission"] == "0.5"


# --- FR08: stop-loss percent with ENTRY_MID / ENTRY_FILL anchors ----------------


def test_fr08_stop_anchors_entry_mid_and_entry_fill() -> None:
    trade = load_trade_json(EXAMPLES / "FL-D-stop.json")
    assert trade.stop is not None
    loss_pct = trade.stop.loss_pct

    mid_stop = calculate_stop(trade, StopRule(loss_pct=loss_pct, anchor=StopAnchor.ENTRY_MID))
    fill_stop = calculate_stop(
        trade, StopRule(loss_pct=loss_pct, anchor=StopAnchor.ENTRY_FILL)
    )
    # Trigger (mid basis) and simulated exit fill are separate fields.
    assert mid_stop.stop_trigger_mid != mid_stop.exit_fill_price
    assert mid_stop.net_pnl_at_stop < 0
    # LONG with adverse entry fill above mid: ENTRY_FILL trigger is higher.
    assert fill_stop.stop_trigger_mid > mid_stop.stop_trigger_mid

    # ENTRY_MID trigger must not move when entry costs change; ENTRY_FILL must.
    wider = copy.deepcopy(json.loads((EXAMPLES / "FL-D-stop.json").read_text("utf-8")))
    wider["entry"]["spread_bps"] = "60"
    wider_trade = parse_trade(wider)
    wider_mid = calculate_stop(
        wider_trade, StopRule(loss_pct=loss_pct, anchor=StopAnchor.ENTRY_MID)
    )
    wider_fill = calculate_stop(
        wider_trade, StopRule(loss_pct=loss_pct, anchor=StopAnchor.ENTRY_FILL)
    )
    assert wider_mid.stop_trigger_mid == mid_stop.stop_trigger_mid
    assert wider_fill.stop_trigger_mid != fill_stop.stop_trigger_mid


# --- FR09: single calculation and batch up to 10,000 ----------------------------


def test_fr09_single_and_batch_calculation() -> None:
    single = calculate_batch([fl_a()])
    assert single.trade_count == 1
    assert single.rows[0].net_pnl == Decimal(-4)

    doubled_batch = calculate_batch([fl_a(), fl_a()])
    assert doubled_batch.trade_count == 2
    assert doubled_batch.totals.total_friction == Decimal(8)
    # The 10,000 limit itself is proven in
    # test_batch_pipeline_e2e.test_fr09_batch_limit_10000_accepted_10001_rejected
    # and at full scale by scripts/benchmark_10k.py.


# --- FR10: JSON report and CSV ledger export ------------------------------------


def test_fr10_json_and_csv_export() -> None:
    report = calculate_batch([fl_a()])
    as_dict = report_to_dict(report)
    assert as_dict["schema"] == "frictionledger.report/v1"
    assert as_dict["totals"] == {
        "gross_pnl": "0",
        "total_friction": "4",
        "net_pnl": "-4",
    }
    # JSON round-trip through text keeps exact decimal strings.
    reparsed = json.loads(json.dumps(as_dict))
    assert reparsed["rows"][0]["friction_bps"] == "40"

    csv_text = ledger_csv_text(report)
    assert csv_text.splitlines()[0].startswith("trade_id,leg,order_side")
    assert "QUOTE_WIDTH" in csv_text


# --- FR11: scenario sensitivity comparison and charts data ----------------------


def test_fr11_sensitivity_matrix_and_export() -> None:
    matrix = sensitivity_matrix(
        fl_a(),
        [Decimal(0), Decimal(20), Decimal(40)],
        [Decimal(0), Decimal(5)],
    )
    cell = matrix.cell_at(Decimal(20), Decimal(5))
    assert cell.net_pnl == Decimal(-4)  # FL-A operating point, §8.1
    assert cell.total_friction == Decimal(4)
    zero = matrix.cell_at(Decimal(0), Decimal(0))
    # No spread/slippage: only the two 0.50 commissions remain.
    assert zero.total_friction == Decimal(1)
    assert zero.net_pnl == Decimal(-1)

    csv_text = sensitivity_csv_text(matrix)
    rows = list(csv.DictReader(io.StringIO(csv_text)))
    assert len(rows) == 6
    assert {row["spread_convention"] for row in rows} == {"QUOTE_WIDTH"}


# --- FR12: CLI and local UI, no network needed ----------------------------------


def test_fr12_public_surfaces_exist_and_compute_offline() -> None:
    # CLI surface is exercised in test_cli_subprocess_e2e.py and the UI
    # in test_ui_flow_e2e.py; here the shared computation path both
    # surfaces call is proven importable and deterministic in-process.
    from frictionledger.cli import main as cli_main

    assert cli_main(["validate", str(EXAMPLES / "FL-A.json")]) == 0
    assert (REPO_ROOT / "app.py").is_file()
    first = calculate_trade(fl_a())
    second = calculate_trade(fl_a())
    assert first == second
```

## FILE: tests/integration/test_hash_stability_e2e.py LINES 1-67 FILE_SHA256 0ac9119a4bc53aa3ba5d2c97d7fb86f04bae4a6e6f2806f7574bb41b25ffb2d8 FILE_BYTES 2065

```text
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
```

## FILE: tests/integration/test_offline_guard_e2e.py LINES 1-114 FILE_SHA256 8245be69dbad63aad41544aa7719134357e19dcf50f6eb9cea2f65b61561751f FILE_BYTES 4290

```text
"""Offline guard tests (P050-T010, FR12/V10 in-process layer).

Two layers, both without touching the network:

1. Static: no network library is imported anywhere in ``src/``,
   ``app.py`` or ``ui/`` (the only socket/urllib user in the repo is
   the probe script under ``scripts/``, by design).
2. Dynamic: socket entry points are monkeypatched to record and
   refuse every connection/DNS attempt while the full computation +
   UI flow runs (core calculate, sensitivity, exports, AppTest with
   convention switch and stop enablement). Zero attempts may occur.

The namespace-isolated probe (``scripts/offline_probe.py``) adds the
``unshare -n`` layer and a real server socket-table audit; its
report lives in ``evidence/offline/OFFLINE_REPORT.md``.
"""

from __future__ import annotations

import re
import socket
from decimal import Decimal
from pathlib import Path

import pytest

from frictionledger.core.sensitivity import sensitivity_matrix
from frictionledger.io import (
    calculate_batch,
    ledger_csv_text,
    load_trade_json,
    report_to_json_text,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = REPO_ROOT / "examples"

NETWORK_IMPORT = re.compile(
    r"^\s*(?:import|from)\s+(requests|urllib|socket|http\.client|http\.server|"
    r"ftplib|smtplib|telnetlib|websocket|websockets)\b",
    re.MULTILINE,
)


def _product_sources() -> list[Path]:
    sources = sorted((REPO_ROOT / "src").rglob("*.py"))
    sources += sorted((REPO_ROOT / "ui").rglob("*.py"))
    sources.append(REPO_ROOT / "app.py")
    return sources


def test_v10_no_network_imports_in_product_sources() -> None:
    offenders: list[str] = []
    for path in _product_sources():
        text = path.read_text(encoding="utf-8")
        for match in NETWORK_IMPORT.finditer(text):
            offenders.append(f"{path.relative_to(REPO_ROOT)}: {match.group(0).strip()}")
    assert offenders == [], offenders


def test_v10_no_external_url_literals_in_product_sources() -> None:
    # http:// / https:// literals would be the seed of an external
    # fetch; the product sources must contain none. (Schema strings
    # are frictionledger.* identifiers, not URLs.)
    offenders: list[str] = []
    for path in _product_sources():
        text = path.read_text(encoding="utf-8")
        if "http://" in text or "https://" in text:
            offenders.append(str(path.relative_to(REPO_ROOT)))
    assert offenders == [], offenders


def test_v10_full_flow_with_sockets_blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    attempts: list[str] = []

    def refuse(name: str):
        def _refuse(*args, **kwargs):
            attempts.append(name)
            raise OSError(f"network disabled by offline guard: {name}")

        return _refuse

    monkeypatch.setattr(socket, "create_connection", refuse("create_connection"))
    monkeypatch.setattr(socket, "getaddrinfo", refuse("getaddrinfo"))
    monkeypatch.setattr(socket, "gethostbyname", refuse("gethostbyname"))
    monkeypatch.setattr(socket.socket, "connect", refuse("socket.connect"))
    monkeypatch.setattr(socket.socket, "connect_ex", refuse("socket.connect_ex"))

    # Core computation + sensitivity + exports.
    trade = load_trade_json(EXAMPLES / "FL-A.json")
    report = calculate_batch([trade])
    assert report.rows[0].net_pnl == report.totals.net_pnl
    matrix = sensitivity_matrix(trade, [Decimal(20)], [Decimal(5)])
    assert matrix.cells
    assert report_to_json_text(report).startswith("{")
    assert ledger_csv_text(report).splitlines()[0].startswith("trade_id")

    # Full UI flow through AppTest (in-process Streamlit runtime).
    AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
    at = AppTest.from_file(str(REPO_ROOT / "app.py")).run(timeout=180)
    assert not at.exception
    for widget in at.selectbox:
        if widget.key == "spread_convention":
            widget.set_value("PER_FILL_ADVERSE")
    for widget in at.toggle:
        if widget.key == "stop_enabled":
            widget.set_value(True)
    at.run(timeout=180)
    assert not at.exception
    metrics = {metric.label: metric.value for metric in at.metric}
    assert metrics["Net P&L"] == "-6.00 USD"
    assert len(at.download_button) == 2

    assert attempts == [], f"network attempts recorded: {attempts}"
```

## FILE: tests/integration/test_ui_flow_e2e.py LINES 1-158 FILE_SHA256 621cb18e299caf1a9186c216ab6fcf8d2ebaf2737c6fbc4a14129a779ffd3e7a FILE_BYTES 5330

```text
"""Streamlit UI full-flow integration tests (P050-T010, FR12/V11 path).

Drives ``app.py`` through Streamlit's AppTest harness the way a user
would: default FL-A load, spread-convention switch, stop-loss
enablement, FL-D-stop preset load, and download-content generation.
Browser screenshots of the same states are captured separately by
``scripts/capture_screenshots.py`` (V11).
"""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

import pytest

from frictionledger.io import load_trade_json
from ui import components as ui

REPO_ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = REPO_ROOT / "examples"

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest


def run_app():
    at = AppTest.from_file(str(REPO_ROOT / "app.py")).run(timeout=180)
    assert not at.exception, [str(exc.value) for exc in at.exception]
    return at


def metric_map(at) -> dict[str, str]:
    return {metric.label: metric.value for metric in at.metric}


def set_widget(widgets, key: str, value) -> None:
    for widget in widgets:
        if widget.key == key:
            widget.set_value(value)
            return
    raise AssertionError(f"widget with key {key!r} not found")


def all_frame_text(at) -> str:
    return "\n".join(frame.value.astype(str).to_string() for frame in at.dataframe)


def test_fr12_ui_default_fl_a_full_flow() -> None:
    at = run_app()
    metrics = metric_map(at)
    assert metrics["Gross P&L"] == "0.00 USD"
    assert metrics["Total Friction"] == "4.00 USD"
    assert metrics["Net P&L"] == "-4.00 USD"
    assert metrics["Friction bps"] == "40 bps"
    assert not at.error

    subheaders = [header.value for header in at.subheader]
    for expected in (
        "Key figures",
        "Price ladder (per leg)",
        "Cost waterfall",
        "Per-leg ledger",
        "Spread-convention comparison",
        "Stop-loss explanation",
        "Scenario sensitivity",
        "Downloads",
    ):
        assert expected in subheaders, subheaders

    # Ledger, ladder, comparison and sensitivity tables are rendered.
    assert len(at.dataframe) >= 4
    text = all_frame_text(at)
    assert "100.15" in text  # entry fill, §8.1
    assert "99.85" in text  # exit fill, §8.1

    assert len(at.download_button) == 2
    labels = {button.label for button in at.download_button}
    assert labels == {"Download report.json", "Download ledger.csv"}


def test_fr12_ui_convention_switch_recomputes() -> None:
    at = run_app()
    set_widget(at.selectbox, "spread_convention", "PER_FILL_ADVERSE")
    at.run(timeout=180)
    assert not at.exception
    metrics = metric_map(at)
    # §8.2: same inputs under PER_FILL_ADVERSE cost 6, net -6.
    assert metrics["Total Friction"] == "6.00 USD"
    assert metrics["Net P&L"] == "-6.00 USD"
    infos = " ".join(info.value for info in at.info)
    assert "PER_FILL_ADVERSE" in infos


def test_fr12_ui_stop_enable_shows_both_anchors() -> None:
    at = run_app()
    set_widget(at.toggle, "stop_enabled", True)
    at.run(timeout=180)
    assert not at.exception
    text = all_frame_text(at)
    assert "Trigger reference" in text
    assert "Simulated exit fill price" in text
    assert "Net P&L at stop" in text
    # ENTRY_FILL anchor at 1%: 100.15 * 0.99 = 99.1485.
    assert "99.1485" in text
    # ENTRY_MID anchor at 1%: 100 * 0.99 = 99.
    assert "99" in text


def test_fr12_ui_load_fl_d_stop_preset() -> None:
    at = run_app()
    set_widget(at.selectbox, "preset_choice", "FL-D-stop")
    for widget in at.button:
        if widget.label == "Load preset":
            widget.click()
            break
    else:  # pragma: no cover - button is part of the frozen layout
        raise AssertionError("Load preset button not found")
    at.run(timeout=180)
    assert not at.exception
    toggles = {widget.key: widget.value for widget in at.toggle}
    assert toggles["stop_enabled"] is True
    assert "99.1485" in all_frame_text(at)
    assert metric_map(at)["Net P&L"] == "-4.00 USD"


def test_fr12_ui_download_contents_generated() -> None:
    at = run_app()
    assert len(at.download_button) == 2
    # AppTest does not expose download payloads; the app hands exactly
    # these texts to st.download_button (ui.report_downloads), so the
    # generated contents are asserted at that boundary.
    trade = load_trade_json(EXAMPLES / "FL-A.json")
    report_text, ledger_text = ui.report_downloads(trade)

    report = json.loads(report_text)
    assert report["schema"] == "frictionledger.report/v1"
    assert report["rows"][0]["spread_convention"] == "QUOTE_WIDTH"
    assert report["rows"][0]["net_pnl"] == "-4"

    rows = list(csv.DictReader(io.StringIO(ledger_text)))
    assert [row["leg"] for row in rows] == ["entry", "exit"]
    assert rows[0]["fill_price"] == "100.15"
    assert rows[1]["fill_price"] == "99.85"
    assert {row["spread_convention"] for row in rows} == {"QUOTE_WIDTH"}


def test_fr12_ui_invalid_input_clears_results() -> None:
    at = run_app()
    assert metric_map(at)["Net P&L"] == "-4.00 USD"
    set_widget(at.text_input, "entry_spread", "-1")
    at.run(timeout=180)
    assert not at.exception
    assert at.metric == []
    assert at.dataframe == []
    errors = " ".join(error.value for error in at.error)
    assert "Entry spread" in errors
```

## FILE: tests/oracle/casegen.py LINES 1-90 FILE_SHA256 54ff9c1d1d5709bc4e6f133aa243c3bea89a930652ccb0cf31e94faf655ea157 FILE_BYTES 3266

```text
"""Deterministic random-case generator for oracle parity (P050-T007).

Cases are plain ``frictionledger.trade/v1`` dicts with decimal strings,
generated from a fixed seed (plan section 9.2: seed 20261129, >= 1,000
cases covering LONG/SHORT, both spread conventions, tick on/off, stop
on/off and commission combinations). The generator only produces
section-6-valid inputs: mids stay well above the largest tick so a
SELL floor can never reach zero, and spread+slippage stays far below
the 10,000 bps positivity bound.
"""

from __future__ import annotations

import random

DEFAULT_SEED = 20261129


def _money(rng: random.Random, lo: int, hi: int, places: int = 2) -> str:
    scale = 10 ** places
    return f"{rng.randint(lo * scale, hi * scale) / scale:.{places}f}"


def _bps(rng: random.Random, hi: int) -> str:
    # Mix integral and half-bps values; sometimes exactly zero.
    roll = rng.random()
    if roll < 0.08:
        return "0"
    value = rng.randint(0, hi * 2) / 2
    return str(int(value)) if value == int(value) else str(value)


def _commission(rng: random.Random) -> dict:
    def pick(options: list[str]) -> str:
        return rng.choice(options)

    return {
        "fixed_per_order": pick(["0", "0", "0.25", "0.50", "1", "1.99", "2.50"]),
        "per_unit": pick(["0", "0", "0.001", "0.01", "0.02", "0.05"]),
        "notional_rate": pick(["0", "0.0001", "0.0003", "0.0005", "0.001", "0.0025"]),
        "minimum": pick(["0", "0", "0.50", "1.00", "1.75", "2.50", "5.00"]),
    }


def generate_case(rng: random.Random, index: int) -> dict:
    side = rng.choice(["LONG", "SHORT"])
    convention = rng.choice(["QUOTE_WIDTH", "PER_FILL_ADVERSE"])
    quantity = rng.choice([
        str(rng.randint(1, 500)),
        str(rng.randint(1, 100)),
        f"{rng.randint(1, 200)}.5",
        f"{rng.randint(1, 50)}.25",
    ])
    multiplier = rng.choice(["1", "1", "1", "10", "100", "0.5", "2.5"])
    tick = rng.choice(["0", "0", "0.01", "0.05", "0.10", "0.25", "0.50", "1"])
    decimals = rng.choice([2, 2, 2, 0, 1, 3, 4, 8])
    case = {
        "schema": "frictionledger.trade/v1",
        "trade_id": f"RND-{index:05d}",
        "currency": "USD",
        "side": side,
        "quantity": quantity,
        "multiplier": multiplier,
        "spread_convention": convention,
        "entry": {
            "mid_price": _money(rng, 10, 2000, rng.choice([2, 2, 3, 4])),
            "spread_bps": _bps(rng, 200),
            "slippage_bps": _bps(rng, 100),
        },
        "exit": {
            "mid_price": _money(rng, 10, 2000, rng.choice([2, 2, 3, 4])),
            "spread_bps": _bps(rng, 200),
            "slippage_bps": _bps(rng, 100),
        },
        "commission_entry": _commission(rng),
        "commission_exit": _commission(rng),
        "tick_size": tick,
        "currency_decimals": decimals,
    }
    if rng.random() < 0.45:
        case["stop"] = {
            "loss_pct": rng.choice(["0", "0.001", "0.005", "0.01", "0.02", "0.05", "0.1", "0.25", "0.5"]),
            "anchor": rng.choice(["ENTRY_MID", "ENTRY_FILL"]),
        }
    return case


def generate_cases(seed: int = DEFAULT_SEED, count: int = 1000) -> list[dict]:
    rng = random.Random(seed)
    return [generate_case(rng, i) for i in range(count)]
```
