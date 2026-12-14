"""P050-T009 chart-builder tests.

Anchored to PROJECT_BOOK §5.1 (cost waterfall; sensitivity figure
with spread bps x slippage bps and net P&L values), §5.2 (every
figure keeps its spread-convention label) and the P050-T009
completion definition: each chart is labelled with its spread
convention and its numbers come from the core API.
"""

import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from frictionledger.core.ledger import calculate_trade
from frictionledger.core.sensitivity import (
    DEFAULT_SLIPPAGE_BPS,
    DEFAULT_SPREAD_BPS,
    sensitivity_matrix,
    waterfall_data,
)
from frictionledger.validation import InvalidInputError, parse_trade
from ui.charts import parse_bps_grid, sensitivity_heatmap, waterfall_chart

EXAMPLES = ROOT / "examples"
D = Decimal


def _fl_a():
    return parse_trade(json.loads((EXAMPLES / "FL-A.json").read_text(encoding="utf-8")))


def _title(figure) -> str:
    return figure.layout.title.text


# --- waterfall chart -----------------------------------------------------------


def test_waterfall_title_names_trade_and_convention():
    figure = waterfall_chart(calculate_trade(_fl_a()), currency="USD")
    assert "FL-A" in _title(figure)
    assert "QUOTE_WIDTH" in _title(figure)
    assert "USD" in figure.layout.yaxis.title.text
    assert "P&L component" in figure.layout.xaxis.title.text


def test_waterfall_data_matches_core_waterfall():
    ledger = calculate_trade(_fl_a())
    figure = waterfall_chart(ledger, currency="USD")
    trace = figure.data[0]
    data = waterfall_data(ledger)
    assert list(trace.x) == [item.label for item in data.items]
    assert list(trace.measure) == [item.measure for item in data.items]
    assert list(trace.y) == pytest.approx(
        [float(item.value) for item in data.items]
    )
    # §8.1: Gross 0, costs -1/-1/-0.5/-0.5/0/-0.5/-0.5, Net -4.
    assert list(trace.y) == pytest.approx([0, -1, -1, -0.5, -0.5, 0, -0.5, -0.5, -4])
    assert "QUOTE_WIDTH" in trace.hovertemplate


def test_waterfall_per_fill_title_uses_its_convention():
    trade = parse_trade(json.loads((EXAMPLES / "FL-C.json").read_text(encoding="utf-8")))
    figure = waterfall_chart(calculate_trade(trade), currency="USD")
    assert "PER_FILL_ADVERSE" in _title(figure)
    assert list(figure.data[0].y)[-1] == pytest.approx(-6.0)  # §8.2


# --- sensitivity heatmap -------------------------------------------------------


def test_heatmap_title_and_axes_name_convention_and_units():
    matrix = sensitivity_matrix(_fl_a(), DEFAULT_SPREAD_BPS, DEFAULT_SLIPPAGE_BPS)
    figure = sensitivity_heatmap(matrix, currency="USD")
    assert "FL-A" in _title(figure)
    assert "QUOTE_WIDTH" in _title(figure)
    assert "bps" in figure.layout.xaxis.title.text
    assert "bps" in figure.layout.yaxis.title.text
    assert "QUOTE_WIDTH" in figure.data[0].colorbar.title.text
    assert "USD" in figure.data[0].colorbar.title.text


def test_heatmap_grid_values_match_matrix():
    matrix = sensitivity_matrix(_fl_a(), DEFAULT_SPREAD_BPS, DEFAULT_SLIPPAGE_BPS)
    figure = sensitivity_heatmap(matrix, currency="USD")
    trace = figure.data[0]
    assert list(trace.x) == [0.0, 10.0, 20.0, 40.0, 80.0]
    assert list(trace.y) == [0.0, 5.0, 10.0, 20.0]
    z = [list(row) for row in trace.z]
    assert len(z) == 4 and all(len(row) == 5 for row in z)
    # Slippage-5 row (index 1), spread-20 column (index 2): FL-A itself.
    assert z[1][2] == pytest.approx(-4.0)
    assert trace.text[1][2] == "-4"
    expected = [[float(value) for value in row] for row in matrix.net_pnl_grid()]
    assert z == [pytest.approx(row) for row in expected]


def test_heatmap_per_fill_convention_label():
    trade = parse_trade(json.loads((EXAMPLES / "FL-C.json").read_text(encoding="utf-8")))
    matrix = sensitivity_matrix(trade, [D(20)], [D(5)])
    figure = sensitivity_heatmap(matrix, currency="USD")
    assert "PER_FILL_ADVERSE" in _title(figure)
    assert figure.data[0].z[0][0] == pytest.approx(-6.0)


# --- grid text parsing ---------------------------------------------------------


def test_parse_bps_grid_accepts_comma_separated_decimals():
    assert parse_bps_grid("0,10, 20,40.5", "sensitivity.spread_bps_values") == (
        D("0"),
        D("10"),
        D("20"),
        D("40.5"),
    )


@pytest.mark.parametrize("text", ["", "10,,20", "abc", "10,"])
def test_parse_bps_grid_rejects_malformed_text(text):
    with pytest.raises(InvalidInputError):
        parse_bps_grid(text, "sensitivity.spread_bps_values")


# --- discipline ----------------------------------------------------------------


def test_charts_source_copies_no_core_formula():
    source = (ROOT / "ui" / "charts.py").read_text(encoding="utf-8")
    assert "waterfall_data" in source  # numbers come from the core
    assert "10000" not in source
    assert "compute_leg_price" not in source
    assert "calculate_fee" not in source


# --- app smoke: charts wired into the main result area -------------------------

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest


def test_apptest_shows_waterfall_and_sensitivity_sections():
    at = AppTest.from_file(str(ROOT / "app.py")).run(timeout=180)
    assert not at.exception, [str(exc.value) for exc in at.exception]
    subheaders = [element.value for element in at.subheader]
    assert "Cost waterfall" in subheaders
    assert "Scenario sensitivity" in subheaders
    assert len(at.download_button) == 2  # T008 downloads unchanged
    metrics = {metric.label: metric.value for metric in at.metric}
    assert metrics["Net P&L"] == "-4.00 USD"  # §8.1 FL-A default
