# P050-T011 独立审查报告 — FrictionLedger

- 审查对象：base commit `93b4fb2`（T010 已验收，374 测试绿，本轮复跑确认 374 passed）
- 审查方式：Codex `gpt-6.3-astra` 独立会话（`~/workspace/bin/codex-0.177.3 exec --model gpt-6.3-astra --skip-git-repo-check -`，提示词 stdin 管道）+ T011 审查 agent 对每条 finding 独立复现与定级校准
- Codex 尝试记录：第 1 次即成功（exit 0，约 231 秒），未被 flag 拦截，无重试。原始输出：`evidence/review/codex_t011_raw.txt`；提示词：`evidence/review/codex_t011_prompt.txt`
- 审查者未修改任何源代码与测试（`git status` 仅新增审查包、审查脚本与本报告）

## 结论

**T011 完成定义未满足：P0=4、P1=4。候选冻结 HOLD，须走 FIX 闭环后复审。**

| 级别 | 数量 | 编号 |
|---|---:|---|
| P0 | 4 | F01 F02 F03 F04 |
| P1 | 4 | F05 F06 F10 F12 |
| P2 | 4 | F07 F08 F09 F11 |
| P3 | 2 | F13 F14 |

Codex 原始定级 P0=4/P1=2/P2=5/P3=0。本报告校准两处：F10 由 P2 升 P1（门禁覆盖不足实际掩盖了 F01 类缺陷）；新增审查 agent 自查发现 F12（P1）、F13/F14（P3）。F01–F04 同源：核心 Decimal 上下文固定 28 位有效数字，未按输入位数扩展精度。

## 覆盖率表

`python scripts/verify_review_coverage.py` exit 0（2026-12-14 实测）：

| 项 | 值 |
|---|---|
| 应审文件数 | 71 |
| 已入包且全行覆盖 | 71 |
| 覆盖率 | 100.0% |
| 审查包 | 15（`release/REVIEW_PACK_01..15.md`，每包 ≤约 40 KB 源码原文） |
| 已读状态 | 15/15 READ（`evidence/review/read_status.json`） |
| 哈希一致性 | 索引 SHA-256 = 磁盘 SHA-256 = 包内 FILE_SHA256，逐文件核对通过 |

清单明细（路径、字节数、SHA-256、负责任务、关键配置/依赖锁/schema/Golden/Oracle 列表）见 `release/REVIEW_INDEX.md`。Codex 声明处理全部 15 包并逐包核对源码范围与哈希；审查 agent 另对核心文件（prices/fees/rounding/validation/json_io/app/parity）逐行阅读并运行行为探针（`evidence/review/probes/`）。

## Findings（逐项，含独立复现证据）

### F01 [P0] Decimal 精度破坏守恒恒等式，且报告无条件宣称守恒成立

- 锚点：BOOK §6.5（`gross_pnl - net_pnl == total_friction` 核心守恒断言）、PLAN §5.3、V03
- 位置：`src/frictionledger/core/prices.py:43-48`（上下文仅保证 28 位）、`core/ledger.py:149-165,262-264`
- 复现（审查 agent 实测，FL-A 改 quantity/multiplier=`1.23456789`、entry mid=`123.45678901`、entry spread=`1.23456789`）：

  ```text
  gross-net = 0.50432278599079014781334798
  friction  = 0.5043227859907901478133479778
  exact equality: False
  batch validation_summary: "... per-trade conservation gross_pnl - net_pnl == total_friction holds (§6.5)"
  ```

- 影响：合法十进制输入违反冻结的会计恒等式，报告还错误地认证其成立。本产品的核心卖点即精确账本，此为阻断项。

### F02 [P0] raw_fill 先被 28 位上下文舍入，tick 选择错一整格

- 锚点：BOOK §6.2/§6.3、V07
- 位置：`core/prices.py:76-78,124-140`、`core/rounding.py:40-53`
- 复现：entry mid=`100.00000000000000000000000001`（29 位有效数字）、spread/slippage=0、tick=`0.01` → 主实现 entry fill=`100.00`、rounding_cost=`0E-25`；精确值应为 fill `100.01`、成本约 `0.1`（q=10）。整数比 tick 算法本身精确，但输入的 raw_fill 已被上下文舍入到 tick 上。
- 影响：账本少计一整 tick/单位的执行成本。

### F03 [P0] 佣金中间舍入把费用推过 HALF_UP 边界，错一分

- 锚点：BOOK §6.4、PLAN §5.3
- 位置：`core/fees.py:62-67,91-93`
- 复现：entry `fixed_per_order=0.0049999999999999999999999999999`、notional_rate=0、currency_decimals=2 → 主实现 fee=`0.01`；精确值 0.004999…9 < 0.005，应为 `0.00`（Fraction Oracle 返回 0.00；对照组恰 0.005 正确返回 0.01）。
- 影响：合法费用被多收一个币种最小单位。

### F04 [P0] 合法大额佣金触发未处理 `decimal.InvalidOperation`，CLI 崩溃

- 锚点：BOOK §6.4、§7.2、V13
- 位置：`core/fees.py:49-51`（quantize 未按金额位数扩精度）、`cli.py:115-127`
- 复现：审查 agent 实测 FL-A 两边 mid=`1e60` → `calculate_fee` 抛 `InvalidOperation`；CLI `calculate` 以原始 traceback 退出（exit 1，无 INVALID_INPUT 结构化错误、无输出文件）。Codex 以 `fixed_per_order=1e26` 同样复现。
- 影响：schema 合法的有限十进制输入使计算崩溃，既无报告也无结构化输入错误。

### F05 [P1] `validate` 放行最终成交价为零的交易；UI 计算未捕获该错误

- 锚点：BOOK §6.2（"输入验证必须保证最终成交价为正"）、§7.3、V07、V13
- 位置：`validation.py:210-233`（只查 adverse rate，不评估 tick 后成交价）、`cli.py:35-43`、`app.py:276`（`calculate_trade` 在输入错误处理之外）
- 复现：FL-A `tick_size=101` → CLI `validate` 输出 `OK FL-A` exit 0；`calculate` 抛 `INVALID_INPUT: exit: tick rounding would drive the fill price non-positive (§6.2)`。
- 影响：用户拿到"验证通过"却无法计算；UI 会以未捕获异常中断。

### F06 [P1] UI 无条件计算两个 stop anchor，未选 anchor 的失败中断合法计算

- 锚点：BOOK §5.2、§6.6、V06、V11
- 位置：`app.py:357-365`（字典推导无 try 保护）
- 复现：两边 mid=`1.1`、spread/slippage=0、tick=`1`、stop 0.5、选中 `ENTRY_FILL` → 选中计算成功（anchor=2、trigger=1.0、exit_fill=1、net=-10.02）；UI 额外计算的 `ENTRY_MID` 因 exit fill 舍入为零抛 INVALID_INPUT，整页中断。
- 影响：合法的选中止损结果被不可用的对照计算拖垮。

### F07 [P2] BUY 侧 adverse≥1 被拒，但冻结公式下成交价为正

- 锚点：BOOK §6.2（仅非正成交价须拒）
- 位置：`validation.py:229-234`、`tests/oracle/fraction_oracle.py:239`（Oracle 同假设，parity 无法暴露）
- 复现：entry spread 20（QUOTE_WIDTH→h=10）+ slippage 9990 → adverse 恰为 1，解析拒绝；`raw_fill_price(100, BUY, 1) = 200 > 0`。
- 影响：拒绝满足冻结正价公式的输入；属规格一致性缺口（经济上极端，故 P2）。

### F08 [P2] 核心 `calculate_batch` 绕过 10,000 笔上限

- 锚点：BOOK FR09、§7.2、§9.3
- 位置：`core/ledger.py:243-250`（上限仅在 `io/json_io.py:122-134` 与解析层强制）
- 复现：`core.ledger.calculate_batch([trade]*10001)` → `trade_count=10001`，无错误。
- 影响：程序化调用者按导入路径得到不同强制结果。

### F09 [P2] 运行时解析器接受已发布 schema 之外的值

- 锚点：BOOK §7.2（"所有 Decimal 输入/输出使用十进制字符串"）、V13
- 位置：`validation.py:52-53,180` vs `examples/schema/trade.schema.json:38-46,180-187`
- 复现：FL-A 改 `quantity=10`（JSON 整数）、`stop=null` → 解析+计算成功（friction=4.00）；schema 要求 quantity 为 string、stop 出现时为 object。
- 影响："验证通过"取决于消费者用 schema 还是应用解析器，两者不一致。

### F10 [P1] Golden 精确性与守恒门禁弱于冻结门槛（审查 agent 由 P2 升 P1）

- 锚点：PLAN §5.3（"Decimal 主实现对 Decimal Golden 必须精确一致"）、BOOK V01–V03
- 位置：`tests/oracle/test_parity.py:85-98,184-188`、`tests/oracle/parity_lib.py:51-65,89-90`
- 证据：Golden expected 只与 Oracle 精确比对；主实现 totals（gross/friction/net/friction_bps）走 1e-12 容差，无任何测试断言主实现输出与 Golden 文件值逐字相等。守恒性质测试只跑 200 个生成案例（`test_parity.py:187`），而 V03 要求"所有 Golden + 随机样本"、V02 随机样本为 1,000。F01 的反例正落在这 200 之外——门禁覆盖不足实际掩盖了 F01 类缺陷，故升 P1。
- 影响：现有门禁可放过 Decimal Golden 差异与守恒破坏。

### F11 [P2] 每行输出缺计算版本

- 锚点：BOOK §7.2（"每条输出包含 spread_convention、计算版本和成本分项"）、V13
- 位置：`io/json_io.py:134-136,171-186`、`core/ledger.py:257-265`；报告 schema 禁止额外键，版本被塞进 report 级 `validation_summary`
- 复现：序列化行键为 `trade_id, spread_convention, gross_pnl, total_friction, net_pnl, friction_bps, entry_ledger, exit_ledger`，无版本；核心 batch 的 summary 连版本都没有。
- 影响：抽出的单行丢失冻结契约要求的计算版本；须 schema 与实现协同修正。

### F12 [P1] 无界指数导致输出/内存放大（审查 agent 自查发现，Codex 明确未做资源耗尽探针）

- 锚点：BOOK §6.2/§7.2 数值契约、V13；先例：P049 GPT R1 对同类 Decimal 极端指数放大判 P1
- 位置：`validation.py:35`（`_DECIMAL_RE` 指数位数无界）、`io/json_io.py:60-78`（`decimal_str` 用 `format(value,"f")` 全展开）、`core/rounding.py:40-53`（`as_integer_ratio` 构造巨整数）
- 复现：mid=`1e100000`、零佣金 → 单笔报告 JSON 1,201,030 字节（线性放大）。输入字符串 `1e999999999` 仅 11 字符、远在 2 MiB 文件上限内，`format("f")` 将构造约 1 GB 字符串（未实跑至 OOM，按 1e5 实测线性外推）；tick 路径同理构造 10^9 位整数。验证层对指数/位数无任何上限。
- 影响：schema 合法的小输入可使 CLI/UI 长时间挂起或内存耗尽，而非结构化拒绝。

### F13 [P3] 批量双导出非原子（Codex 观察、未单列 finding，审查 agent 登记）

- 位置：`cli.py` batch 路径（CSV 与 JSON 独立提交）
- 证据：Codex 模拟第二次导出失败时第一份导出已落盘。单文件写是原子的（`atomic_write_text`），双文件之间无事务性。影响限于失败后残留半套输出，P3。

### F14 [P3] rounding_cost 内部出现 `-0.00`（审查 agent 自查）

- 锚点：BOOK §6.3（rounding cost 不得为负）
- 证据：tick 恰落边界时 exit `rounding_cost=-0.00`（数值等于 0，序列化经 `decimal_str` 折叠为 `"0"`）。不违反 §6.3 的数值要求，仅内部表示不规范，P3。

## 已查干净（工具证据，非断言）

1. 双价差语义：FL-A/FL-C、1,000 案例 parity、mutation M1–M3 均确认 QUOTE_WIDTH 半份 / PER_FILL_ADVERSE 全份；UI 文案与公式一致。
2. 双边佣金：每边独立 schedule、每边最低费、HALF_UP 常规边界（2.005→2.01、2.0049→2.00 审查 agent 实测）正确；缺陷仅在精度边界（F03/F04）。
3. Tick rounding：BUY ceiling / SELL floor / 恰落 tick 不变 / tick 大于价格时 SELL 归零被拒（INVALID_INPUT），方向与分离记账正确；缺陷在精度（F02）与验证时机（F05）。
4. 止损 trigger/fill 分离：ENTRY_MID 触发价不随 entry 成本变化、ENTRY_FILL 随之变化，SHORT 触发方向正确（审查 agent 实测四组对照）；UI 缺陷见 F06。
5. Float 泄漏：`src/frictionledger/**` 无 `float()`；JSON float/NaN/Infinity 均被拒（实测）；`ui/charts.py` 四处 float 仅 Plotly 坐标，标签/hover 用精确十进制字符串。
6. Oracle 独立性：`fraction_oracle.py` 只 import `Fraction`；seed 20261129 的 1,000 案例 parity 100%（max abs error ≈3.6e-24）；8 类 mutation 全被杀死（审查 agent 复跑 `run_mutations.py` exit 0）。门禁强度问题见 F10。
7. UI 公式复制：`app.py`/`ui/**` 计算路径全走 core API，无公式重实现；`format_money` 为显示舍入（HALF_UP、prec 50），下载走精确字符串。
8. 离线性：应用代码无网络调用；截图脚本仅探活 127.0.0.1；Streamlit 配置关遥测、绑回环。
9. 输入校验常规项：q/M/mid>0、bps≥0、stop∈[0,0.5]、currency_decimals 0–8、负费率、未知字段、错 schema、重复 JSON 键、批量 10,001（解析层）、非正成交价（adverse≥1 的 SELL 侧）均正确拒绝（审查 agent 实测）。
10. 确定性：100 次 hash 稳定测试通过；10,000 笔核心计算约 0.98 秒（Codex 实测，V09 ≤3 秒）。

## FIX 任务清单（交协调员派工；审查者不改码）

修复后须复跑受影响测试并由 T011 复审（不覆盖本报告，另出复审记录）。

| FIX | 内容 | 关闭 findings | 验收要点 |
|---|---|---|---|
| FIX-T011-1 精度工程 | 核心 Decimal 上下文按输入有效位数动态扩精度（或等价精确策略）：raw_fill、费用中间和、守恒相关求和在足够精度下计算；`round_currency` quantize 前按金额位数扩精度；`validation_summary` 守恒宣称改为实测断言后才可写 | F01 F02 F03 F04 | F01–F04 复现脚本全部转绿；新增回归测试覆盖 29+ 位输入、HALF_UP 边界、1e26/1e60 费用；374+ 测试全绿 |
| FIX-T011-2 数值边界 | 验证层对十进制字符串的指数/总位数设上限（超限 INVALID_INPUT 并写明字段），或等价地保证序列化与 tick 整数比不放大 | F12 | `1e999999999` 类输入被结构化拒绝且秒级返回；1e5 报告大小有界 |
| FIX-T011-3 验证与 UI 错误路径 | `validate`（parse 层）评估 tick 后最终成交价为正；UI `calculate_trade` 与双 anchor 对照计算加错误隔离（未选 anchor 失败只降级该对照行） | F05 F06 | tick=101 时 validate 非零退出；F06 场景 UI 显示选中结果 |
| FIX-T011-4 门禁补强 | 主实现输出与 Golden expected 逐字精确比对；守恒性质覆盖全部 1,000 生成案例 | F10 | 改坏任一 Golden 值 1e-13 即红；守恒在 1,000 案例上断言 |
| FIX-T011-5 契约一致性 | BUY 侧 adverse≥1 按 §6.2 正价公式放行（Oracle 同步）；核心 `calculate_batch` 强制 10,000 上限；解析器与已发布 schema 对齐（JSON 整数、stop=null 的取舍须二选一并同步 schema/文档）；每行输出含计算版本（schema 协同修订） | F07 F08 F09 F11 | 四项各有回归测试；schema 与解析器对同一文档结论一致 |
| 登记（P3，不阻断） | 双导出原子性、-0.00 规范化 | F13 F14 | 随任一 FIX 顺手或单独小修 |

## 复审条件

FIX-T011-1..5 全部合并后，T011 审查 agent 复审：重跑全部复现探针（`evidence/review/probes/`）、全量测试、parity、mutations、覆盖率核查，并对修复 diff 做增量审查；P0/P1=0 后方可进入 T012 冻结。
