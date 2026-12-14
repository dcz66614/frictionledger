"""Plotly chart builders for FrictionLedger (P050-T009).

Implements the two §5.1 main-area figures:

- the cost waterfall (Gross P&L minus each booked cost line item
  equals Net P&L), built from ``core.sensitivity.waterfall_data``;
- the scenario sensitivity heatmap (x = spread bps, y = slippage bps,
  colour and cell labels = net P&L), built from a
  ``core.sensitivity.SensitivityMatrix``.

Discipline:

- Pure functions returning ``plotly.graph_objects.Figure`` objects.
  No Streamlit import, so the builders are unit-testable without a
  Streamlit runtime (``tests/unit/test_charts.py``); ``app.py`` owns
  rendering via ``st.plotly_chart``.
- No pricing formula is re-implemented here. Every plotted number
  comes from the core (``calculate_trade`` through
  ``sensitivity_matrix`` / ``waterfall_data``). The only numeric
  conversion is ``Decimal`` -> ``float`` for Plotly coordinates, a
  display-only step: exact decimal strings ride along in bar/cell
  labels and hover text, and the downloadable report/CSV carry the
  exact values.
- Every figure title names the trade and its spread convention
  (§5.2: a screenshot must never lose its semantics), and axis and
  colour-bar titles carry their units (§5.3).
"""

from __future__ import annotations

from decimal import Decimal

import plotly.graph_objects as go

from frictionledger.core.sensitivity import (
    SensitivityMatrix,
    waterfall_data,
)
from frictionledger.io import decimal_str
from frictionledger.models import TradeLedger
from frictionledger.validation import InvalidInputError, parse_decimal


def parse_bps_grid(text: str, field: str) -> tuple[Decimal, ...]:
    """Parse a comma-separated bps axis typed in the UI (e.g. ``"0,10,20"``).

    Each token goes through the core decimal parser, so malformed or
    float-style input fails with the same field-level
    ``InvalidInputError`` as trade input. Axis size limits are
    enforced by ``sensitivity_matrix``, not here.
    """
    tokens = [token.strip() for token in text.split(",")]
    if not tokens or any(token == "" for token in tokens):
        raise InvalidInputError(
            field, "enter bps values separated by commas, e.g. 0,10,20,40,80"
        )
    return tuple(parse_decimal(token, field) for token in tokens)


def _signed_text(value: Decimal) -> str:
    """Exact signed decimal string for labels (``+1.5`` / ``-4`` / ``0``)."""
    text = decimal_str(value)
    return f"+{text}" if value > 0 else text


def waterfall_chart(ledger: TradeLedger, *, currency: str | None = None) -> go.Figure:
    """Cost waterfall for one ledger: Gross, cost steps, Net (§5.1).

    The title carries the trade id and the spread convention; the
    y-axis title carries the currency when known. Bar labels and
    hover text show exact decimal amounts.
    """
    data = waterfall_data(ledger)
    convention = data.spread_convention.value
    labels = [item.label for item in data.items]
    figure = go.Figure(
        go.Waterfall(
            name=f"{data.trade_id} · {convention}",
            x=labels,
            y=[float(item.value) for item in data.items],
            measure=[item.measure for item in data.items],
            text=[_signed_text(item.value) for item in data.items],
            textposition="outside",
            customdata=[
                [decimal_str(item.value), decimal_str(item.cumulative)]
                for item in data.items
            ],
            hovertemplate=(
                "%{x}<br>Step: %{customdata[0]}"
                "<br>Running P&L: %{customdata[1]}"
                f"<br>Spread convention: {convention}<extra></extra>"
            ),
            connector={"line": {"color": "rgba(128,128,128,0.5)"}},
        )
    )
    amount_title = f"Amount ({currency})" if currency else "Amount"
    figure.update_layout(
        title=(
            f"Cost waterfall — {data.trade_id} · "
            f"Spread convention: {convention}"
        ),
        xaxis_title="P&L component (Gross P&L minus each cost equals Net P&L)",
        yaxis_title=amount_title,
        showlegend=False,
    )
    return figure


def sensitivity_heatmap(
    matrix: SensitivityMatrix, *, currency: str | None = None
) -> go.Figure:
    """Scenario sensitivity heatmap: net P&L over spread x slippage (§5.1).

    x = spread input bps (both legs), y = slippage bps (both legs),
    colour and cell labels = net P&L. The title and colour bar name
    the spread convention and currency so the figure stays
    self-describing outside the app (§5.2).
    """
    convention = matrix.spread_convention.value
    grid = matrix.net_pnl_grid()
    net_title = f"Net P&L ({currency})" if currency else "Net P&L"
    figure = go.Figure(
        go.Heatmap(
            name=f"{matrix.trade_id} · {convention}",
            x=[float(value) for value in matrix.spread_bps_values],
            y=[float(value) for value in matrix.slippage_bps_values],
            z=[[float(value) for value in row] for row in grid],
            text=[[decimal_str(value) for value in row] for row in grid],
            texttemplate="%{text}",
            customdata=[
                [
                    [
                        decimal_str(cell.spread_bps),
                        decimal_str(cell.slippage_bps),
                        decimal_str(cell.total_friction),
                        decimal_str(cell.friction_bps),
                    ]
                    for cell in matrix.cells[
                        row * len(matrix.spread_bps_values) : (row + 1)
                        * len(matrix.spread_bps_values)
                    ]
                ]
                for row in range(len(matrix.slippage_bps_values))
            ],
            hovertemplate=(
                "Spread input: %{customdata[0]} bps (both legs)"
                "<br>Slippage: %{customdata[1]} bps (both legs)"
                "<br>Net P&L: %{text}"
                "<br>Total friction: %{customdata[2]}"
                "<br>Friction: %{customdata[3]} bps"
                f"<br>Spread convention: {convention}<extra></extra>"
            ),
            colorscale="RdYlGn",
            zmid=0,
            colorbar={"title": f"{net_title} · {convention}"},
        )
    )
    figure.update_layout(
        title=(
            f"Scenario sensitivity — {matrix.trade_id} · "
            f"Spread convention: {convention}"
        ),
        xaxis_title="Spread input (bps, both legs)",
        yaxis_title="Slippage (bps, both legs)",
    )
    return figure


__all__ = [
    "parse_bps_grid",
    "sensitivity_heatmap",
    "waterfall_chart",
]
