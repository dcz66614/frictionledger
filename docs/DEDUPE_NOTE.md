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
