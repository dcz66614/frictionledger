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
