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
