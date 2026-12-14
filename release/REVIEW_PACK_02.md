# REVIEW_PACK_02.md — P050 FrictionLedger T011 review pack 2/22

## FILE: app.py LINES 1-495 FILE_SHA256 6a475532e432e5c06c0afc86bebc10292eb5ea9344ae85a341f78e376577feb9 FILE_BYTES 17725

```text
"""FrictionLedger Streamlit main interface (P050-T008).

Implements PROJECT_BOOK §5.1 (layout) and §5.2 (interaction rules):
top status bar, left input area, KPI cards, two-sided price ladder,
per-leg ledger, stop explanation with both anchors side by side, the
§8.2 spread-convention comparison, and report/ledger downloads.

Discipline:
- The UI calls only public APIs — ``parse_trade`` (via
  ``ui.components.try_build_trade``), ``calculate_trade``,
  ``compare_spread_conventions``, ``calculate_stop`` and the io
  serializers. No pricing formula is re-implemented here.
- Every result section carries the active spread-convention label.
- The stop trigger is always named "trigger reference price (mid
  basis)" and the stop execution price "simulated exit fill price";
  the two are never conflated.
- Invalid input clears the result area and shows field-level errors;
  stale results are never presented as new ones.
- Fully offline: no external requests, fonts or assets are loaded.
  Run with: streamlit run app.py --server.address 127.0.0.1
  --server.headless true
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for _candidate in (ROOT, ROOT / "src"):
    if str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))

import streamlit as st  # noqa: E402

import frictionledger  # noqa: E402
from frictionledger.core.ledger import (  # noqa: E402
    calculate_trade,
    compare_spread_conventions,
)
from frictionledger.core.sensitivity import (  # noqa: E402
    DEFAULT_SLIPPAGE_BPS,
    DEFAULT_SPREAD_BPS,
    sensitivity_matrix,
)
from frictionledger.io import CALCULATION_VERSION  # noqa: E402
from frictionledger.models import (  # noqa: E402
    SCHEMA_REPORT,
    SCHEMA_TRADE,
)
from frictionledger.validation import InvalidInputError  # noqa: E402
from ui import components as ui  # noqa: E402
from ui.charts import parse_bps_grid, sensitivity_heatmap, waterfall_chart  # noqa: E402

EXAMPLES_DIR = ROOT / "examples"

st.set_page_config(
    page_title="FrictionLedger — LOCAL / OFFLINE",
    layout="wide",
)


# --- session state -----------------------------------------------------------


def _apply_preset(name: str) -> None:
    trade = ui.load_preset_trade(name, EXAMPLES_DIR)
    state = ui.state_from_trade(trade)
    for key, value in state.items():
        st.session_state[key] = value
    st.session_state["preset_name"] = name
    st.session_state["preset_snapshot"] = ui.build_trade_dict(state)


def _on_load_preset() -> None:
    _apply_preset(st.session_state["preset_choice"])


def _on_reset() -> None:
    st.session_state["preset_choice"] = ui.DEFAULT_PRESET
    _apply_preset(ui.DEFAULT_PRESET)


if "preset_name" not in st.session_state:
    st.session_state["preset_choice"] = ui.DEFAULT_PRESET
    _apply_preset(ui.DEFAULT_PRESET)


def _current_state() -> dict[str, object]:
    return {key: st.session_state.get(key) for key in ui.STATE_KEYS}


def _is_modified(state: dict[str, object]) -> bool:
    snapshot = st.session_state.get("preset_snapshot")
    if snapshot is None:
        return False
    try:
        return ui.build_trade_dict(state) != snapshot
    except InvalidInputError:
        return True


# --- left input area (§5.1) ----------------------------------------------------

error_slots: dict[str, object] = {}

with st.sidebar:
    st.header("Inputs")

    st.selectbox(
        "Synthetic preset",
        ui.preset_names(),
        key="preset_choice",
        help="Bundled synthetic samples. Loading replaces all inputs.",
    )
    load_col, reset_col, calc_col = st.columns(3)
    load_col.button("Load preset", on_click=_on_load_preset)
    reset_col.button("Reset", on_click=_on_reset)
    calc_col.button("Calculate")
    st.caption(
        "Results also recompute automatically whenever any input "
        "changes. Decimal fields are text so values stay exact."
    )

    st.subheader("Direction")
    st.segmented_control(
        "Direction",
        ["LONG", "SHORT"],
        key="side",
        label_visibility="collapsed",
    )
    error_slots["side"] = st.empty()

    st.subheader("Contract")
    st.text_input("Trade ID", key="trade_id")
    st.text_input("Currency", key="currency")
    st.text_input("Quantity", key="quantity", help="Must be > 0.")
    st.text_input("Multiplier", key="multiplier", help="Must be > 0.")
    st.text_input(
        "Tick size",
        key="tick_size",
        help="0 disables tick rounding; otherwise fills round adversely to the tick.",
    )
    st.number_input(
        "Currency decimals",
        min_value=0,
        max_value=8,
        step=1,
        key="currency_decimals",
        help="Commission rounding and money display decimals (0-8).",
    )
    error_slots["contract"] = st.empty()

    st.subheader("Spread convention")
    st.selectbox(
        "Spread convention",
        ["QUOTE_WIDTH", "PER_FILL_ADVERSE"],
        key="spread_convention",
        label_visibility="collapsed",
    )
    st.caption(ui.convention_semantics(st.session_state["spread_convention"]))
    st.caption(ui.CONVENTION_SHARED_NOTE)
    error_slots["spread_convention"] = st.empty()

    st.subheader("Entry")
    st.text_input("Entry mid price", key="entry_mid", help="Reference mid; must be > 0.")
    st.text_input("Entry spread (bps)", key="entry_spread", help="Must be >= 0.")
    st.text_input("Entry slippage (bps)", key="entry_slippage", help="Must be >= 0.")
    error_slots["entry"] = st.empty()

    st.subheader("Exit")
    st.text_input("Exit mid price", key="exit_mid", help="Reference mid; must be > 0.")
    st.text_input("Exit spread (bps)", key="exit_spread", help="Must be >= 0.")
    st.text_input("Exit slippage (bps)", key="exit_slippage", help="Must be >= 0.")
    error_slots["exit"] = st.empty()

    st.subheader("Entry commission")
    st.text_input("Entry fixed per order", key="ce_fixed")
    st.text_input("Entry per unit", key="ce_per_unit")
    st.text_input("Entry notional rate", key="ce_notional")
    st.text_input("Entry minimum", key="ce_minimum")
    error_slots["commission_entry"] = st.empty()

    st.subheader("Exit commission")
    st.text_input("Exit fixed per order", key="cx_fixed")
    st.text_input("Exit per unit", key="cx_per_unit")
    st.text_input("Exit notional rate", key="cx_notional")
    st.text_input("Exit minimum", key="cx_minimum")
    error_slots["commission_exit"] = st.empty()

    st.subheader("Stop loss")
    st.toggle("Enable stop-loss calculation", key="stop_enabled")
    st.text_input(
        "Stop loss percent (%)",
        key="stop_loss_percent",
        help="Percent of the anchor price; 1 means 1%. Allowed range 0% to 50%.",
        disabled=not st.session_state.get("stop_enabled", False),
    )
    st.selectbox(
        "Stop anchor",
        ["ENTRY_MID", "ENTRY_FILL"],
        key="stop_anchor",
        help="ENTRY_MID anchors at the entry mid; ENTRY_FILL at the simulated entry fill.",
        disabled=not st.session_state.get("stop_enabled", False),
    )
    st.caption(
        "Both anchors are always shown side by side in the results. "
        "The trigger reference price (mid basis) is not an executed "
        "price; the simulated exit fill price applies exit-leg costs."
    )
    error_slots["stop"] = st.empty()
    error_slots["summary"] = st.empty()


def _slot_for(field: str):
    for prefix in (
        "commission_entry",
        "commission_exit",
        "spread_convention",
        "entry",
        "exit",
        "stop",
        "side",
    ):
        if field == prefix or field.startswith(prefix + "."):
            return error_slots[prefix]
    return error_slots["contract"]


# --- validate, then compute (never show stale results) -------------------------

state = _current_state()
trade, errors = ui.try_build_trade(state)

for field, reason in errors.items():
    _slot_for(field).error(f"{ui.field_label(field)}: {reason}")
if errors:
    error_slots["summary"].error(
        "Fix the highlighted field(s). No results are shown for invalid inputs."
    )

# --- top status bar (§5.1) -----------------------------------------------------

preset_name = st.session_state["preset_name"]
preset_label = preset_name + (" (modified)" if _is_modified(state) else "")
convention_now = str(state.get("spread_convention") or "")

header_left, header_right = st.columns([3, 2])
with header_left:
    st.title("FrictionLedger")
    st.caption(
        f"Version {frictionledger.__version__} · LOCAL / OFFLINE · "
        "per-leg transaction-cost ledger with explicit spread semantics"
    )
with header_right:
    st.markdown(f"**Preset / sample:** {preset_label}")
    st.markdown(f"**Trade ID:** {state.get('trade_id') or '—'}")
    st.markdown(f"**Spread convention:** {convention_now or '—'}")

st.divider()

if errors or trade is None:
    st.error(
        "Invalid inputs — the result area is cleared until every field "
        "is valid. Previous results are not shown as new results."
    )
    for field, reason in errors.items():
        st.markdown(f"- **{ui.field_label(field)}** (`{field}`): {reason}")
    st.stop()

# --- compute through the public core API ---------------------------------------

try:
    ledger = calculate_trade(trade)
except InvalidInputError as exc:
    # Calculation-time input failures (e.g. a tick-rounded fill that
    # would be non-positive, §6.2) surface as field errors, never as
    # an uncaught exception (F05).
    _slot_for(exc.field).error(f"{ui.field_label(exc.field)}: {exc.reason}")
    st.error(
        "Calculation rejected these inputs — the result area is cleared. "
        f"**{ui.field_label(exc.field)}** (`{exc.field}`): {exc.reason}"
    )
    st.stop()
currency = trade.currency
decimals = trade.currency_decimals
convention = trade.spread_convention.value

st.info(
    f"Spread convention for every figure below: **{convention}** — "
    f"{ui.convention_semantics(convention)}"
)

# KPI cards (§5.1)
st.subheader("Key figures")
kpi_cols = st.columns(4)
for col, (label, value) in zip(kpi_cols, ui.kpi_values(ledger, currency, decimals)):
    col.metric(label, value)
st.caption(
    f"Convention: {convention} · Currency: {currency} · Money shown to "
    f"{decimals} decimals (display rounding only; core values are exact). "
    "Friction bps uses the entry reference notional as its denominator."
)

# Price ladder (§5.1: Mid → Spread → Slippage → Tick rounding → Fill)
st.subheader("Price ladder (per leg)")
st.dataframe(
    ui.price_ladder_rows(trade, ledger, currency, decimals),
    hide_index=True,
    width="stretch",
)
st.caption(
    f"Convention: {convention}. The core forms the intermediate prices; "
    "each step lists the booked component (per-fill bps and currency "
    "cost) exactly as the core reports it. Fill prices are simulated."
)

# Cost waterfall (§5.1: Gross P&L minus each cost equals Net P&L)
st.subheader("Cost waterfall")
st.plotly_chart(waterfall_chart(ledger, currency=currency), width="stretch")
st.caption(
    f"Convention: {convention}. Each cost bar is a booked ledger line "
    "item (tick rounding combines both legs); the bars sum exactly to "
    "Total Friction, so Gross P&L minus Total Friction equals Net P&L."
)

# Per-leg ledger (§5.1)
st.subheader("Per-leg ledger")
st.dataframe(
    ui.ledger_table_rows(ledger, currency, decimals),
    hide_index=True,
    width="stretch",
)
st.caption(
    f"Convention: {convention}. Conservation: Gross P&L − Net P&L = "
    "Total Friction. Spread, slippage, tick rounding and commission "
    "are separate line items on each leg."
)

# Spread-convention comparison (§8.2, side by side)
st.subheader("Spread-convention comparison")
try:
    comparison = compare_spread_conventions(trade)
except InvalidInputError as exc:
    st.warning(
        "The convention comparison is unavailable for these inputs: "
        f"{ui.field_label(exc.field)} — {exc.reason}. The figures above "
        f"remain valid under {convention}."
    )
else:
    st.dataframe(
        ui.convention_comparison_rows(comparison, currency, decimals),
        hide_index=True,
        width="stretch",
    )
    st.caption(
        "Same inputs priced under both conventions. Friction difference "
        "(PER_FILL_ADVERSE − QUOTE_WIDTH): "
        f"{ui.format_money(comparison.friction_delta, currency, decimals)}. "
        "This shows the result of two different input meanings; it does "
        "not say either convention is correct for a given venue."
    )

# Stop explanation (§5.1 stop card, §5.2 both anchors)
if trade.stop is not None and ledger.stop_ledger is not None:
    st.subheader("Stop-loss explanation")
    selected = trade.stop.anchor
    # The selected anchor's result comes from calculate_trade above;
    # the other anchor is a comparison whose failure degrades to
    # "对照不可用" instead of interrupting the selected result (F06).
    by_anchor, unavailable = ui.stop_anchor_results(trade, ledger.stop_ledger)
    for anchor, reason in unavailable.items():
        st.warning(f"对照不可用：{anchor.value} — {reason}")
    st.dataframe(
        ui.stop_comparison_rows(by_anchor, selected, currency, decimals, unavailable),
        hide_index=True,
        width="stretch",
    )
    st.caption(
        f"Convention: {convention} · Stop loss: "
        f"{ui.fraction_to_percent_str(trade.stop.loss_pct)}% · Selected "
        f"anchor: {selected.value}. Both anchors are shown for "
        "comparison; switching the anchor updates the selected column."
    )
    st.markdown(ui.STOP_WORDING_NOTE)
else:
    st.subheader("Stop-loss explanation")
    st.markdown(
        "Stop-loss calculation is off. Enable it in the left panel to "
        "see the trigger reference price (mid basis), the simulated "
        "exit fill price and the net P&L at stop for both anchors."
    )

# Scenario sensitivity (§5.1 heatmap, FR11): both legs share each grid
# value; every cell is recomputed by the core API.
st.subheader("Scenario sensitivity")
sens_spread_col, sens_slippage_col = st.columns(2)
sens_spread_col.text_input(
    "Sensitivity spread values (bps, both legs)",
    value=",".join(str(value) for value in DEFAULT_SPREAD_BPS),
    key="sens_spread_bps",
    help="Comma-separated spread inputs applied to both legs in each scenario.",
)
sens_slippage_col.text_input(
    "Sensitivity slippage values (bps, both legs)",
    value=",".join(str(value) for value in DEFAULT_SLIPPAGE_BPS),
    key="sens_slippage_bps",
    help="Comma-separated slippage values applied to both legs in each scenario.",
)
try:
    sens_matrix = sensitivity_matrix(
        trade,
        parse_bps_grid(
            st.session_state["sens_spread_bps"], "sensitivity.spread_bps_values"
        ),
        parse_bps_grid(
            st.session_state["sens_slippage_bps"], "sensitivity.slippage_bps_values"
        ),
    )
except InvalidInputError as exc:
    st.error(
        "Sensitivity grid rejected: "
        f"{ui.field_label(exc.field)} — {exc.reason}. The results above "
        f"remain valid under {convention}."
    )
else:
    st.plotly_chart(
        sensitivity_heatmap(sens_matrix, currency=currency), width="stretch"
    )
    st.dataframe(
        [
            {
                "Spread input (both legs)": ui.format_bps(cell.spread_bps),
                "Slippage (both legs)": ui.format_bps(cell.slippage_bps),
                "Total friction": ui.format_money(
                    cell.total_friction, currency, decimals
                ),
                "Net P&L": ui.format_money(cell.net_pnl, currency, decimals),
                "Friction bps": ui.format_bps(cell.friction_bps),
            }
            for cell in sens_matrix.cells
        ],
        hide_index=True,
        width="stretch",
    )
    st.caption(
        f"Convention: {convention}. Each cell replaces the spread and "
        "slippage of both legs with the grid values and recomputes the "
        "trade through the core API; mid prices, commissions, tick size "
        "and the stop rule are unchanged. Colour and labels show net P&L."
    )

# --- downloads + footer (§5.1) ---------------------------------------------------

st.divider()
st.subheader("Downloads")
report_text, ledger_text = ui.report_downloads(trade)
download_left, download_right = st.columns(2)
download_left.download_button(
    "Download report.json",
    data=report_text,
    file_name="report.json",
    mime="application/json",
)
download_right.download_button(
    "Download ledger.csv",
    data=ledger_text,
    file_name="ledger.csv",
    mime="text/csv",
)
st.caption(
    f"Convention: {convention}. Both files carry the spread convention "
    "with every result (report.json per trade row, ledger.csv per leg "
    "row), so exported figures keep their semantics. Files are "
    "generated only when a download button is clicked; nothing is "
    "written to your folders automatically."
)

st.divider()
st.caption(
    f"Input schema: {SCHEMA_TRADE} · Report schema: {SCHEMA_REPORT} · "
    f"Calculation version: {CALCULATION_VERSION} · Sample ID: "
    f"{trade.trade_id} · Preset: {preset_label}"
)
st.caption(
    "Precision: all money math uses Decimal arithmetic in the core "
    "(context precision at least 28); no binary floating point is used. "
    "Displayed money is rounded to the currency decimals for reading; "
    "downloaded files carry exact decimal strings."
)
st.caption(
    "Offline: this app runs entirely on this machine and makes no "
    "network requests. Simulated fill prices are model outputs, not "
    "market executions."
)
```

## FILE: docs/ADR/ADR-001-spread-conventions.md LINES 1-43 FILE_SHA256 0d3fbf4f15e081ab2d71d9b819cabbf328daa4b763486097fa76ae318ab3cd24 FILE_BYTES 2191

```text
# ADR-001：双价差语义（QUOTE_WIDTH / PER_FILL_ADVERSE）

- 状态：Accepted（P050-T002 冻结，依据 PROJECT_BOOK §6.1–§6.2、§8.2）
- 日期：2026-12-14

## 背景

回测引擎与交易所对"spread"参数的定义不一致：有的指完整 bid-ask quote width，
有的指每次成交的 adverse spread cost。若产品只有一个含糊的 `spread` 参数，
同一数字在不同口径下往返成本相差约一倍，用户无法核对账本（PROJECT_BOOK §1.3、§6.1）。

## 决定

输入必须显式携带枚举 `spread_convention`，且只有两个取值，禁止合并、禁止默认猜测：

- `QUOTE_WIDTH`：输入代表完整 bid-ask quote width；每次执行只计半份，
  `spread_per_fill_bps = input_spread_bps / 2`。
- `PER_FILL_ADVERSE`：输入代表每次成交的 adverse spread cost；每次执行完整计入，
  `spread_per_fill_bps = input_spread_bps`。

每边实际计入的 spread bps 记为 `h_i`（§6.2）：

```text
QUOTE_WIDTH:      h_i = s_i / 2
PER_FILL_ADVERSE: h_i = s_i
a_i = (h_i + l_i) / 10000
raw_fill_i = mid_i * (1 + u_i * a_i)    # u_e = d, u_x = -d; BUY=+1, SELL=-1
spread_cost_i = q * M * mid_i * h_i / 10000
```

平盘往返下，`QUOTE_WIDTH` 的往返价差成本约等于一个完整 quote width；
`PER_FILL_ADVERSE` 约等于输入 per-fill rate 的两倍（§6.1）。两种口径不是同一参数的
两种显示方式。实际引擎采用哪种定义必须由使用者核实，产品只负责把口径显式化并逐边记账。

## 后果

- 数据模型中不存在裸 `spread` 字段；`LegInput.spread_bps` 必须与
  `TradeInput.spread_convention` 一起解读，`LegLedger.spread_per_fill_bps` 记录每边实际计入值。
- 每条输出（`TradeLedger` / 报告行）必须携带 `spread_convention`（§7.2）。
- `compare_spread_conventions` 对同一输入并排给出两种口径（§8.2：FL-A 的
  `QUOTE_WIDTH` net = -4.00，改 `PER_FILL_ADVERSE` net = -6.00），UI 必须并排显示。
- Oracle（T007）必须对两种口径分别生成 expected；mutation 清单包含
  "删除 QUOTE_WIDTH 的除以 2" 与 "PER_FILL_ADVERSE 误除以 2" 两类变异（计划 §9.3）。
```

## FILE: docs/DEDUPE_NOTE.md LINES 1-41 FILE_SHA256 dbcdde436123872194f4ffdd3efb5b9969a7d8ef0c9f0a7233526a6351938c84 FILE_BYTES 2591

```text
# DEDUPE_NOTE：P0003 AlphaSentinel 补核结论（P050-T002）

依据：PROJECT_BOOK §0 GO 条件 6「开工前补核 P0003 AlphaSentinel 的原始项目书可用范围」；
IMPLEMENTATION_PLAN §1.10 与 T002 前置补核要求。补核原件与方法来自施工前补核记录
`~/workspace/p050-establishment/00_control/p0003-check/P0003_CHECK.md`（2026-12-14 ~15:16 GMT）。

## 结论

**CLEAR。** P0003 不覆盖逐笔交易成本语义：无价差语义、无佣金模型、无滑点、
无 tick rounding、无止损锚点。P050 施工前 P0003 补核门通过，无需 ADR 暂停。
证据缺口：无（原件完整可得并已逐项核对）。

## 原件身份（补核记录原文）

- 原件来源：Drive `agent project auto/P0003-alphasentinel/04_source/`（与 P049 补核同一原件）。
- `source-release.zip` SHA-256 `5b9883dd4eac100fc22e1e8eef5af6b05be4e89fad6e2e624fcd08b70d374994`（173 文件）。
- README.md SHA-256 `e852d0433acce41887a53a1436510dc2de32e55a80027181f762a5dbd99ea773`，
  与 SOURCE_MANIFEST.csv 登记值逐字一致，原件身份确认。

## 扫描方法与结果（补核记录原文）

对原件全部 .py 做 P050 机制关键词扫描（spread / commission / slippage / tick /
stop_loss / friction / bps / fill_price / per_fill / quote_width / round-trip /
transaction cost / trading cost），并逐条查命中上下文：

- spread、commission、slippage、stop_loss、friction、fill_price、per_fill、
  quote_width、transaction cost、trading cost：**零命中**。
- `tick` 的原始计数全部为 "ticker" 子串；词边界 `\btick\b` 零命中。
- `bps` 唯一词边界命中：`ebit_margin_yoy_change_bps`（会计指标），与交易成本无关。
- `round-trip` 唯一命中：报告序列化往返测试，与交易往返无关。
- P0003 实际机制：SEC EDGAR 财报抓取 + 财务报表标准化 + Altman Z-Score /
  Beneish M-Score / AI-Washing 风险评分 + 报告/仪表盘。不处理交易成交价、价差、佣金、滑点或止损。

## 机制对照

| 维度 | P0003 AlphaSentinel | P050 FrictionLedger |
|---|---|---|
| 输入 | SEC 财报（EDGAR/Yahoo 抓取） | 用户本地单笔/批量交易 JSON（不联网） |
| 核心对象 | 公司财务报表与会计风险 | 一笔往返交易的双边成本账 |
| 核心算法 | Altman Z / Beneish M / AI-Washing | Decimal 逐边价格形成（双价差语义）+ 双边佣金 + tick rounding + 止损锚点 |
| 输出 | 风险评分、执行简报、仪表盘 | 逐边账本、守恒断言、止损触发/成交对照、敏感性矩阵 |
```

## FILE: docs/FR_EVIDENCE_MAP.md LINES 1-42 FILE_SHA256 a75b6e8ef1ba1142ebb058efbc22e16539bf82fc25e491cf8be459e72fe767b4 FILE_BYTES 6540

```text
# FR01–FR12 evidence map (P050-T010)

Every functional requirement of PROJECT_BOOK §3.1 points at
automated tests. The primary evidence is the T010 integration
suite under `tests/integration/` (one named test per FR, plus
pipeline/UI/offline/hash end-to-end tests); supporting unit and
oracle tests from T002–T009 are listed per row. Verification IDs
(V01–V14, PROJECT_BOOK §11) are cross-referenced where they apply.

| FR | Requirement (§3.1) | Integration evidence (`tests/integration/`) | Supporting tests | V |
|---|---|---|---|---|
| FR01 | LONG / SHORT directions | `test_fr_coverage_e2e.py::test_fr01_long_and_short_directions`; `test_batch_pipeline_e2e.py::test_fr09_batch100_loads_and_calculates` (batch mixes both sides) | `test_fl_b_short_mirrors_fl_a`, `test_fl_b_short_full_table_default_path`, `test_fill_direction_signs`, oracle parity | V02, V05 |
| FR02 | One complete round trip (entry leg + exit leg) | `test_fr_coverage_e2e.py::test_fr02_round_trip_entry_and_exit_legs` (§8.1 fills 100.15 / 99.85) | `test_fla_round_trip`, `test_fl_a_full_table_section_8_1_default_path` | V01, V03 |
| FR03 | Quantity, multiplier, currency, mids, optional tick size | `test_fr_coverage_e2e.py::test_fr03_quantity_multiplier_currency_mid_and_tick` | `test_buy_rounds_up_to_tick`, `test_fills_on_tick_accrue_no_rounding_cost`, `test_currency_decimals_range` | V07 |
| FR04 | QUOTE_WIDTH and PER_FILL_ADVERSE spread conventions | `test_fr_coverage_e2e.py::test_fr04_both_spread_conventions` (§8.1 friction 4 vs §8.2 friction 6); `test_ui_flow_e2e.py::test_fr12_ui_convention_switch_recomputes` | `test_compare_spread_conventions_side_by_side`, `test_convention_comparison_rows_match_section_8_2` | V04 |
| FR05 | Per-leg spread bps and slippage bps inputs | `test_fr_coverage_e2e.py::test_fr05_per_leg_spread_and_slippage_inputs` (entry change leaves exit costs untouched) | `test_cost_formulas_use_leg_mid_and_bps`, `test_adverse_rate_combines_spread_and_slippage` | V02 |
| FR06 | Per-leg commission: fixed, per-unit, notional rate, minimum | `test_fr_coverage_e2e.py::test_fr06_per_leg_commission_schedule_components` (all four components; minimum binds) | `test_all_components_combine`, `test_entry_and_exit_use_their_own_schedules`, `test_fee_rounding_uses_half_up_at_half_cent` | V02 |
| FR07 | Itemized outputs: spread, slippage, tick rounding, both commissions | `test_fr_coverage_e2e.py::test_fr07_itemized_cost_outputs` (six lines sum to total friction; JSON + CSV fields) | `test_conservation_and_component_sum`, `test_csv_fla_values_and_file_round_trip` | V03 |
| FR08 | Stop-loss percent with ENTRY_MID / ENTRY_FILL anchors | `test_fr_coverage_e2e.py::test_fr08_stop_anchors_entry_mid_and_entry_fill` (ENTRY_MID trigger invariant, ENTRY_FILL moves); `test_ui_flow_e2e.py::test_fr12_ui_stop_enable_shows_both_anchors` | `test_entry_mid_trigger_invariant_to_entry_costs_but_net_moves`, `test_entry_fill_trigger_moves_with_entry_fill`, `test_fl_d_entry_mid_full_stop_ledger`, `test_fl_d_entry_fill_full_stop_ledger` | V06 |
| FR09 | Single calculation; batch JSON up to 10,000 trades | `test_batch_pipeline_e2e.py::test_fr09_batch100_loads_and_calculates`; `test_batch_pipeline_e2e.py::test_fr09_batch_limit_10000_accepted_10001_rejected`; `test_fr_coverage_e2e.py::test_fr09_single_and_batch_calculation`; `scripts/benchmark_10k.py` (10,000 trades calculated) | `test_batch_exactly_10000_accepted_by_parser`, `test_batch_over_10000_rejected` | V09, V13 |
| FR10 | JSON report and CSV ledger export | `test_batch_pipeline_e2e.py::test_fr10_batch100_json_export_reread_identical`; `test_batch_pipeline_e2e.py::test_fr10_batch100_csv_export_reread_consistent`; `test_batch_pipeline_e2e.py::test_fr10_batch100_exports_byte_deterministic`; `test_cli_subprocess_e2e.py::test_fr10_cli_batch_subprocess_exports`; `test_fr_coverage_e2e.py::test_fr10_json_and_csv_export` | `test_csv_header_and_row_count`, `test_atomic_write_creates_dirs_and_leaves_no_temp` | V12, V13 |
| FR11 | Cost scenario sensitivity comparison and interactive charts | `test_fr_coverage_e2e.py::test_fr11_sensitivity_matrix_and_export`; `test_ui_flow_e2e.py::test_fr12_ui_default_fl_a_full_flow` (sensitivity section rendered) | `test_fl_a_default_grid_cell_20_5_nets_minus_4`, `test_every_cell_matches_direct_core_recomputation`, `test_apptest_shows_waterfall_and_sensitivity_sections` | V11 |
| FR12 | CLI and local Streamlit UI; runs without network | `test_cli_subprocess_e2e.py` (all 7 subprocess tests); `test_ui_flow_e2e.py` (all 6 AppTest flow tests); `test_offline_guard_e2e.py` (all 3 offline tests); `scripts/offline_probe.py`; `scripts/capture_screenshots.py` (browser request log) | `test_apptest_default_load_shows_fl_a_kpis`, `test_apptest_convention_switch_recomputes` | V10, V11, V13 |

## V01–V14 evidence locations

| V | Gate | Evidence |
|---|---|---|
| V01 | 8 golden samples vs Fraction oracle | `tests/oracle/test_parity.py::test_golden_main_vs_oracle_parity`, `test_golden_expected_matches_oracle`; `evidence/tests/parity_1000.log` |
| V02 | 1,000 fixed-seed parity cases | `scripts/run_parity.py --seed 20261129 --cases 1000`; `evidence/tests/parity_1000.log` |
| V03 | Conservation `gross - net == total_friction` | `test_batch_pipeline_e2e.py::test_v03_batch100_conservation_every_row`; benchmark asserts all 10,000 rows |
| V04 | Both spread semantics vs definitions | FR04 tests above; oracle parity per convention |
| V05 | LONG/SHORT mirror symmetry | FR01 tests above |
| V06 | Stop anchors | FR08 tests above |
| V07 | Tick rounding direction, non-negative rounding cost | FR03 tests above; `tests/unit/test_rounding.py` |
| V08 | 8 semantic mutations killed | `scripts/run_mutations.py`; `evidence/tests/mutations.log` |
| V09 | 10,000 trades ≤ 3 s | `scripts/benchmark_10k.py`; `evidence/performance/BENCHMARK.md` |
| V10 | Offline UI flow, no external requests | `scripts/offline_probe.py`; `evidence/offline/OFFLINE_REPORT.md`; `evidence/screenshots/request_log.json` |
| V11 | ≥5 browser screenshots | `scripts/capture_screenshots.py`; `evidence/screenshots/SCREENSHOTS.md` |
| V12 | 100-run canonical SHA-256 identical | `tests/integration/test_hash_stability_e2e.py`; `scripts/hash_stability.py`; `evidence/tests/hash_stability.log` |
| V13 | CLI validate/calculate/batch/CSV | `tests/integration/test_cli_subprocess_e2e.py`; `evidence/tests/cli_e2e.log` |
| V14 | Delivery integrity | `scripts/verify_release.py` (structural layer at T010; manifest layer at T012); `evidence/tests/verify_release.log` |
```

## FILE: examples/FL-A.json LINES 1-33 FILE_SHA256 71ff4651f584b4317e726d6dcb3a1886eb23c52a8393dab1f14a4a35551128a0 FILE_BYTES 662

```text
{
  "schema": "frictionledger.trade/v1",
  "trade_id": "FL-A",
  "currency": "USD",
  "side": "LONG",
  "quantity": "10",
  "multiplier": "1",
  "spread_convention": "QUOTE_WIDTH",
  "entry": {
    "mid_price": "100",
    "spread_bps": "20",
    "slippage_bps": "5"
  },
  "exit": {
    "mid_price": "100",
    "spread_bps": "20",
    "slippage_bps": "5"
  },
  "commission_entry": {
    "fixed_per_order": "0",
    "per_unit": "0",
    "notional_rate": "0.0005",
    "minimum": "0"
  },
  "commission_exit": {
    "fixed_per_order": "0",
    "per_unit": "0",
    "notional_rate": "0.0005",
    "minimum": "0"
  },
  "tick_size": "0",
  "currency_decimals": 2
}
```

## FILE: examples/FL-B.json LINES 1-33 FILE_SHA256 d5cd9aae8562d9bc941f7a71517fe8445afd01450be6fbba32199189b4dc33f9 FILE_BYTES 663

```text
{
  "schema": "frictionledger.trade/v1",
  "trade_id": "FL-B",
  "currency": "USD",
  "side": "SHORT",
  "quantity": "10",
  "multiplier": "1",
  "spread_convention": "QUOTE_WIDTH",
  "entry": {
    "mid_price": "100",
    "spread_bps": "20",
    "slippage_bps": "5"
  },
  "exit": {
    "mid_price": "100",
    "spread_bps": "20",
    "slippage_bps": "5"
  },
  "commission_entry": {
    "fixed_per_order": "0",
    "per_unit": "0",
    "notional_rate": "0.0005",
    "minimum": "0"
  },
  "commission_exit": {
    "fixed_per_order": "0",
    "per_unit": "0",
    "notional_rate": "0.0005",
    "minimum": "0"
  },
  "tick_size": "0",
  "currency_decimals": 2
}
```

## FILE: examples/FL-C.json LINES 1-33 FILE_SHA256 4b7a044245d74d7b5cbc6d5d580eedc1f21284dcd3c058c3fae78c56a891ff88 FILE_BYTES 667

```text
{
  "schema": "frictionledger.trade/v1",
  "trade_id": "FL-C",
  "currency": "USD",
  "side": "LONG",
  "quantity": "10",
  "multiplier": "1",
  "spread_convention": "PER_FILL_ADVERSE",
  "entry": {
    "mid_price": "100",
    "spread_bps": "20",
    "slippage_bps": "5"
  },
  "exit": {
    "mid_price": "100",
    "spread_bps": "20",
    "slippage_bps": "5"
  },
  "commission_entry": {
    "fixed_per_order": "0",
    "per_unit": "0",
    "notional_rate": "0.0005",
    "minimum": "0"
  },
  "commission_exit": {
    "fixed_per_order": "0",
    "per_unit": "0",
    "notional_rate": "0.0005",
    "minimum": "0"
  },
  "tick_size": "0",
  "currency_decimals": 2
}
```

## FILE: examples/FL-D-stop.json LINES 1-37 FILE_SHA256 e7608a017d2a46a5e8545b6efd2a16e864206b33c71454b22ff27d599b468ce3 FILE_BYTES 734

```text
{
  "schema": "frictionledger.trade/v1",
  "trade_id": "FL-D-stop",
  "currency": "USD",
  "side": "LONG",
  "quantity": "10",
  "multiplier": "1",
  "spread_convention": "QUOTE_WIDTH",
  "entry": {
    "mid_price": "100",
    "spread_bps": "20",
    "slippage_bps": "5"
  },
  "exit": {
    "mid_price": "100",
    "spread_bps": "20",
    "slippage_bps": "5"
  },
  "commission_entry": {
    "fixed_per_order": "0",
    "per_unit": "0",
    "notional_rate": "0.0005",
    "minimum": "0"
  },
  "commission_exit": {
    "fixed_per_order": "0",
    "per_unit": "0",
    "notional_rate": "0.0005",
    "minimum": "0"
  },
  "tick_size": "0",
  "currency_decimals": 2,
  "stop": {
    "loss_pct": "0.01",
    "anchor": "ENTRY_MID"
  }
}
```
