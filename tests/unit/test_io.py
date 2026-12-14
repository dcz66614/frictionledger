"""I/O tests for FrictionLedger (P050-T006): JSON load/export, CSV, limits.

Anchored to PROJECT_BOOK §7.2/§7.3/§9.3 and the §8.1 FL-A expected ledger.
Expected numbers below are the book's published values, not re-derivations
from the implementation under test.
"""

from __future__ import annotations

import csv
import dataclasses
import hashlib
import io
import json
import re
from decimal import Decimal
from pathlib import Path

import pytest

from frictionledger.io.csv_export import CSV_HEADER, export_ledger_csv, ledger_csv_text
from frictionledger.io.json_io import (
    CALCULATION_VERSION,
    MAX_FILE_BYTES,
    calculate_batch,
    decimal_str,
    export_report_json,
    load_batch_json,
    load_report_json,
    load_trade_json,
    parse_report,
    report_to_dict,
)
from frictionledger.models import MAX_BATCH_TRADES, SCHEMA_REPORT
from frictionledger.validation import InvalidInputError, parse_batch

REPO_ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = REPO_ROOT / "examples"
DECIMAL_PATTERN = re.compile(r"^-?[0-9]+(\.[0-9]+)?([eE][+-]?[0-9]+)?$")


def _fla_dict() -> dict:
    return json.loads((EXAMPLES / "FL-A.json").read_text(encoding="utf-8"))


def _write_json(path: Path, data: object) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


# --- decimal rendering -------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (Decimal("4.00"), "4"),
        (Decimal("-4.00"), "-4"),
        (Decimal("0.500"), "0.5"),
        (Decimal("100.1500"), "100.15"),
        (Decimal("-0.00"), "0"),
        (Decimal("0"), "0"),
        (Decimal("1E+2"), "100"),
        (Decimal("0.0005"), "0.0005"),
        (Decimal("99.1485"), "99.1485"),
    ],
)
def test_decimal_str_normalization(value: Decimal, expected: str) -> None:
    assert decimal_str(value) == expected
    assert DECIMAL_PATTERN.match(expected)


def test_decimal_str_rejects_float() -> None:
    with pytest.raises(TypeError):
        decimal_str(1.5)  # type: ignore[arg-type]


# --- FL-A round-trip (§8.1) ----------------------------------------------------


def test_fla_round_trip(tmp_path: Path) -> None:
    trade = load_trade_json(EXAMPLES / "FL-A.json")
    assert trade.trade_id == "FL-A"

    report = calculate_batch([trade])
    out = tmp_path / "FL-A.report.json"
    export_report_json(report, out)

    raw = json.loads(out.read_text(encoding="utf-8"))
    assert raw["schema"] == SCHEMA_REPORT == "frictionledger.report/v1"
    assert raw["trade_count"] == 1
    assert f"calculation_version={CALCULATION_VERSION}" in raw["validation_summary"]

    row = raw["rows"][0]
    assert row["trade_id"] == "FL-A"
    assert row["spread_convention"] == "QUOTE_WIDTH"
    assert "stop_ledger" not in row
    # §8.1 published ledger (flat market, QUOTE_WIDTH 20 bps, slippage 5 bps).
    assert Decimal(row["gross_pnl"]) == Decimal("0.00")
    assert Decimal(row["total_friction"]) == Decimal("4.00")
    assert Decimal(row["net_pnl"]) == Decimal("-4.00")
    assert Decimal(row["friction_bps"]) == Decimal("40")
    assert Decimal(row["entry_ledger"]["fill_price"]) == Decimal("100.15")
    assert Decimal(row["exit_ledger"]["fill_price"]) == Decimal("99.85")
    assert Decimal(row["entry_ledger"]["spread_per_fill_bps"]) == Decimal("10")
    assert Decimal(row["entry_ledger"]["spread_cost"]) == Decimal("1.00")
    assert Decimal(row["entry_ledger"]["slippage_cost"]) == Decimal("0.50")
    assert Decimal(row["entry_ledger"]["commission"]) == Decimal("0.50")
    assert Decimal(row["exit_ledger"]["commission"]) == Decimal("0.50")
    assert Decimal(raw["totals"]["net_pnl"]) == Decimal("-4.00")

    reloaded = load_report_json(out)
    assert reloaded == report
    assert reloaded.rows[0].net_pnl == report.rows[0].net_pnl
    assert reloaded.rows[0].entry_ledger.fill_price == Decimal("100.15")


def test_report_shape_matches_frozen_schema() -> None:
    schema = json.loads(
        (EXAMPLES / "schema" / "report.schema.json").read_text(encoding="utf-8")
    )
    report = calculate_batch([load_trade_json(EXAMPLES / "FL-D-stop.json")])
    data = report_to_dict(report)

    assert set(data) == set(schema["required"])
    assert data["schema"] == schema["properties"]["schema"]["const"]
    row_schema = schema["properties"]["rows"]["items"]
    row = data["rows"][0]
    assert set(row) <= set(row_schema["properties"])
    assert set(row_schema["required"]) <= set(row)
    for leg_name in ("entry_ledger", "exit_ledger"):
        assert set(row[leg_name]) == set(row_schema["properties"][leg_name]["required"])
    assert set(row["stop_ledger"]) == set(
        row_schema["properties"]["stop_ledger"]["required"]
    )

    def walk(value: object) -> None:
        assert not isinstance(value, float), "JSON float leaked into report"
        if isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, str) and value[:1].isdigit():
            assert DECIMAL_PATTERN.match(value) or value.startswith("calculation_version")

    walk(data)


def test_stop_round_trip_keeps_trigger_and_fill_separate(tmp_path: Path) -> None:
    report = calculate_batch([load_trade_json(EXAMPLES / "FL-D-stop.json")])
    out = tmp_path / "stop.report.json"
    export_report_json(report, out)
    reloaded = load_report_json(out)
    stop = reloaded.rows[0].stop_ledger
    assert stop is not None
    # §8.3: ENTRY_MID trigger reference is 99.00, distinct from the exit fill.
    assert stop.stop_trigger_mid == Decimal("99.00")
    assert stop.exit_fill_price != stop.stop_trigger_mid
    assert stop.net_pnl_at_stop < Decimal("-10")  # worse than the bare -1%


def test_parse_report_rejects_float_and_bad_schema(tmp_path: Path) -> None:
    report = calculate_batch([load_trade_json(EXAMPLES / "FL-A.json")])
    data = report_to_dict(report)

    floated = json.loads(json.dumps(data))
    floated["rows"][0]["net_pnl"] = -4.0
    with pytest.raises(InvalidInputError) as excinfo:
        parse_report(floated)
    assert excinfo.value.field == "rows[0].net_pnl"

    wrong_schema = json.loads(json.dumps(data))
    wrong_schema["schema"] = "frictionledger.report/v2"
    with pytest.raises(InvalidInputError) as excinfo:
        parse_report(wrong_schema)
    assert excinfo.value.field == "schema"

    extra = json.loads(json.dumps(data))
    extra["surprise"] = "x"
    with pytest.raises(InvalidInputError):
        parse_report(extra)


# --- input rejection -----------------------------------------------------------


def test_float_input_rejected_with_field_path(tmp_path: Path) -> None:
    data = _fla_dict()
    data["quantity"] = 10.5  # JSON float: never authoritative (§7.2)
    path = _write_json(tmp_path / "float.json", data)
    with pytest.raises(InvalidInputError) as excinfo:
        load_trade_json(path)
    assert excinfo.value.field == "quantity"

    data = _fla_dict()
    data["entry"]["mid_price"] = 100.0
    path = _write_json(tmp_path / "float2.json", data)
    with pytest.raises(InvalidInputError) as excinfo:
        load_trade_json(path)
    assert excinfo.value.field == "entry.mid_price"


def test_missing_and_malformed_files_rejected(tmp_path: Path) -> None:
    with pytest.raises(InvalidInputError):
        load_trade_json(tmp_path / "does-not-exist.json")

    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(InvalidInputError) as excinfo:
        load_trade_json(bad)
    assert "not valid JSON" in str(excinfo.value)

    dup = tmp_path / "dup.json"
    dup.write_text('{"schema": "a", "schema": "b"}', encoding="utf-8")
    with pytest.raises(InvalidInputError) as excinfo:
        load_trade_json(dup)
    assert "duplicate JSON key" in str(excinfo.value)


def test_oversize_file_rejected(tmp_path: Path) -> None:
    path = tmp_path / "big.json"
    path.write_bytes(b" " * (MAX_FILE_BYTES + 1) + b"{}")
    with pytest.raises(InvalidInputError) as excinfo:
        load_trade_json(path)
    assert excinfo.value.field == "file"
    assert "2 MiB" in str(excinfo.value)

    with pytest.raises(InvalidInputError):
        load_batch_json(path)


def test_batch_over_10000_rejected(tmp_path: Path) -> None:
    template = _fla_dict()
    trades = [
        {**template, "trade_id": f"T-{index}"}
        for index in range(MAX_BATCH_TRADES + 1)
    ]
    # In-memory: the count limit itself fires (§7.2).
    with pytest.raises(InvalidInputError) as excinfo:
        parse_batch({"schema": "frictionledger.batch/v1", "trades": trades})
    assert excinfo.value.field == "trades"
    assert "10000" in str(excinfo.value)

    # Via a file: rejected as well (the 2 MiB cap fires first at this size,
    # which is the same non-zero-exit outcome the CLI must produce).
    path = tmp_path / "batch-10001.json"
    path.write_text(
        json.dumps(
            {"schema": "frictionledger.batch/v1", "trades": trades},
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )
    with pytest.raises(InvalidInputError) as excinfo:
        load_batch_json(path)
    assert "limit" in str(excinfo.value)

    # Programmatic batches are capped too.
    one = load_trade_json(EXAMPLES / "FL-A.json")
    many = [dataclasses.replace(one, trade_id=f"T-{i}") for i in range(MAX_BATCH_TRADES + 1)]
    with pytest.raises(InvalidInputError) as excinfo:
        calculate_batch(many)
    assert excinfo.value.field == "trades"


def test_batch_exactly_10000_accepted_by_parser() -> None:
    template = _fla_dict()
    trades = [{**template, "trade_id": f"T-{i}"} for i in range(MAX_BATCH_TRADES)]
    parsed = parse_batch({"schema": "frictionledger.batch/v1", "trades": trades})
    assert len(parsed) == MAX_BATCH_TRADES


def test_batch_schema_mismatch_rejected(tmp_path: Path) -> None:
    path = _write_json(
        tmp_path / "batch.json", {"schema": "frictionledger.batch/v2", "trades": []}
    )
    with pytest.raises(InvalidInputError) as excinfo:
        load_batch_json(path)
    assert excinfo.value.field == "schema"


# --- batch-100 totals ------------------------------------------------------------


def test_batch_100_totals_equal_row_sums() -> None:
    trades = load_batch_json(EXAMPLES / "batch-100.json")
    assert len(trades) == 100
    report = calculate_batch(trades)
    assert report.trade_count == 100
    assert report.schema == SCHEMA_REPORT

    gross = sum((row.gross_pnl for row in report.rows), Decimal(0))
    friction = sum((row.total_friction for row in report.rows), Decimal(0))
    net = sum((row.net_pnl for row in report.rows), Decimal(0))
    assert report.totals.gross_pnl == gross
    assert report.totals.total_friction == friction
    assert report.totals.net_pnl == net
    assert gross - net == friction
    for row in report.rows:
        assert row.gross_pnl - row.net_pnl == row.total_friction  # §6.5
        assert row.trade_id  # preserved verbatim (§7.2)


# --- CSV export ------------------------------------------------------------------


def test_csv_header_and_row_count() -> None:
    report = calculate_batch(load_batch_json(EXAMPLES / "batch-100.json"))
    text = ledger_csv_text(report)
    lines = text.splitlines()
    assert lines[0] == ",".join(CSV_HEADER)
    assert len(lines) == 1 + 2 * 100

    rows = list(csv.DictReader(io.StringIO(text)))
    assert [row["leg"] for row in rows[:2]] == ["entry", "exit"]
    assert rows[0]["trade_id"] == rows[1]["trade_id"] == report.rows[0].trade_id
    for row in rows:
        for column in CSV_HEADER[3:10]:
            assert DECIMAL_PATTERN.match(row[column]), (column, row[column])
        assert row["spread_convention"] in ("QUOTE_WIDTH", "PER_FILL_ADVERSE")
        assert row["order_side"] in ("BUY", "SELL")


def test_csv_fla_values_and_file_round_trip(tmp_path: Path) -> None:
    report = calculate_batch([load_trade_json(EXAMPLES / "FL-A.json")])
    out = tmp_path / "ledger.csv"
    export_ledger_csv(report, out)
    rows = list(csv.DictReader(io.StringIO(out.read_text(encoding="utf-8"))))
    assert len(rows) == 2
    entry, exit_row = rows
    assert entry["leg"] == "entry" and entry["order_side"] == "BUY"
    assert Decimal(entry["fill_price"]) == Decimal("100.15")
    assert Decimal(entry["spread_cost"]) == Decimal("1")
    assert Decimal(entry["slippage_cost"]) == Decimal("0.5")
    assert Decimal(entry["rounding_cost"]) == Decimal("0")
    assert Decimal(entry["commission"]) == Decimal("0.5")
    assert exit_row["leg"] == "exit" and exit_row["order_side"] == "SELL"
    assert Decimal(exit_row["fill_price"]) == Decimal("99.85")
    assert entry["spread_convention"] == "QUOTE_WIDTH"


# --- determinism / atomic writes -------------------------------------------------


def test_repeat_export_hash_stable(tmp_path: Path) -> None:
    """20 repeats here for speed; T010 runs the full 100 (V12)."""
    report = calculate_batch(load_batch_json(EXAMPLES / "batch-100.json"))
    digests = set()
    for index in range(20):
        out = tmp_path / f"report-{index}.json"
        export_report_json(report, out)
        digests.add(hashlib.sha256(out.read_bytes()).hexdigest())
    assert len(digests) == 1

    csv_digests = set()
    for index in range(20):
        out = tmp_path / f"ledger-{index}.csv"
        export_ledger_csv(report, out)
        csv_digests.add(hashlib.sha256(out.read_bytes()).hexdigest())
    assert len(csv_digests) == 1


def test_atomic_write_creates_dirs_and_leaves_no_temp(tmp_path: Path) -> None:
    report = calculate_batch([load_trade_json(EXAMPLES / "FL-A.json")])
    out = tmp_path / "nested" / "deep" / "report.json"
    export_report_json(report, out)
    assert out.is_file()
    assert list(out.parent.glob("*.tmp")) == []

    first = out.read_bytes()
    export_report_json(report, out)  # overwrite in place
    assert out.read_bytes() == first
    assert list(out.parent.glob("*.tmp")) == []
