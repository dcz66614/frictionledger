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
