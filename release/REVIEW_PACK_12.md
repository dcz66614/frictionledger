# REVIEW_PACK_12.md — P050 FrictionLedger T011 review pack 12/22

## FILE: src/frictionledger/io/json_io.py LINES 1-586 FILE_SHA256 ddfae30e58469ebafdb954e6b270c9b63cffb94c8e898e63e19a5422d20cade8 FILE_BYTES 24432

```text
"""JSON input/output for FrictionLedger (P050-T006).

Implements PROJECT_BOOK §7.2 (schemas ``frictionledger.trade/v1``,
``frictionledger.batch/v1``, ``frictionledger.report/v1``) and §9.3 limits
(batch at most 10,000 trades, input JSON file at most 2 MiB):

- ``load_trade_json`` / ``load_batch_json`` read a file under the 2 MiB cap
  and hand the decoded document to ``validation.parse_trade`` /
  ``validation.parse_batch``; JSON floats are therefore rejected with a
  field-level ``InvalidInputError`` (§7.2: JSON numbers are never
  authoritative numeric values).
- ``calculate_batch`` delegates the arithmetic to ``core.ledger`` (T003–T005,
  untouched here). Every report row carries ``calculation_version``
  (§7.2: each output contains the spread convention, the calculation
  version and the cost split; FIX-T011-5 / F11), and the report schema
  (``examples/schema/report.schema.json``) requires it as a const.
- ``report_to_dict`` / ``export_report_json`` serialize a ``BatchReport``
  deterministically: fixed key order, every ``Decimal`` rendered as a
  normalized decimal string (no float anywhere), no timestamps. Repeating
  an export of the same report yields byte-identical output (V12).
- Writes are atomic: content goes to a temporary file in the target
  directory, is flushed/fsynced, then ``os.replace``d onto the target.

All failures raise ``validation.InvalidInputError`` (message prefixed
``INVALID_INPUT`` with a dotted field path) so the CLI can exit non-zero
with a field-level message on stderr.
"""

from __future__ import annotations

import json
import os
import tempfile
from decimal import Decimal
from pathlib import Path
from typing import Iterable

from ..core.ledger import calculate_batch as _core_calculate_batch
from ..models import (
    CALCULATION_VERSION,
    MAX_BATCH_TRADES,
    MAX_SERIALIZED_DECIMAL_LENGTH,
    SCHEMA_REPORT,
    BatchReport,
    BatchTotals,
    LegLedger,
    OrderSide,
    SpreadConvention,
    StopAnchor,
    StopLedger,
    TradeInput,
    TradeLedger,
)
from ..validation import (
    InvalidInputError,
    parse_batch,
    parse_output_decimal,
    parse_trade,
)

MAX_FILE_BYTES = 2 * 1024 * 1024  # §9.3: JSON input file at most 2 MiB
# MAX_SERIALIZED_DECIMAL_LENGTH (F12 serialization bound) lives in
# models.py, shared with the sensitivity CSV serializer.


def decimal_str(value: Decimal) -> str:
    """Render a Decimal as a normalized decimal string (§7.2).

    Plain ``format(value, "f")`` (never scientific notation), trailing
    fractional zeros stripped, negative zero folded to ``"0"``. Pure string
    surgery on the exact decimal expansion, so no context precision can
    round a long coefficient. Deterministic: equal Decimals always render
    identically regardless of their stored exponent (``4.00`` -> ``"4"``).
    The expanded length is bounded (F12): a value whose plain form
    would exceed ``MAX_SERIALIZED_DECIMAL_LENGTH`` characters raises
    ``ValueError`` before any large string is built.
    """
    if not isinstance(value, Decimal):
        raise TypeError(f"decimal_str expects Decimal, got {type(value).__name__}")
    if not value.is_finite():
        raise ValueError(f"cannot serialize non-finite Decimal {value!r}")
    _sign, digits, exponent = value.as_tuple()
    expanded = max(len(digits) + max(exponent, 0), -exponent + 2) + 1
    if expanded > MAX_SERIALIZED_DECIMAL_LENGTH:
        raise ValueError(
            f"cannot serialize Decimal with expanded length {expanded} "
            f"(limit {MAX_SERIALIZED_DECIMAL_LENGTH}, §7.2 numeric bounds)"
        )
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text in ("", "-0"):
        text = "0"
    return text


def _object_no_duplicates(pairs: list[tuple[str, object]]) -> dict:
    obj: dict[str, object] = {}
    for key, value in pairs:
        if key in obj:
            raise InvalidInputError("file", f"duplicate JSON key {key!r}")
        obj[key] = value
    return obj


def read_json_document(path: str | Path, *, max_bytes: int | None = MAX_FILE_BYTES) -> object:
    """Read and decode a JSON file, enforcing the §9.3 size cap by default."""
    target = Path(path)
    try:
        raw = target.read_bytes()
    except OSError as exc:
        raise InvalidInputError("file", f"cannot read {target}: {exc}") from None
    if max_bytes is not None and len(raw) > max_bytes:
        raise InvalidInputError(
            "file",
            f"{target}: file size {len(raw)} bytes exceeds the 2 MiB limit (§9.3)",
        )
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise InvalidInputError("file", f"{target}: not valid UTF-8: {exc}") from None
    try:
        return json.loads(text, object_pairs_hook=_object_no_duplicates)
    except json.JSONDecodeError as exc:
        raise InvalidInputError("file", f"{target}: not valid JSON: {exc}") from None


def load_trade_json(path: str | Path) -> TradeInput:
    """Load one ``frictionledger.trade/v1`` document (§7.2)."""
    return parse_trade(read_json_document(path))


def load_batch_json(path: str | Path) -> list[TradeInput]:
    """Load one ``frictionledger.batch/v1`` document (at most 10,000 trades)."""
    return parse_batch(read_json_document(path))


def calculate_batch(trades: Iterable[TradeInput]) -> BatchReport:
    """Calculate a batch report (§7.2), delegating arithmetic to the core.

    Enforces the 10,000-trade batch limit even for programmatically built
    inputs (the core enforces the same limit, F08). The calculation
    version travels on every row (F11) and in the core-stamped
    ``validation_summary``.
    """
    trade_list = list(trades)
    if len(trade_list) > MAX_BATCH_TRADES:
        raise InvalidInputError(
            "trades", f"batch exceeds the {MAX_BATCH_TRADES}-trade limit (§7.2)"
        )
    return _core_calculate_batch(trade_list)


# --- report serialization ---------------------------------------------------


def leg_ledger_to_dict(leg: LegLedger) -> dict:
    """One per-leg ledger row: order side, prices and cost line items (§6.3)."""
    return {
        "order_side": leg.order_side.value,
        "mid_price": decimal_str(leg.mid_price),
        "spread_per_fill_bps": decimal_str(leg.spread_per_fill_bps),
        "spread_cost": decimal_str(leg.spread_cost),
        "slippage_cost": decimal_str(leg.slippage_cost),
        "rounding_cost": decimal_str(leg.rounding_cost),
        "fill_price": decimal_str(leg.fill_price),
        "commission": decimal_str(leg.commission),
    }


def stop_ledger_to_dict(stop: StopLedger) -> dict:
    """Stop outcome (§6.6); trigger mid and exit fill stay separate fields."""
    return {
        "anchor": stop.anchor.value,
        "anchor_price": decimal_str(stop.anchor_price),
        "stop_trigger_mid": decimal_str(stop.stop_trigger_mid),
        "exit_fill_price": decimal_str(stop.exit_fill_price),
        "exit_spread_cost": decimal_str(stop.exit_spread_cost),
        "exit_slippage_cost": decimal_str(stop.exit_slippage_cost),
        "exit_rounding_cost": decimal_str(stop.exit_rounding_cost),
        "exit_commission": decimal_str(stop.exit_commission),
        "net_pnl_at_stop": decimal_str(stop.net_pnl_at_stop),
    }


def trade_ledger_to_dict(row: TradeLedger) -> dict:
    """One report row: preserved trade_id, convention, version, P&L, cost split."""
    data = {
        "trade_id": row.trade_id,
        "spread_convention": row.spread_convention.value,
        "calculation_version": row.calculation_version,
        "gross_pnl": decimal_str(row.gross_pnl),
        "total_friction": decimal_str(row.total_friction),
        "net_pnl": decimal_str(row.net_pnl),
        "friction_bps": decimal_str(row.friction_bps),
        "entry_ledger": leg_ledger_to_dict(row.entry_ledger),
        "exit_ledger": leg_ledger_to_dict(row.exit_ledger),
    }
    if row.stop_ledger is not None:
        data["stop_ledger"] = stop_ledger_to_dict(row.stop_ledger)
    return data


def report_to_dict(report: BatchReport) -> dict:
    """Serialize a BatchReport to the frozen ``frictionledger.report/v1`` shape."""
    return {
        "schema": report.schema,
        "trade_count": report.trade_count,
        "totals": {
            "gross_pnl": decimal_str(report.totals.gross_pnl),
            "total_friction": decimal_str(report.totals.total_friction),
            "net_pnl": decimal_str(report.totals.net_pnl),
        },
        "rows": [trade_ledger_to_dict(row) for row in report.rows],
        "validation_summary": report.validation_summary,
    }


def report_to_json_text(report: BatchReport) -> str:
    """Deterministic JSON text for a report (fixed key order, no floats)."""
    return json.dumps(report_to_dict(report), indent=2, ensure_ascii=False) + "\n"


class AtomicWriteError(OSError):
    """An export failed AND its rollback/cleanup also failed (FIX-S02/S03).

    Carries every secondary failure in ``failures`` (one human-readable
    entry per affected target/backup/temp path) so no retained backup
    or temp file is ever left undisclosed. Subclasses ``OSError`` so
    existing CLI error handling surfaces it unchanged.
    """

    def __init__(self, message: str, failures: Iterable[str] = ()) -> None:
        super().__init__(message)
        self.failures: tuple[str, ...] = tuple(failures)


def _write_temp_file(target: Path, text: str) -> str:
    """Write ``text`` to a fresh temp file beside ``target``; return its path."""
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(target.parent), prefix=target.name + ".", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
    except BaseException as exc:
        try:
            os.unlink(tmp_name)
        except OSError as cleanup_exc:
            raise AtomicWriteError(
                f"export to {target} failed ({exc}) and the temp file "
                f"could not be removed; it is retained at {tmp_name} "
                f"({cleanup_exc})",
                failures=(f"temp file retained at {tmp_name}: {cleanup_exc}",),
            ) from exc
        raise
    return tmp_name


def atomic_write_text(path: str | Path, text: str) -> None:
    """Write text atomically: temp file in the target dir, fsync, replace."""
    target = Path(path)
    tmp_name = _write_temp_file(target, text)
    try:
        os.replace(tmp_name, target)
    except BaseException as exc:
        try:
            os.unlink(tmp_name)
        except OSError as cleanup_exc:
            raise AtomicWriteError(
                f"export to {target} failed ({exc}) and the temp file "
                f"could not be removed; it is retained at {tmp_name} "
                f"({cleanup_exc})",
                failures=(f"temp file retained at {tmp_name}: {cleanup_exc}",),
            ) from exc
        raise


def _reserve_backup_name(target: Path) -> str:
    """Reserve a unique backup path beside ``target`` (name only)."""
    fd, name = tempfile.mkstemp(
        dir=str(target.parent), prefix=target.name + ".", suffix=".bak"
    )
    os.close(fd)
    os.unlink(name)
    return name


def atomic_write_many(pairs: Iterable[tuple[str | Path, str]]) -> None:
    """Write several files as one batch export (FIX-T011-5/6 / F13).

    Transactional in three phases:

    1. Prepare: every output is written to a temp file in its target
       directory and fsynced; every target passes a replaceability
       pre-check (not an existing directory, no duplicate targets).
       A failure here leaves every target untouched.
    2. Back up: each pre-existing target is renamed to a reserved
       backup name in the same directory.
    3. Install: each temp file is renamed onto its target. If any
       rename fails, every already-installed target is rolled back
       (its backup restored, or the new file removed when the target
       did not previously exist) and every not-yet-installed target
       has its backup restored, so the export pair is never left at
       mixed generations. On success the backups are removed.

    No content is ever partially written: every file reaches its
    target through a same-directory rename of a complete temp file.
    """
    prepared: list[tuple[str, Path]] = []
    backups: dict[Path, str] = {}
    installed: list[Path] = []
    try:
        for path, text in pairs:
            target = Path(path)
            prepared.append((_write_temp_file(target, text), target))
        seen: set[Path] = set()
        for _tmp_name, target in prepared:
            if target.is_dir():
                raise IsADirectoryError(f"output target is a directory: {target}")
            resolved = target.resolve()
            if resolved in seen:
                raise OSError(f"duplicate output target: {target}")
            seen.add(resolved)
        for _tmp_name, target in prepared:
            if target.exists() or target.is_symlink():
                backup = _reserve_backup_name(target)
                os.replace(target, backup)
                backups[target] = backup
        for tmp_name, target in prepared:
            os.replace(tmp_name, target)
            installed.append(target)
    except BaseException as exc:
        # Roll back: restore every backup (installed targets get
        # their previous generation back; targets whose install never
        # ran get their original file back), remove newly installed
        # files that had no previous generation, and drop temp files.
        # Secondary failures are collected and reported with the
        # original error (FIX-S02): a target whose backup could not
        # be restored is named together with the retained backup
        # path, never silently dropped.
        failures: list[str] = []
        for target in installed:
            if target not in backups:
                try:
                    os.unlink(target)
                except OSError as rollback_exc:
                    failures.append(
                        f"newly installed {target} could not be removed "
                        f"during rollback: {rollback_exc}"
                    )
        for target, backup in backups.items():
            try:
                os.replace(backup, target)
            except OSError as rollback_exc:
                failures.append(
                    f"previous generation of {target} could not be "
                    f"restored; it is retained at backup {backup}: "
                    f"{rollback_exc}"
                )
        for tmp_name, _target in prepared:
            try:
                os.unlink(tmp_name)
            except OSError as rollback_exc:
                failures.append(
                    f"temp file retained at {tmp_name}: {rollback_exc}"
                )
        if failures:
            raise AtomicWriteError(
                f"export failed ({exc}) and rollback was incomplete: "
                + "; ".join(failures),
                failures=failures,
            ) from exc
        raise
    # All outputs installed. Backup cleanup failures are reported,
    # never silently swallowed (FIX-S03): the installed outputs stay
    # in place, but the caller learns exactly which previous-
    # generation backups were retained.
    cleanup_failures: list[str] = []
    for target, backup in backups.items():
        try:
            os.unlink(backup)
        except OSError as cleanup_exc:
            cleanup_failures.append(
                f"previous-generation backup of {target} retained at "
                f"{backup}: {cleanup_exc}"
            )
    if cleanup_failures:
        raise AtomicWriteError(
            "export outputs were installed, but backup cleanup "
            "failed: " + "; ".join(cleanup_failures),
            failures=cleanup_failures,
        )


def export_report_json(report: BatchReport, path: str | Path) -> None:
    """Write a ``frictionledger.report/v1`` JSON document atomically (§7.2)."""
    atomic_write_text(path, report_to_json_text(report))


# --- report parsing (round-trip) ---------------------------------------------


def _require_mapping(value: object, field: str) -> dict:
    if not isinstance(value, dict):
        raise InvalidInputError(field, f"expected an object, got {type(value).__name__}")
    return value


def _check_keys(obj: dict, allowed: set[str], required: set[str], field: str) -> None:
    for key in obj:
        if key not in allowed:
            raise InvalidInputError(f"{field}.{key}" if field else key, "unknown field")
    for key in sorted(required):
        if key not in obj:
            raise InvalidInputError(f"{field}.{key}" if field else key, "missing required field")


def _parse_enum(enum_cls, value: object, field: str):
    if not isinstance(value, str):
        raise InvalidInputError(field, f"expected a string enum value, got {type(value).__name__}")
    try:
        return enum_cls(value)
    except ValueError:
        allowed = " | ".join(member.value for member in enum_cls)
        raise InvalidInputError(field, f"must be one of {allowed}, got {value!r}") from None


_LEG_KEYS = {
    "order_side", "mid_price", "spread_per_fill_bps", "spread_cost",
    "slippage_cost", "rounding_cost", "fill_price", "commission",
}
_STOP_KEYS = {
    "anchor", "anchor_price", "stop_trigger_mid", "exit_fill_price",
    "exit_spread_cost", "exit_slippage_cost", "exit_rounding_cost",
    "exit_commission", "net_pnl_at_stop",
}
_ROW_KEYS = {
    "trade_id", "spread_convention", "calculation_version", "gross_pnl",
    "total_friction", "net_pnl", "friction_bps", "entry_ledger",
    "exit_ledger", "stop_ledger",
}


def _parse_leg_ledger(value: object, field: str) -> LegLedger:
    obj = _require_mapping(value, field)
    _check_keys(obj, _LEG_KEYS, _LEG_KEYS, field)
    return LegLedger(
        order_side=_parse_enum(OrderSide, obj["order_side"], f"{field}.order_side"),
        mid_price=parse_output_decimal(obj["mid_price"], f"{field}.mid_price"),
        spread_per_fill_bps=parse_output_decimal(obj["spread_per_fill_bps"], f"{field}.spread_per_fill_bps"),
        spread_cost=parse_output_decimal(obj["spread_cost"], f"{field}.spread_cost"),
        slippage_cost=parse_output_decimal(obj["slippage_cost"], f"{field}.slippage_cost"),
        rounding_cost=parse_output_decimal(obj["rounding_cost"], f"{field}.rounding_cost"),
        fill_price=parse_output_decimal(obj["fill_price"], f"{field}.fill_price"),
        commission=parse_output_decimal(obj["commission"], f"{field}.commission"),
    )


def _parse_stop_ledger(value: object, field: str) -> StopLedger:
    obj = _require_mapping(value, field)
    _check_keys(obj, _STOP_KEYS, _STOP_KEYS, field)
    return StopLedger(
        anchor=_parse_enum(StopAnchor, obj["anchor"], f"{field}.anchor"),
        anchor_price=parse_output_decimal(obj["anchor_price"], f"{field}.anchor_price"),
        stop_trigger_mid=parse_output_decimal(obj["stop_trigger_mid"], f"{field}.stop_trigger_mid"),
        exit_fill_price=parse_output_decimal(obj["exit_fill_price"], f"{field}.exit_fill_price"),
        exit_spread_cost=parse_output_decimal(obj["exit_spread_cost"], f"{field}.exit_spread_cost"),
        exit_slippage_cost=parse_output_decimal(obj["exit_slippage_cost"], f"{field}.exit_slippage_cost"),
        exit_rounding_cost=parse_output_decimal(obj["exit_rounding_cost"], f"{field}.exit_rounding_cost"),
        exit_commission=parse_output_decimal(obj["exit_commission"], f"{field}.exit_commission"),
        net_pnl_at_stop=parse_output_decimal(obj["net_pnl_at_stop"], f"{field}.net_pnl_at_stop"),
    )


def _parse_trade_ledger(value: object, field: str) -> TradeLedger:
    obj = _require_mapping(value, field)
    _check_keys(obj, _ROW_KEYS, _ROW_KEYS - {"stop_ledger"}, field)
    trade_id = obj["trade_id"]
    if not isinstance(trade_id, str) or not trade_id.strip():
        raise InvalidInputError(f"{field}.trade_id", "trade_id must be a non-empty string")
    if obj["calculation_version"] != CALCULATION_VERSION:
        raise InvalidInputError(
            f"{field}.calculation_version",
            f"calculation_version must be {CALCULATION_VERSION!r}, got {obj['calculation_version']!r}",
        )
    return TradeLedger(
        trade_id=trade_id,
        spread_convention=_parse_enum(
            SpreadConvention, obj["spread_convention"], f"{field}.spread_convention"
        ),
        calculation_version=CALCULATION_VERSION,
        gross_pnl=parse_output_decimal(obj["gross_pnl"], f"{field}.gross_pnl"),
        total_friction=parse_output_decimal(obj["total_friction"], f"{field}.total_friction"),
        net_pnl=parse_output_decimal(obj["net_pnl"], f"{field}.net_pnl"),
        friction_bps=parse_output_decimal(obj["friction_bps"], f"{field}.friction_bps"),
        entry_ledger=_parse_leg_ledger(obj["entry_ledger"], f"{field}.entry_ledger"),
        exit_ledger=_parse_leg_ledger(obj["exit_ledger"], f"{field}.exit_ledger"),
        # The report schema types "stop_ledger" as object when present,
        # so an explicit null is rejected, not read as absent (F09).
        stop_ledger=(
            _parse_stop_ledger(obj["stop_ledger"], f"{field}.stop_ledger")
            if "stop_ledger" in obj
            else None
        ),
    )


def parse_report(data: object) -> BatchReport:
    """Validate a decoded ``frictionledger.report/v1`` document and rebuild it.

    Mirrors ``examples/schema/report.schema.json`` (additional properties
    rejected, Decimal values as strings; JSON numbers rejected by
    ``parse_output_decimal``). Exists so exported reports round-trip exactly.
    """
    obj = _require_mapping(data, "report")
    keys = {"schema", "trade_count", "totals", "rows", "validation_summary"}
    _check_keys(obj, keys, keys, "")
    if obj["schema"] != SCHEMA_REPORT:
        raise InvalidInputError("schema", f"schema must be {SCHEMA_REPORT!r}, got {obj['schema']!r}")
    trade_count = obj["trade_count"]
    if isinstance(trade_count, bool) or not isinstance(trade_count, int) or trade_count < 0:
        raise InvalidInputError("trade_count", "trade_count must be a non-negative integer")
    totals_obj = _require_mapping(obj["totals"], "totals")
    totals_keys = {"gross_pnl", "total_friction", "net_pnl"}
    _check_keys(totals_obj, totals_keys, totals_keys, "totals")
    totals = BatchTotals(
        gross_pnl=parse_output_decimal(totals_obj["gross_pnl"], "totals.gross_pnl"),
        total_friction=parse_output_decimal(totals_obj["total_friction"], "totals.total_friction"),
        net_pnl=parse_output_decimal(totals_obj["net_pnl"], "totals.net_pnl"),
    )
    rows_raw = obj["rows"]
    if not isinstance(rows_raw, list):
        raise InvalidInputError("rows", "rows must be an array")
    if len(rows_raw) != trade_count:
        raise InvalidInputError(
            "trade_count", f"trade_count {trade_count} does not match {len(rows_raw)} row(s)"
        )
    rows = tuple(
        _parse_trade_ledger(item, f"rows[{index}]") for index, item in enumerate(rows_raw)
    )
    summary = obj["validation_summary"]
    if not isinstance(summary, str):
        raise InvalidInputError("validation_summary", "validation_summary must be a string")
    return BatchReport(
        schema=SCHEMA_REPORT,
        trade_count=trade_count,
        totals=totals,
        rows=rows,
        validation_summary=summary,
    )


def load_report_json(path: str | Path) -> BatchReport:
    """Load a ``frictionledger.report/v1`` document written by export.

    The 2 MiB cap guards trade/batch *inputs* (§9.3); a 10,000-trade report
    may legitimately be larger, so report loading is uncapped.
    """
    return parse_report(read_json_document(path, max_bytes=None))


__all__ = [
    "AtomicWriteError",
    "CALCULATION_VERSION",
    "MAX_FILE_BYTES",
    "MAX_SERIALIZED_DECIMAL_LENGTH",
    "atomic_write_many",
    "atomic_write_text",
    "calculate_batch",
    "decimal_str",
    "export_report_json",
    "leg_ledger_to_dict",
    "load_batch_json",
    "load_report_json",
    "load_trade_json",
    "parse_report",
    "read_json_document",
    "report_to_dict",
    "report_to_json_text",
    "stop_ledger_to_dict",
    "trade_ledger_to_dict",
]
```

## FILE: src/frictionledger/models.py LINES 1-198 FILE_SHA256 5ce973aada17883670775825ddde5235e9a034ab6fe70664d3a0ba614148f5ed FILE_BYTES 5545

```text
"""Data contracts for FrictionLedger (P050-T002).

Implements PROJECT_BOOK §7.1 core data objects and §6.1/§6.6 enums.
All numeric fields are ``decimal.Decimal``; no float anywhere in the core.
The two spread semantics are distinct enum values (QUOTE_WIDTH /
PER_FILL_ADVERSE) — there is deliberately no ambiguous ``spread`` parameter
(§6.1, ADR-001).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum

SCHEMA_TRADE = "frictionledger.trade/v1"
SCHEMA_BATCH = "frictionledger.batch/v1"
SCHEMA_REPORT = "frictionledger.report/v1"

MAX_BATCH_TRADES = 10_000  # §7.2 / plan S3; file-size cap (2 MiB) is enforced in io (T006)

CALCULATION_VERSION = "frictionledger.calc/v1"  # §7.2 calculation version, carried by every output row

# Serialization bound (FIX-T011-2 / F12): validation bounds every input
# (<= 50 significant digits, |adjusted exponent| <= 100), so every
# legitimate §6 output expands to at most a few thousand characters.
# Serializers refuse Decimals whose plain form would exceed this cap
# instead of materializing an unbounded string.
MAX_SERIALIZED_DECIMAL_LENGTH = 10_000


class Side(str, Enum):
    """Position direction (§6.1): d=+1 LONG, d=-1 SHORT."""

    LONG = "LONG"
    SHORT = "SHORT"

    @property
    def d(self) -> int:
        return 1 if self is Side.LONG else -1


class SpreadConvention(str, Enum):
    """§6.1 dual spread semantics. These are NOT two displays of one parameter."""

    QUOTE_WIDTH = "QUOTE_WIDTH"  # input = full bid-ask width; per fill = input / 2
    PER_FILL_ADVERSE = "PER_FILL_ADVERSE"  # input = adverse cost per fill; per fill = input


class StopAnchor(str, Enum):
    """§6.6 stop anchor."""

    ENTRY_MID = "ENTRY_MID"
    ENTRY_FILL = "ENTRY_FILL"


class OrderSide(str, Enum):
    """Per-leg execution direction (§6.2): u=+1 BUY, u=-1 SELL."""

    BUY = "BUY"
    SELL = "SELL"

    @property
    def u(self) -> int:
        return 1 if self is OrderSide.BUY else -1


@dataclass(frozen=True)
class LegInput:
    """One execution leg's market inputs (§7.1). All Decimal, all >= 0 except mid > 0."""

    mid_price: Decimal
    spread_bps: Decimal
    slippage_bps: Decimal


@dataclass(frozen=True)
class CommissionSchedule:
    """Per-leg commission schedule (§6.4). All fields Decimal >= 0; no rebates."""

    fixed_per_order: Decimal
    per_unit: Decimal
    notional_rate: Decimal
    minimum: Decimal


@dataclass(frozen=True)
class StopRule:
    """§6.6 stop rule: loss_pct in [0, 0.5], anchored at entry mid or entry fill."""

    loss_pct: Decimal
    anchor: StopAnchor


@dataclass(frozen=True)
class TradeInput:
    """One complete round-trip (§7.1). ``stop`` is optional."""

    trade_id: str
    currency: str
    side: Side
    quantity: Decimal
    multiplier: Decimal
    tick_size: Decimal
    currency_decimals: int
    spread_convention: SpreadConvention
    entry: LegInput
    exit: LegInput
    commission_entry: CommissionSchedule
    commission_exit: CommissionSchedule
    stop: StopRule | None = None

    @classmethod
    def from_dict(cls, data: dict) -> "TradeInput":
        """Build from a JSON-decoded dict, rejecting JSON floats (validation.py)."""
        from .validation import parse_trade

        return parse_trade(data)


@dataclass(frozen=True)
class LegLedger:
    """Per-leg computed ledger (§7.1). Costs are separate line items (§6.3)."""

    order_side: OrderSide
    mid_price: Decimal
    spread_per_fill_bps: Decimal
    spread_cost: Decimal
    slippage_cost: Decimal
    rounding_cost: Decimal
    fill_price: Decimal
    commission: Decimal


@dataclass(frozen=True)
class StopLedger:
    """Stop outcome (§6.6). ``stop_trigger_mid`` (strategy reference price, in mid
    terms) and ``exit_fill_price`` (simulated execution price after exit-leg
    spread/slippage/tick) are independent fields and must never be conflated."""

    anchor: StopAnchor
    anchor_price: Decimal
    stop_trigger_mid: Decimal
    exit_fill_price: Decimal
    exit_spread_cost: Decimal
    exit_slippage_cost: Decimal
    exit_rounding_cost: Decimal
    exit_commission: Decimal
    net_pnl_at_stop: Decimal


@dataclass(frozen=True)
class TradeLedger:
    """Round-trip ledger (§7.1). Conservation: gross_pnl - net_pnl == total_friction (§6.5).

    Every row carries ``calculation_version`` (§7.2: each output contains
    the spread convention, the calculation version and the cost split),
    so a row extracted from a report keeps its calculation provenance.
    """

    trade_id: str
    spread_convention: SpreadConvention
    gross_pnl: Decimal
    total_friction: Decimal
    net_pnl: Decimal
    friction_bps: Decimal
    entry_ledger: LegLedger
    exit_ledger: LegLedger
    stop_ledger: StopLedger | None = None
    calculation_version: str = CALCULATION_VERSION


@dataclass(frozen=True)
class BatchTotals:
    gross_pnl: Decimal
    total_friction: Decimal
    net_pnl: Decimal


@dataclass(frozen=True)
class BatchReport:
    """Batch output (§7.1); ``schema`` is frictionledger.report/v1."""

    schema: str
    trade_count: int
    totals: BatchTotals
    rows: tuple[TradeLedger, ...]
    validation_summary: str


@dataclass(frozen=True)
class ConventionComparison:
    """Same trade priced under both spread conventions (§8.2 side-by-side)."""

    trade_id: str
    quote_width: TradeLedger
    per_fill_adverse: TradeLedger
    friction_delta: Decimal  # per_fill_adverse.total_friction - quote_width.total_friction
```
