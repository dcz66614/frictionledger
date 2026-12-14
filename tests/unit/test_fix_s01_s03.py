"""Regression tests for FIX-S01-S03 (rereview2 S01/S02/S03).

S01: the conservation / component-reconciliation guards re-measure
with unbounded exact integer-pair arithmetic (the Fraction-equivalent
retest for base-10 rationals) instead of a ``precision + 60``
Decimal retest. Injecting a forced low precision
(``trade_required_precision -> 28``) on the cross-scale R01 shape at
k=40 must be caught by the guard; before the fix the guard shared
the underestimate and silently accepted a friction that had dropped
the 0.01 entry commission.

S02: a rollback restoration failure during ``atomic_write_many``
must surface with the affected target and the retained backup path,
not be swallowed behind the original install error.

S03: a post-install backup-cleanup failure must surface (outputs
stay installed), not silently leave the previous-generation backup.
"""

from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path

import pytest

from frictionledger.core import ledger
from frictionledger.io import json_io
from frictionledger.io.json_io import AtomicWriteError
from frictionledger.validation import parse_trade

ROOT = Path(__file__).resolve().parents[2]


def _r01_shape(k: int) -> dict:
    """Cross-scale shape from rereview2 S01: huge products + 0.01 fee."""
    trade = json.loads((ROOT / "examples" / "FL-A.json").read_text(encoding="utf-8"))
    e = f"1e{k}"
    trade.update(
        quantity=e,
        multiplier=e,
        entry={"mid_price": e, "spread_bps": "20", "slippage_bps": "5"},
        exit={"mid_price": e, "spread_bps": "20", "slippage_bps": "5"},
        commission_entry={
            "fixed_per_order": "0.01",
            "per_unit": "0",
            "notional_rate": "0",
            "minimum": "0",
        },
        commission_exit={
            "fixed_per_order": "0",
            "per_unit": "0",
            "notional_rate": "0",
            "minimum": "0",
        },
        tick_size="0",
    )
    return trade


# --- S01: exact guard retest -------------------------------------------------


def test_s01_forced_low_precision_k40_is_caught(monkeypatch):
    monkeypatch.setattr(ledger, "trade_required_precision", lambda trade: 28)
    with pytest.raises(RuntimeError, match="component sum|conservation"):
        ledger.calculate_trade(parse_trade(_r01_shape(40)))


def test_s01_forced_low_precision_k40_batch_is_caught(monkeypatch):
    monkeypatch.setattr(ledger, "trade_required_precision", lambda trade: 28)
    with pytest.raises(RuntimeError, match="component sum|conservation"):
        ledger.calculate_batch([parse_trade(_r01_shape(40))])


def test_s01_k40_exact_at_full_precision():
    row = ledger.calculate_trade(parse_trade(_r01_shape(40)))
    components = (
        row.entry_ledger.spread_cost,
        row.exit_ledger.spread_cost,
        row.entry_ledger.slippage_cost,
        row.exit_ledger.slippage_cost,
        row.entry_ledger.rounding_cost,
        row.exit_ledger.rounding_cost,
        row.entry_ledger.commission,
        row.exit_ledger.commission,
    )
    assert sum((Fraction(c) for c in components), Fraction(0)) == Fraction(
        row.total_friction
    )
    assert Fraction(row.gross_pnl) - Fraction(row.net_pnl) == Fraction(
        row.total_friction
    )
    # The 0.01 entry commission survives at this scale.
    assert row.entry_ledger.commission == Fraction(1, 100)


def test_s01_forced_low_precision_stop_guard_is_caught(monkeypatch):
    # Stop guard shares the exact-retest discipline: force the stop
    # precision low on a cross-scale trade with a stop rule and the
    # §6.6 reconciliation must raise instead of reporting a net that
    # dropped a small component.
    from frictionledger.core import stops

    trade_dict = _r01_shape(40)
    trade_dict["stop"] = {"loss_pct": "0.01", "anchor": "ENTRY_FILL"}
    trade = parse_trade(trade_dict)
    monkeypatch.setattr(stops, "stop_required_precision", lambda t, r: 28)
    monkeypatch.setattr(ledger, "trade_required_precision", lambda t: 28)
    with pytest.raises(RuntimeError):
        ledger.calculate_trade(trade)


# --- S02: rollback restoration failure surfaces ------------------------------


def test_s02_rollback_restore_failure_is_reported(tmp_path, monkeypatch):
    first = tmp_path / "a.json"
    second = tmp_path / "b.csv"
    first.write_text("OLD-A", encoding="utf-8")
    second.write_text("OLD-B", encoding="utf-8")
    real_replace = json_io.os.replace
    state = {"installs": 0}

    def flaky_replace(src, dst):
        src_s, dst_s = str(src), str(dst)
        if src_s.endswith(".tmp"):
            state["installs"] += 1
            if state["installs"] == 2:
                raise OSError("injected install failure")
        if src_s.endswith(".bak") and dst_s == str(second):
            raise OSError("injected restore failure")
        return real_replace(src, dst)

    monkeypatch.setattr(json_io.os, "replace", flaky_replace)
    with pytest.raises(AtomicWriteError) as excinfo:
        json_io.atomic_write_many([(first, "NEW-A"), (second, "NEW-B")])

    message = str(excinfo.value)
    assert "injected install failure" in message
    assert "injected restore failure" in message
    assert str(second) in message
    # The retained backup holding OLD-B is named and still on disk.
    retained = [p for p in tmp_path.iterdir() if p.name.endswith(".bak")]
    assert len(retained) == 1
    assert retained[0].read_text(encoding="utf-8") == "OLD-B"
    assert str(retained[0]) in message
    assert excinfo.value.failures
    # First target was restored to its previous generation.
    assert first.read_text(encoding="utf-8") == "OLD-A"


# --- S03: backup cleanup failure surfaces ------------------------------------


def test_s03_backup_cleanup_failure_is_reported(tmp_path, monkeypatch):
    first = tmp_path / "a.json"
    second = tmp_path / "b.csv"
    first.write_text("OLD-A", encoding="utf-8")
    second.write_text("OLD-B", encoding="utf-8")
    real_replace = json_io.os.replace
    real_unlink = json_io.os.unlink
    state = {"installs": 0}

    def counting_replace(src, dst):
        if str(src).endswith(".tmp"):
            state["installs"] += 1
        return real_replace(src, dst)

    def flaky_unlink(path, *args, **kwargs):
        if (
            str(path).endswith(".bak")
            and "b.csv" in str(path)
            and state["installs"] >= 2
        ):
            raise OSError("injected cleanup failure")
        return real_unlink(path, *args, **kwargs)

    monkeypatch.setattr(json_io.os, "replace", counting_replace)
    monkeypatch.setattr(json_io.os, "unlink", flaky_unlink)
    with pytest.raises(AtomicWriteError) as excinfo:
        json_io.atomic_write_many([(first, "NEW-A"), (second, "NEW-B")])

    message = str(excinfo.value)
    assert "injected cleanup failure" in message
    # Outputs were installed and stay installed.
    assert first.read_text(encoding="utf-8") == "NEW-A"
    assert second.read_text(encoding="utf-8") == "NEW-B"
    retained = [p for p in tmp_path.iterdir() if p.name.endswith(".bak")]
    assert len(retained) == 1
    assert retained[0].read_text(encoding="utf-8") == "OLD-B"
    assert str(retained[0]) in message


def test_s03_successful_export_still_leaves_no_backups(tmp_path):
    first = tmp_path / "a.json"
    second = tmp_path / "b.csv"
    first.write_text("OLD-A", encoding="utf-8")
    json_io.atomic_write_many([(first, "NEW-A"), (second, "NEW-B")])
    assert first.read_text(encoding="utf-8") == "NEW-A"
    assert second.read_text(encoding="utf-8") == "NEW-B"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a.json", "b.csv"]
