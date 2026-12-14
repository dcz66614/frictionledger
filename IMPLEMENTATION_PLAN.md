# P050 摩擦账 FrictionLedger｜正式实施计划书

**副标题：12 张原子任务卡、双价差语义 Oracle、离线交互演示与发布证据合同**

| 项目字段 | 冻结值 |
|---|---|
| PROJECT_ID | `P050` |
| SLUG | `frictionledger` |
| SPEC_VERSION | `1.0.0` |
| 计划日期 | 2026-11-29 |
| 计划状态 | `READY_FOR_DISPATCH / NO_CODE_BUILT` |
| 权威产品契约 | `PROJECT_BOOK.md` 1.0.0 |
| 总工作量 | 68 小时；单人两周 |
| 许可证 | MIT |
| Owner 代理 | Muse（调度、门禁、核验、归档；不写业务代码或测试） |

> 本计划只定义施工与验收。所有测试数量、性能阈值和截图要求均为待测门槛，不是已执行结果。每个代码、修复、评审、集成任务均须在既有免费模型平台开启全新独立会话；Muse 不编写业务代码、不直接实施开发。

## 1. 不可变施工决定与开工门槛

1. 只做 P050 FrictionLedger，不扩展为回测引擎、交易机器人或行情平台。
2. 必须实现两种价差语义：`QUOTE_WIDTH`（完整 quote width 平分到两边）与 `PER_FILL_ADVERSE`（每次执行完整计入输入值）。不得合并成一个含糊的 `spread` 字段。
3. Entry 与 Exit 分别计算 spread、slippage、tick rounding 和 commission；佣金按每个 leg 计算，不能只在平仓汇总。
4. 止损输出必须分开 `stop_trigger_mid` 与 `exit_fill_price`；`ENTRY_MID` 与 `ENTRY_FILL` 两种锚点都必须实现。
5. 核心计算使用 Python `Decimal`；独立 Oracle 使用 `fractions.Fraction`；Oracle 不得调用主实现函数求期望值。
6. 只支持一个完整 round-trip（一个 entry fill + 一个 exit fill）；部分成交、订单簿、市场冲击、资金费率、FX、maker/taker、阶梯费率不进入 MVP。
7. 数据全部合成；不做真人访谈、真人标注或真人用户测试门；不联网采集行情。
8. 产品运行时不得依赖 LLM、GPU、收费 API、账号、数据库或远程服务。
9. `PROJECT_BOOK.md/.docx` 与 `IMPLEMENTATION_PLAN.md/.docx` 四份规格文件和 `P050_SPEC_BUNDLE.zip` 已真实归档、非空且版本一致后，才允许开始 T001。
10. T002 在开工前补核 P0003 AlphaSentinel 原始项目书可用范围。若发现核心机制冲突，立即停止后续开发并提交 ADR；若原件仍不可得，必须把证据缺口写入 `DEDUPE_NOTE.md`，不得虚构“全文已读”。
11. 当前虚拟机 OS、Python、浏览器和可用磁盘由 T001 实测；不得把历史环境当成本轮事实。
12. 同一文件只允许一个任务拥有写权限；使用独立 Git worktree/分支，先验收再合并。

## 2. 阶段门槛与总任务表

| 阶段 | 任务 | 交付范围 | 退出门槛 |
|---|---|---|---|
| S0 契约与环境 | T001–T002 | 环境实测、仓库骨架、数据模型、语义 ADR、去重补核 | 依赖锁可重建；接口冻结；两种 spread convention 和 stop 语义无歧义 |
| S1 数值内核 | T003–T005 | fill/价差/滑点/tick、佣金、账本、止损 | 单元测试通过；gross-net 守恒；长短方向对称 |
| S2 独立验证 | T007 | Fraction Oracle、Golden fixtures、性质测试 | Golden 与 1,000 个固定 seed 案例 parity 100% |
| S3 I/O 与交互 | T006、T008–T009 | JSON/CSV、CLI、Streamlit、敏感性图 | 单笔/批量可运行；UI 展示两种 convention 与止损价差 |
| S4 集成验收 | T010 | 离线、端到端、性能、截图、release verifier | 10,000 笔 ≤3 秒目标；零外部请求；UI 证据齐备 |
| S5 独立审查与冻结 | T011–T012 | 独立代码审查、修复闭环、源包、清单、Drive 归档 | P0/P1 清零；哈希/清单/源码一致；交付清单完整 |

### 2.1 68 小时预算

| TASK_ID | 预算 |
|---|---:|
| P050-T001 环境与仓库 | 2h |
| P050-T002 语义契约与去重补核 | 4h |
| P050-T003 价格与逐边账本核心 | 8h |
| P050-T004 佣金与 tick rounding | 6h |
| P050-T005 止损计算 | 6h |
| P050-T006 JSON/CSV/CLI | 6h |
| P050-T007 独立 Fraction Oracle | 8h |
| P050-T008 Streamlit 主界面 | 10h |
| P050-T009 敏感性分析与图表导出 | 5h |
| P050-T010 集成、离线与性能验收 | 5h |
| P050-T011 独立代码审查 | 3h |
| P050-T012 文档、打包与冻结 | 5h |
| **合计** | **68h** |

## 3. 环境发现与版本锁定

T001 必须在真实 VM 中执行并归档：

```bash
python --version
python -c "import sys, platform; print(sys.executable); print(platform.platform()); print(platform.machine())"
python -m pip --version
git --version
python -c "import shutil; print('browser:', shutil.which('chromium') or shutil.which('google-chrome') or shutil.which('msedge'))"
```

如 Python 不是 3.12.x，优先使用 VM 已安装且获准的版本切换方式；不要求购买新工具或账号。记录 CPU 核数、RAM、可用磁盘、OS、Python/pip、浏览器、工作区绝对路径和 UTC 时间。

### 3.1 技术栈锁定策略

- Python 3.12.x。
- 主内核只用标准库 `decimal`、`dataclasses`、`argparse`、`json`、`csv`。
- Web UI：Streamlit 1.x；图表：Plotly 6.x。
- 测试：pytest 8.x/9.x 兼容版。
- 依赖精确版本在 T001/T002 选定并写入 `requirements.lock`；后续任务不得无 ADR 升级。
- 禁止加入 Pandas、NumPy、DuckDB、数据库、HTTP 客户端或 LLM SDK，除非变更经 ADR 批准；MVP 当前不需要它们。

推荐启动命令：

```bash
python -m venv .venv
# Linux:
source .venv/bin/activate
# Windows PowerShell:
# .venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest -q
```

## 4. 工作区布局与文件所有权

```text
P050-frictionledger/
├── pyproject.toml
├── requirements.lock
├── README.md
├── LICENSE
├── THIRD_PARTY_NOTICES.md
├── .streamlit/config.toml
├── app.py
├── src/frictionledger/
│   ├── __init__.py
│   ├── models.py
│   ├── validation.py
│   ├── core/
│   │   ├── prices.py
│   │   ├── fees.py
│   │   ├── ledger.py
│   │   ├── stops.py
│   │   └── sensitivity.py
│   ├── io/
│   │   ├── json_io.py
│   │   └── csv_export.py
│   ├── cli.py
│   └── __main__.py
├── ui/
│   ├── components.py
│   └── charts.py
├── examples/
│   ├── FL-A.json
│   ├── FL-B.json
│   ├── FL-D-stop.json
│   └── batch-100.json
├── tests/
│   ├── oracle/
│   ├── golden/
│   ├── unit/
│   └── integration/
├── scripts/
│   └── verify_release.py
├── docs/
│   ├── ADR/
│   ├── DEDUPE_NOTE.md
│   └── TEST_REPORT.md
├── evidence/
│   ├── env/
│   ├── tests/
│   ├── performance/
│   ├── offline/
│   └── screenshots/
└── release/
    ├── REVIEW_INDEX.md
    ├── REVIEW_PACK_01.md
    ├── RELEASE_MANIFEST.json
    └── SHA256SUMS
```

### 4.1 文件所有权

| 文件/目录 | 唯一所有任务 |
|---|---|
| `pyproject.toml`, `requirements.lock`, skeleton | T001 |
| `models.py`, `validation.py`, `docs/ADR/`, `examples/schema/` | T002 |
| `core/prices.py`, `core/ledger.py`, `tests/unit/test_prices.py` | T003 |
| `core/fees.py`, `core/rounding.py`（如拆分）, `tests/unit/test_fees.py` | T004 |
| `core/stops.py`, `tests/unit/test_stops.py` | T005 |
| `io/`, `cli.py`, `__main__.py`, I/O tests | T006 |
| `tests/oracle/`, `tests/golden/` | T007 |
| `app.py`, `ui/components.py`, `.streamlit/config.toml` | T008 |
| `core/sensitivity.py`, `ui/charts.py`, CSV/report export view | T009 |
| `tests/integration/`, `scripts/verify_release.py`, `evidence/` | T010 |
| `review/` / `docs/review/` only; no source edits | T011 |
| README/LICENSE/notices/release manifest/source bundle | T012 |

任务不得修改非本任务所有权文件。若接口确需改变，先由 Muse 记录 ADR，再派发新 FIX 任务；不得在合并时顺手修改他人文件。

## 5. 冻结接口契约

### 5.1 输入 schema

- `frictionledger.trade/v1`
- `frictionledger.batch/v1`

所有金额、价格、数量、费率、bps 在 JSON 中使用十进制字符串。拒绝 JSON number 浮点值作为权威输入。枚举值：
- `side`: `LONG | SHORT`
- `spread_convention`: `QUOTE_WIDTH | PER_FILL_ADVERSE`
- `stop.anchor`: `ENTRY_MID | ENTRY_FILL`

### 5.2 核心 API

```python
calculate_trade(trade: TradeInput) -> TradeLedger
calculate_stop(trade: TradeInput, rule: StopRule) -> StopLedger
compare_spread_conventions(trade: TradeInput) -> ConventionComparison
calculate_batch(trades: list[TradeInput]) -> BatchReport
load_trade_json(path: Path) -> TradeInput
export_report_json(report: BatchReport, path: Path) -> None
export_ledger_csv(report: BatchReport, path: Path) -> None
```

### 5.3 成本守恒

每条交易必须满足：

```text
gross_pnl - net_pnl == total_friction
total_friction == spread_cost + slippage_cost + tick_rounding_cost + entry_fee + exit_fee
```

允许的数值差异：Decimal 主实现对 Decimal Golden 必须精确一致；Fraction Oracle 对转换后的 Decimal 输出允许绝对误差 ≤ `1e-12`，tick rounding 和费用取币种小数位的规则须逐项一致。

## 6. 任务依赖图

```mermaid
flowchart TD
  T001[T001 环境与仓库] --> T002[T002 语义契约]
  T002 --> T003[T003 价格/账本]
  T002 --> T004[T004 佣金/tick]
  T002 --> T005[T005 止损]
  T002 --> T007[T007 Fraction Oracle]
  T003 --> T006[T006 JSON/CLI]
  T004 --> T006
  T005 --> T006
  T003 --> T008[T008 Streamlit UI]
  T004 --> T008
  T005 --> T008
  T006 --> T009[T009 敏感性/图表/导出]
  T007 --> T010[T010 集成验收]
  T008 --> T010
  T009 --> T010
  T010 --> T011[T011 独立审查]
  T011 --> T012[T012 冻结发布]
```

Oracle T007 只能依赖 T002 冻结的书面公式和样本，不得读取 T003/T004/T005 的实现来生成 expected values。

## 7. 阶段退出门槛

### S0：环境与契约（T001–T002）
- Python/OS/浏览器事实已记录。
- 依赖安装和 `python -m pytest -q` 骨架命令成功。
- 两种 spread convention、双边 commission、tick rounding、stop anchor、JSON schema 已冻结。
- P0003 补核结果与证据缺口写入 `docs/DEDUPE_NOTE.md`。
- **未通过 S0，不得开始 T003–T009。**

### S1：数值内核（T003–T005）
- LONG/SHORT、两种 spread convention、双边费用、tick rounding、止损锚点全部实现。
- 每笔账本守恒；无浮点核心路径。
- 8 个 Golden 样本可运行。

### S2：独立验证（T007）
- Fraction Oracle 独立实现。
- 1,000 个固定 seed 案例 parity 100%。
- 至少 8 个 mutation 被杀死；变异覆盖 half/full spread、单边 fee、long/short sign、stop anchor、tick rounding、slippage sign。

### S3：I/O 与 UI（T006、T008–T009）
- CLI 单笔、批量、JSON validate 和 CSV 导出可运行。
- UI 可切换两种 spread convention，显示逐边账本和 stop trigger/fill 分离。
- 10,000 条输入限制和 2 MiB 文件限制有效。

### S4：集成验收（T010）
- 10,000 笔合成交易核心计算 ≤3 秒；记录实际 VM 环境。
- 本地 UI 完整流程无外部请求。
- 至少 5 张真实浏览器截图；E2E/集成日志完整。
- 100 次重复运行规范化报告哈希一致。

### S5：审查与发布（T011–T012）
- 独立审查 0 P0 / 0 P1；P2 登记且不阻断。
- Review Pack 覆盖全部业务源码和关键配置。
- `source.zip`、`RELEASE_MANIFEST.json`、`SHA256SUMS` 与 Git commit 一致。
- 规格四文件、源码、测试日志、截图、依赖与发布包归档后，提交本立项对话终审。

## 8. 原子任务卡

> 所有任务输入均包含：`PROJECT_BOOK.md` 1.0.0、`IMPLEMENTATION_PLAN.md` 1.0.0、当前 base commit、任务接口契约、相关上游交接包。每张卡在新会话执行，不依赖旧会话记忆。

### P050-T001 — 环境探测与工程骨架（2h）

- **目标：** 实测 VM 环境并建立可安装、可测试的 Python 项目骨架。
- **输入：** 四份规格、当前空工作区。
- **输出：** `pyproject.toml`、`requirements.lock`、目录骨架、`evidence/env/T001_ENV.md`。
- **禁止修改：** `src/frictionledger/models.py` 业务字段；任何算法文件；项目书/计划书。
- **验收命令：**
  ```bash
  python --version
  python -m pip --version
  python -m pip install -e ".[dev]"
  python -m pytest -q
  ```
- **预期证据：** 完整环境日志、依赖解析锁、安装日志、退出码、OS/CPU/RAM/磁盘记录。
- **完成定义：** Python 3.12.x 或经 ADR 批准的兼容版本；安装与空测试退出码 0；工作树干净。
- **失败回退：** 不安装新收费工具；记录缺失依赖/环境限制，使用 VM 已有可用版本重试一次；仍失败则停止 S0 并提交 Muse 决策。

### P050-T002 — 数值/数据契约与去重补核（4h）

- **目标：** 将 §6–§7 数学语义转成不可歧义的数据对象、枚举、校验规则和 JSON schema。
- **输入：** T001 环境结果、项目书。
- **输出：** `models.py`、`validation.py`、schema 文件、`docs/ADR/ADR-001-spread-conventions.md`、`docs/DEDUPE_NOTE.md`、8 个 Golden 输入规范。
- **禁止修改：** `core/`、UI、CLI、Oracle 实现。
- **验收命令：**
  ```bash
  python -m pytest tests/unit/test_validation.py -q
  python -m frictionledger validate examples/FL-A.json
  ```
- **预期证据：** schema、枚举/范围测试日志、P0003 补核来源/读取状态、ADR。
- **完成定义：** 不存在含糊 `spread` 参数；`QUOTE_WIDTH` 与 `PER_FILL_ADVERSE` 分别有样例；止损触发价/成交价字段独立。
- **失败回退：** 发现 P0003 核心机制冲突则停止并提交 ADR；语义未定不得让后续 Agent 自行选择。

### P050-T003 — 价格形成与逐边账本（8h）

- **目标：** 实现 LONG/SHORT 方向、spread convention、slippage、fill price、gross/net 账本。
- **输入：** T002 冻结模型与公式。
- **输出：** `core/prices.py`、`core/ledger.py`、`tests/unit/test_prices.py`。
- **禁止修改：** `models.py`、`fees.py`、`stops.py`、UI、Oracle。
- **验收命令：**
  ```bash
  python -m pytest tests/unit/test_prices.py tests/unit/test_ledger.py -q
  ```
- **预期证据：** LONG/SHORT 双向案例、两种 spread convention 对照、gross-cost-net 守恒日志。
- **完成定义：** 价差与滑点分别记账；每笔 `gross-net=total_friction`；无核心 float。
- **失败回退：** 若结果无法满足书面公式，先缩小到单笔 fixture；不得修改公式以迎合代码。

### P050-T004 — 双边佣金与 tick rounding（6h）

- **目标：** 独立实现 Entry/Exit commission schedule、最低费用和 adverse tick rounding。
- **输入：** T002 CommissionSchedule 与 rounding 契约。
- **输出：** `core/fees.py`、`core/rounding.py`（可独立文件）、`tests/unit/test_fees.py`、`tests/unit/test_rounding.py`。
- **禁止修改：** `models.py`、`prices.py`、`ledger.py`、`stops.py`、UI。
- **验收命令：**
  ```bash
  python -m pytest tests/unit/test_fees.py tests/unit/test_rounding.py -q
  ```
- **预期证据：** 每边 fixed/per-unit/notional/minimum 组合测试；BUY ceiling / SELL floor 测试。
- **完成定义：** Entry/Exit 各算一次佣金；每边最低费独立；tick rounding cost 不隐藏在 spread/slippage。
- **失败回退：** 佣金规则不支持的输入返回 `INVALID_INPUT`，不静默降级。

### P050-T005 — 止损锚点与净盈亏（6h）

- **目标：** 实现 `ENTRY_MID`、`ENTRY_FILL` 两种 stop anchor 和触发时净盈亏。
- **输入：** T002 StopRule；T003/T004 已验收接口。
- **输出：** `core/stops.py`、`tests/unit/test_stops.py`。
- **禁止修改：** 价格/费用主模块、模型 schema、UI。
- **验收命令：**
  ```bash
  python -m pytest tests/unit/test_stops.py -q
  ```
- **预期证据：** LONG/SHORT、两种 anchor、成本变化前后 trigger 变化/不变的对照日志。
- **完成定义：** `stop_trigger_mid` 与 `exit_fill_price` 独立；trigger 计算不使用平仓费用；net P&L 使用完整 Entry/Exit 成本。
- **失败回退：** 若 stop 参考价与成交价无法清晰区分，停止 UI 接入，先提交契约修订。

### P050-T006 — JSON/CSV 与 CLI（6h）

- **目标：** 实现 schema 校验、单笔/批量 JSON、CSV ledger export 与 CLI。
- **输入：** T002–T005 的稳定 API。
- **输出：** `io/json_io.py`、`io/csv_export.py`、`cli.py`、`__main__.py`、I/O tests。
- **禁止修改：** 核心算法、UI、Oracle。
- **验收命令：**
  ```bash
  python -m frictionledger validate examples/FL-A.json
  python -m frictionledger calculate examples/FL-A.json --out build/FL-A.report.json
  python -m frictionledger batch examples/batch-100.json --csv build/ledger.csv --json build/report.json
  python -m pytest tests/unit/test_io.py tests/unit/test_cli.py -q
  ```
- **预期证据：** 命令 stdout/stderr、退出码、生成 JSON/CSV、schema validation 日志。
- **完成定义：** 无效输入非零退出；批量最多 10,000 笔；输出 schema 版本正确。
- **失败回退：** 若批量功能影响单笔正确性，先保证单笔接口并把批量限额降为更小值，需 ADR 批准。

### P050-T007 — 独立 Fraction Oracle（8h）

- **目标：** 独立实现有理数参考计算，生成 expected values 与固定 Golden fixtures。
- **输入：** 仅 T002 书面契约、项目书样例；不得读取主实现结果。
- **输出：** `tests/oracle/fraction_oracle.py`、`tests/golden/`、`tests/oracle/test_parity.py`。
- **禁止修改：** `src/frictionledger/core/`、UI、CLI、项目书公式。
- **验收命令：**
  ```bash
  python -m pytest tests/oracle -q
  python scripts/run_parity.py --seed 20261129 --cases 1000
  ```
- **预期证据：** Oracle 独立说明、8+ Golden expected、1,000 案例 parity 报告、seed 与 hash。
- **完成定义：** Oracle 不 import 主实现的计算函数；所有固定样本与随机样本 parity 100%。
- **失败回退：** 若发现规范本身不闭合，提交差异表给 Muse；不修改 expected 值掩盖主实现缺陷。

### P050-T008 — Streamlit 主界面（10h）

- **目标：** 完成输入、KPI、逐边账本、止损说明和离线体验。
- **输入：** T003–T006 稳定公开 API 与 UI 草图。
- **输出：** `app.py`、`ui/components.py`、`.streamlit/config.toml`、UI tests。
- **禁止修改：** core、models、Oracle、CLI。
- **验收命令：**
  ```bash
  streamlit run app.py --server.address 127.0.0.1 --server.headless true
  python -m pytest tests/unit/test_ui_helpers.py -q
  ```
- **预期证据：** 页面截图、输入状态、错误态、两种 convention 切换、stop anchor 对照。
- **完成定义：** UI 不复制核心公式；所有结果显示 convention 标签；trigger/fill 不混称。
- **失败回退：** 先保留单页完整流程，暂缓动画和装饰，不删核心账本字段。

### P050-T009 — 情景敏感性、图表与导出视图（5h）

- **目标：** 完成成本网格、瀑布图、敏感性热图与下载按钮。
- **输入：** T006/T008 的稳定输出模型。
- **输出：** `core/sensitivity.py`、`ui/charts.py`、导出视图与 tests。
- **禁止修改：** `app.py` 主布局、core 价格/费用/止损公式、Oracle。
- **验收命令：**
  ```bash
  python -m pytest tests/unit/test_sensitivity.py tests/unit/test_charts.py -q
  ```
- **预期证据：** 固定矩阵输出、图表截图、JSON/CSV 文件样本。
- **完成定义：** 每个图都标注 spread convention；情景结果可由核心 API 重算。
- **失败回退：** 优先保留 3×3 固定情景表和可下载账本，复杂图形降级为原生图表。

### P050-T010 — 集成、离线与性能验收（5h）

- **目标：** 在真实 VM 跑通 CLI/UI/批量/导出/离线和性能门槛。
- **输入：** T003–T009 已合并版本。
- **输出：** `tests/integration/`、`scripts/verify_release.py`、`evidence/tests/`、`evidence/offline/`、`evidence/performance/`、`evidence/screenshots/`。
- **禁止修改：** 核心实现；发现缺陷只开 FIX 任务。
- **验收命令：**
  ```bash
  python -m pytest -q
  python scripts/run_parity.py --seed 20261129 --cases 1000
  python scripts/verify_release.py
  ```
- **预期证据：** 完整日志、退出码、环境信息、网络探针、10k 性能报告、至少 5 张截图、100 次 hash-stability 结果。
- **完成定义：** 需求映射 FR01–FR12 全部有自动化证据；无外部网络请求；所有阻断项关闭。
- **失败回退：** 任何 P0/P1 失败均停止冻结；分配 `P050-FIX-...` 新任务，不在验收任务里直接修源码。

### P050-T011 — 独立代码审查（3h）

- **目标：** 使用不同模型/独立会话，对冻结候选源码、配置、测试与接口做审查。
- **输入：** `REVIEW_INDEX.md`、`REVIEW_PACK_XX.md`、commit、Manifest、Golden/Oracle 证据。
- **输出：** `REVIEW_REPORT.md`、逐项 finding、覆盖率表。
- **禁止修改：** 所有源代码与测试；审查者只能报告问题。
- **验收命令：**
  ```bash
  python scripts/verify_review_coverage.py
  ```
- **预期证据：** 应审文件数、已读文件数、遗漏文件、P0/P1/P2、可复现步骤。
- **完成定义：** 100% 核心代码与关键配置被覆盖；P0/P1 = 0。
- **失败回退：** P0/P1 分别生成独立 FIX 任务；修复后必须重新运行受影响测试和审查，不覆盖历史报告。

### P050-T012 — 文档、打包与冻结（5h）

- **目标：** 生成最终 README、MIT/第三方声明、源包、发布清单和证据归档。
- **输入：** T010 测试通过、T011 独立审查通过的唯一 commit。
- **输出：** `source.zip`、`RELEASE_MANIFEST.json`、`SHA256SUMS`、`TEST_REPORT.md`、`REVIEW_INDEX.md`、`REVIEW_PACK_XX.md`、Drive 归档。
- **禁止修改：** 核心算法；如需改源码必须返回 FIX 流程。
- **验收命令：**
  ```bash
  python scripts/verify_release.py
  python -m pytest -q
  git status --short
  git rev-parse HEAD
  sha256sum release/source.zip
  ```
- **预期证据：** ZIP 哈希、文件数、Manifest 行数、Git commit、完整测试日志、Drive 上传回读。
- **完成定义：** ZIP 与 commit/Manifest 逐文件一致；工作树干净；Drive 文件列表与下载回哈希一致。
- **失败回退：** 归档失败不发布、不通知完成；修复归档流程后重新生成清单和哈希。

## 9. 自动化测试与独立验证策略

### 9.1 Golden fixtures（至少 8 个）

- FL-A：平盘 LONG + `QUOTE_WIDTH`。
- FL-B：平盘 SHORT + `QUOTE_WIDTH`。
- FL-C：LONG + `PER_FILL_ADVERSE`，证明每边完整计入。
- FL-D：Entry/Exit 不同费率与最低佣金。
- FL-E：tick size + BUY ceiling / SELL floor。
- FL-F：`ENTRY_MID` stop anchor。
- FL-G：`ENTRY_FILL` stop anchor。
- FL-H：成本参数边界/拒绝输入。

### 9.2 生成式与性质测试

固定 seed `20261129`，至少 1,000 组交易：
- LONG/SHORT 对称。
- quote width 每边半份；per-fill 每边完整计入。
- 费用各自只在对应 leg 计入一次。
- 成本分项非负。
- `gross_pnl - net_pnl == total_friction`。
- `ENTRY_MID` trigger 不随 entry fill 成本变化。
- `ENTRY_FILL` trigger 随 entry fill 变化。
- 相同输入 100 次输出规范化 hash 相同。

### 9.3 Mutation 清单

至少植入并检出以下 8 类变异：
1. 将 `QUOTE_WIDTH` 的除以 2 删除。
2. 将 `PER_FILL_ADVERSE` 错误地除以 2。
3. 只对 Entry 计入 spread。
4. 只在 Exit 计入 commission。
5. SHORT 的 entry/exit side sign 反转。
6. `ENTRY_FILL` stop 错用 `ENTRY_MID`。
7. slippage 方向对用户有利。
8. BUY 向下 / SELL 向上 tick rounding。

每个 mutant 至少被一个 Golden、性质测试或 Oracle parity 测试杀死。

## 10. 集成顺序与命令合同

合并顺序：
1. T001 工程骨架；
2. T002 模型/校验/ADR；
3. T003、T004、T005 分别验收后合并；
4. T007 独立 Oracle 只读对照，不能修改主实现；
5. T006 CLI/I-O；
6. T008 UI；
7. T009 情景/图表；
8. T010 集成；
9. T011 审查；
10. FIX tasks（如有）；
11. T012 冻结。

统一门禁：

```bash
python -m compileall -q src
python -m pytest -q
python scripts/run_parity.py --seed 20261129 --cases 1000
python scripts/verify_release.py
```

UI 本地运行：

```bash
streamlit run app.py --server.address 127.0.0.1 --server.headless true
```

任何门禁非零退出都不得合并。不得用旧日志或其他 commit 的测试结果代替当前候选版本结果。

## 11. 模型工种与协作边界

Muse 仅从其**已经测试可用的免费模型平台清单**分配角色，不在本计划中虚构模型名称、额度或账号。

| 工种 | 负责任务 | 要求 |
|---|---|---|
| Python 架构/契约 | T001–T002 | 将规格转成模型与输入校验，不擅自改语义 |
| Decimal 核心实现 | T003–T005 | 与 Oracle 构建者分离 |
| 独立数学 Oracle | T007 | 不读主实现 expected；使用 Fraction |
| CLI/I-O | T006 | 只调用冻结核心 API |
| UI/可视化 | T008–T009 | 不复制算法 |
| 集成/QA | T010 | 不修改源码，只运行门禁并归档 |
| 独立审查 | T011 | 与核心构建者不同模型/独立会话 |
| 文档/发布 | T012 | 只在测试与审查 PASS 后冻结 |

每张任务卡均使用新会话；修复任务也必须新会话。Muse 不直接写业务代码、测试脚本或 DOCX 内容；Muse 只派工、运行门禁、核对日志和归档。

## 12. 交接格式与审查包

每个任务必须输出 `HANDOFF.md`，固定字段：

```text
TASK_ID:
BASE_COMMIT:
RESULT_COMMIT:
STATUS: PASS | FAIL | BLOCKED
FILES_CREATED:
FILES_MODIFIED:
FILES_NOT_TOUCHED:
COMMANDS:
EXIT_CODES:
TEST_RESULTS:
EVIDENCE_PATHS:
KNOWN_LIMITATIONS:
SHA256:
NEXT_TASK:
```

- 每条命令都记录完整命令、UTC 时间、退出码和日志路径。
- 交接包只包含本任务新增/修改文件、测试文件、日志、SHA256 与上述 HANDOFF。
- 上游结果以 commit 与文件为准，不依赖旧会话记忆。
- 同一文件不得被并发修改；冲突由集成任务安排，不由 Muse 手写合并代码。

### 12.1 最终审查索引

`REVIEW_INDEX.md` 至少包含：
- Git commit、source.zip SHA-256、文件数与 Manifest SHA。
- 全部源码文件路径、字节数、SHA-256、负责任务。
- 关键配置、依赖锁、schema、Golden、Oracle 文件列表。
- 每个 `REVIEW_PACK_XX.md` 覆盖的精确路径与哈希。
- 已读/未读状态；不能因文件名出现在目录中就算已读。
- 与 ZIP/commit 的逐文件对应关系。

## 13. 风险分级与停止条件

| 级别 | 示例 | 动作 |
|---|---|---|
| P0 | 双边成本重复/漏算；LONG/SHORT 方向反转；净盈亏守恒失败；把 stop trigger 当 fill | 立即停止集成，必须修复 |
| P1 | 某种 spread convention 语义错；佣金最低费/币种取整错；JSON/CLI 丢失字段；离线运行产生外部请求 | 修复后重跑相关全量门禁 |
| P2 | 图表标签、布局、低影响格式差异；非核心极端输入提示不够友好 | 登记，不无限延期 |
| P3 | 文档小 typo、非阻断可访问性细节 | 登记并按剩余工时处理 |

**立即 STOP 条件：**
- P0003 原始资料显示与 P050 核心机制重叠。
- 施工必须引入收费 API、GPU、LLM 运行时或真人参与才能实现核心需求。
- 68 小时内无法保证两种 spread convention、双边费用和 stop trigger/fill 分离。
- Fraction Oracle 与主实现持续不一致，且差异无法由冻结公式解释。

## 14. 第一周动手步骤（40h）

| 日程 | 任务 | 具体动作 | 当日交付 |
|---|---|---|---|
| Day 1（6h） | T001 + T002 启动 | 实测 OS/Python/CPU/RAM/浏览器；建 Git repo/venv；解析并锁依赖；读取可得 P0003 原件；建立模型字段清单 | `T001_ENV.md`、骨架、去重补核记录 |
| Day 2（8h） | T002 + T003 | 冻结 `QUOTE_WIDTH` / `PER_FILL_ADVERSE`、side sign、commission、stop anchor；写 8 个输入样本；开始价格核心 | ADR-001、models/schema、FL-A/FL-B |
| Day 3（8h） | T003 | 完成 LONG/SHORT fill、spread/slippage 分项、gross/net 守恒 | `prices.py`、`ledger.py`、单元测试 |
| Day 4（8h） | T004 + T007 | 双边佣金/tick rounding；独立会话建立 Fraction Oracle 和 Golden expected | `fees.py`、`rounding.py`、Oracle 初版 |
| Day 5（10h） | T005 + T006 | 完成 stop anchor/trigger/fill；JSON validate、单笔 calculate、batch CLI | `stops.py`、CLI、FL-D/FL-F/FL-G |

Day 1–5 预计 40 小时。每项任务独立新会话；若 T002 语义契约未冻结，不允许开始并行写核心模块。

## 15. 第二周步骤（28h）

| 日程 | 任务 | 预算 | 当日交付 |
|---|---|---:|---|
| Day 6 | T007 完成 Oracle parity 与 mutation | 4h | 1,000 parity、Golden、mutation 结果 |
| Day 7 | T008 Streamlit UI | 8h | 输入、KPI、双边账本、stop 面板 |
| Day 8 | T008/T009 | 7h | convention 切换、waterfall、sensitivity、JSON/CSV 下载 |
| Day 9 | T010 集成与性能/离线 | 5h | pytest、E2E、网络探针、截图、10k benchmark |
| Day 10 | T011/T012 | 4h | 独立审查、修复派工或冻结、发布清单 |

以上日程是 68h 的压缩排布；若审查发现 P0/P1，优先用原任务缓冲与剩余工时修复，不得压缩必要验证或把 FAIL 改写为 PASS。

## 16. 最终交付结构与发布清单

```text
release/
├── source.zip
├── RELEASE_MANIFEST.json
├── SHA256SUMS
├── TEST_REPORT.md
├── PERFORMANCE_REPORT.md
├── OFFLINE_REPORT.md
├── REVIEW_INDEX.md
├── REVIEW_PACK_01.md
├── REVIEW_PACK_02.md
├── screenshots/
│   ├── 01-overview.png
│   ├── 02-spread-conventions.png
│   ├── 03-trade-ledger.png
│   ├── 04-stop-loss.png
│   └── 05-sensitivity.png
└── logs/
    ├── pytest.log
    ├── parity.log
    ├── verify_release.log
    ├── offline_probe.log
    └── benchmark.log
```

### 16.1 冻结前核对

- [ ] 四份规格文件版本一致、已归档、可打开。
- [ ] P0003 补核状态如实记录；无未解释的核心机制碰撞。
- [ ] `QUOTE_WIDTH` 与 `PER_FILL_ADVERSE` 两种口径均有 Golden/Oracle。
- [ ] LONG/SHORT、双边 commission、tick rounding、stop anchor 均覆盖。
- [ ] 1,000 组 parity 100%；8 个 mutation 全检出。
- [ ] 10,000 笔性能结果与 VM 环境记录齐全。
- [ ] 本地 UI 零外部请求；无 LLM/GPU/收费 API。
- [ ] 至少 5 张真实 UI 截图。
- [ ] pytest、CLI、release verifier 全部退出码 0。
- [ ] 源码审查覆盖率 100%；P0/P1 清零。
- [ ] source.zip / Manifest / SHA256SUMS / Git commit 逐文件一致。
- [ ] README、MIT LICENSE、第三方许可证、依赖锁、运行命令齐全。
- [ ] Drive 文件夹、审查包、日志、发布包可回读。
- [ ] 提交本立项对话独立终审；终审 `FINAL_VERDICT: PASS` 前不宣布产品完成。

## 17. 参考资料

- backtesting.py Issue #1335 — https://github.com/kernc/backtesting.py/issues/1335
- backtesting.py PR #1407 — https://github.com/kernc/backtesting.py/pull/1407
- backtesting.py PR #1375 — https://github.com/kernc/backtesting.py/pull/1375
- backtesting.py API — https://kernc.github.io/backtesting.py/doc/backtesting/backtesting.html
- NautilusTrader Behavioral Models — https://nautilustrader.io/docs/latest/concepts/behavioral_models/
- NautilusTrader Fill Models — https://nautechsystems.github.io/nautilus_docs/latest/concepts/backtesting/fill-models/
- Roll (1984) — https://doi.org/10.1111/j.1540-6261.1984.tb03897.x
- Huang & Stoll (1997) — https://doi.org/10.1093/rfs/10.4.995
- Almgren & Chriss (2001) — https://doi.org/10.21314/JOR.2001.041
- Python Decimal — https://docs.python.org/3/library/decimal.html
- Streamlit config — https://docs.streamlit.io/develop/api-reference/configuration/config.toml
- Streamlit Plotly chart — https://docs.streamlit.io/develop/api-reference/charts/st.plotly_chart
- pytest parametrization — https://docs.pytest.org/en/stable/how-to/parametrize.html
