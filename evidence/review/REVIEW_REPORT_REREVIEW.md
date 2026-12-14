# P050-T011 复审报告 — FrictionLedger（FIX-T011-1..5 后）

- 复审对象：`a37fc59`（FIX-T011-1 `6df5138`、FIX-T011-2/3/5 `6cb345a`、FIX-T011-4 `a37fc59` 全部合并）
- 复审方式：Codex `gpt-6.3-astra` 增量复审会话（`~/workspace/bin/codex-0.177.3 exec --model gpt-6.3-astra --skip-git-repo-check -`，提示词 stdin 管道，原始输出 `evidence/review/codex_t011_rereview_raw.txt`）+ T011 复审 agent 对每条裁定独立复现、修复 diff 逐行审查与极端边界模糊测试
- Codex 尝试记录：第 1 次即成功（exit 0，约 238 秒），未被 flag 拦截。Codex 原始裁定 P0=3/P1=1/P2=1/P3=1；复审 agent 独立复现了其全部 P0/P1 证据（`evidence/review/rereview/codex_claims_verify.txt`、`cross_scale_sweep.txt`），定级与 Codex 一致，无校准分歧
- 审查者未修改任何源代码与测试（仅重建审查包、新增复审探针与本报告；`evidence/performance/` 基准文件由门禁脚本重写为实测 FAIL 结果）

## 结论

**复审未通过：P0=3、P1=1。候选冻结继续 HOLD，须走第二轮 FIX 闭环后复审。**

| 级别 | 数量 | 编号 |
|---|---:|---|
| P0 | 3 | F01（未关闭）、R01、R02 |
| P1 | 1 | R03 |
| P2 | 1 | F09（残余） |
| P3 | 1 | F13（残余） |

F01–F14 中 11 条关闭（F02 F03 F04 F05 F06 F07 F08 F10 F11 F12 F14）。F01 的修复不完整：定宽精度公式的跨度项只覆盖输入操作数的指数跨度，不覆盖中间乘积的量级，跨尺度求和仍会舍入——表现为两种失败：合法输入触发未捕获 `RuntimeError` 使 CLI 以 traceback 崩溃（F01 本体），以及分项和与报告摩擦静默差 0.01 而 summary 仍宣称"verified exactly"（R01）。另新增 R02（UI 止损百分比转换在环境 28 位精度下丢位，普通价格下金额差 9.99）与 R03（V09 性能门禁实测 FAIL）。

## 覆盖率与门禁重跑

审查包重建（`scripts/build_review_packs.py`）：inventory 73 文件、18 包；`scripts/verify_review_coverage.py` exit 0，覆盖率 100.0%，18/18 READ，索引/磁盘/包内 SHA-256 逐文件一致（`evidence/review/rereview/verify_coverage_final.log`）。Codex 处理全部 18 包并核对哈希与行范围（0 不一致）；复审 agent 另逐行审查了修复 diff 的核心文件（prices/fees/ledger/rounding/validation/json_io/sensitivity/parity_lib/fraction_oracle/ui/components/app）。

| 门禁 | 结果 | 证据 |
|---|---|---|
| pytest -q | 444 passed，exit 0 | `rereview/pytest.log` |
| parity 1000（seed 20261129） | 1007/1007，golden_exact 7/7，max_abs_error ≈2.23e-63，exit 0 | `rereview/parity.log` |
| mutations | 8/8 KILLED，exit 0 | `rereview/mutations.log` |
| verify_release.py | 12/12 PASS，exit 0 | `rereview/verify_release.log` |
| offline_probe.py | PASS（静态扫描 + netns + Streamlit 审计），exit 0 | `rereview/offline_probe.log` |
| benchmark_10k.py（V09 ≤3s） | **FAIL ×2**：中位 5.22s、3.13s（exit 1）；Codex 独立测 3.61s | `rereview/benchmark_10k*.log`，见 R03 |

## 探针重跑（F01–F14）

复审探针 `evidence/review/rereview/rereview_probes.py`：40 项检查全 PASS（F01–F14 关闭项的原复现输入 + 8 项增量对抗检查，`rereview_probes_out.txt`）。原探针逐字重跑：

- `verify_findings.py`：F01 exact equality True、F02 fill 100.01、F03 fee 0.00、F05 parse 即拒、F06 选中 anchor 正常、F07 parse OK fill 200；F08 段以 `InvalidInputError: batch exceeds the 10000-trade limit` 终止——探针按修复前行为写就，异常即修复生效证据（期望变更理由：F08 的正确行为就是拒绝）；F09/F11 段由复审探针覆盖（均 PASS）。
- `probes3.py`：exit 0；其中 `prec40_move conservation_ok=False` 是探针自身的环境上下文减法假象（与 FIX-T011-1 修正过的 F01 测量问题同类）——Fraction 精确核对为 True，spread+slippage 与公式 Fraction 精确相等（差 0）。
- `probes2.py`：`huge_exp_1e5` 现按 F12 在解析期拒绝（预期行为变化）；其余失败为探针既有属性名缺陷（`r.entry`/`r.stop`，修复前即存在，与产品无关），对应行为由复审探针与 probes3 覆盖。
- 极端边界模糊测试（复审 agent 新增，`rereview/fuzz_oracle.txt`）：600 例全边界随机输入（50 位系数、adjusted ±100、tick 极端、stop 边界），257 例计算成功且与 Fraction Oracle 逐字段精确一致、守恒精确、无 parse/calculate 分歧；但该模糊未覆盖"巨大乘积量级 + 微小固定费"的跨尺度组合——正是 F01/R01 的触发形状（见下）。

## 逐条裁定

### F01 [P0] OPEN — 精度修复不完整，跨尺度求和仍舍入

- 锚点：BOOK §6.5、§7.2、V03/V13
- 位置：`core/prices.py:47-70`（`required_precision` = Σ系数位数 + 输入指数跨度 + 30）、`core/ledger.py:176-185`（守恒断言抛 `RuntimeError`）、`cli.py:137-145`（只捕获 DecimalException，RuntimeError 穿透）
- 独立复现（复审 agent 实测，Codex 首报）：FL-A 改 quantity/multiplier=`1e40`、entry mid=`1e40`、exit mid=`2e40`、spread/slippage=0、entry fixed=`0.01` → parse OK（定宽精度 90），`calculate_trade` 抛 `RuntimeError: internal error: conservation gross_pnl - net_pnl == total_friction violated`；CLI `calculate` 以原始 traceback 退出 exit 1（精确期望：gross=`1e120`、friction=`0.01`、net 精确相减需 123 位系数，90 位精度必然舍入）。
- 根因：`net = gross − friction` 的系数位数由中间乘积量级（q·M·Δmid 的 top = 三个输入 top 之和）与最小分项指数之差决定，而公式的跨度项只取单个输入的指数跨度。原 F01 复现输入已转绿，但同类输入在更大尺度上仍失败。修复方向：精度须按中间量指数范围定宽（乘积 top 之和、求和跨度），且守恒断言须同时覆盖分项对账（见 R01）；断言触发路径不得以 traceback 形式到达用户。

### F02 [P0] CLOSED

entry mid=`100.00000000000000000000000001`、tick=`0.01` → fill=`100.01`、rounding_cost=`0.09999999999999999999999990`（Fraction 精确期望一致）。`core/prices.py:188-208` 定宽形成 raw_fill，`core/rounding.py:42-58` 整数比取整精确；tick 恰落边界、SELL 下取整、1e60 量级 tick 回归测试全过。

### F03 [P0] CLOSED

`fixed_per_order=0.0049999999999999999999999999999` → fee=`0.00`；对照组恰 `0.005` → `0.01`。`core/fees.py` raw_fee 定宽精确计算、最终一次 HALF_UP quantize；乘积型边界回归全过。

### F04 [P0] CLOSED

两边 mid=`1e60` 计算成功（friction=`4e58`，Fraction 守恒精确）；`fixed_per_order=1e26` → fee=`100000000000000000000000000.50`（entry 含 FL-A 其他分项时）/纯固定费时 `1e26` 精确；CLI 1e60 exit 0 无 traceback。`quantize_precision` 按金额整数宽定宽，`round_currency` 为唯一 quantize 入口，CLI 对 DecimalException 结构化 exit 2。（注：CLI traceback 在 F01 的 RuntimeError 路径上复现，属 F01 未关闭的表现，不改变 F04 本体关闭——InvalidOperation 已结构化处理。）

### F05 [P1] CLOSED

tick=`101` 时 parse 即抛 `INVALID_INPUT: exit: tick rounding would drive the fill price non-positive (§6.2)`，CLI validate/calculate 均 exit 2。`validation._check_final_fill_positive` 以 Fraction 精确评估两腿 + 选中 stop 腿；复审 agent 42 组合矩阵（tick×stop×mid）parse 接受⇒calculate 成功无分歧；UI `calculate_trade` 已包错误隔离（`app.py:274-280`）。

### F06 [P1] CLOSED

两边 mid=`1.1`、tick=`1`、stop 0.5 选中 ENTRY_FILL：选中结果 anchor=`2`、trigger=`1.0`、exit_fill=`1`、net=`-10.02` 正常显示；ENTRY_MID 对照列降级为「对照不可用」+ warning（`ui/components.stop_anchor_results`，复审探针实测 helper 返回选中 StopLedger 且不抛错）。

### F07 [P2] CLOSED

entry spread 20（QUOTE_WIDTH）+ slippage 9990（a=1）→ parse OK、fill=`200`；a=2 → `300`；SELL a=1 与 SHORT entry a=1 仍拒绝。主实现与 Oracle 均按形成价判定（`fraction_oracle.py` 仍只 import Fraction，独立性保持，8 类 mutation 全 KILLED）。

### F08 [P2] CLOSED

核心 `calculate_batch([trade]*10001)` 抛 `INVALID_INPUT: trades: batch exceeds the 10000-trade limit (§7.2)`；恰 10,000 笔正常（复审探针实测 count=10000）。

### F09 [P2] OPEN（残余，词法层）

原复现已关闭：JSON 整数 quantity 与 `stop: null` 均被解析器拒绝，与 schema 一致。但解析器与已发布 schema 在词法层仍有分歧（Codex 首报，复审 agent 以 schema pattern 逐项核对）：

| quantity 字符串 | 解析器 | schema pattern |
|---|---|---|
| `"10"` | Accept | Accept |
| `" 10 "` | **Accept**（`strip()` 后解析） | Reject |
| `"1e0001"` | **Accept**（指数前导零被剥后按位数放行） | Reject（指数 `[0-9]{1,3}`） |
| `"+10"` | Reject | Reject |

- 位置：`validation.py:124-146`（`text.strip()` 与指数位数检查前 `lstrip("0")`）vs `examples/schema/trade.schema.json:40-45`
- 影响：同一文档在 schema 校验器与应用解析器下结论仍可不同，F09 的验收标准（"schema 与解析器对同一文档结论一致"）未完全达成。修复方向二选一并同步：解析器拒绝首尾空白与超 3 位指数写法，或放宽 schema pattern；须加一致性回归测试。

### F10 [P1] CLOSED

主实现 vs Golden expected 逐键零容差精确断言（`parity_lib.compare_main_to_expected`）；守恒性质覆盖全部 1,000 生成案例 + 7 Golden；复审探针实测改坏 FL-A 任一期望值 1e-13 即被检出。FL-E `friction_bps="440000/10003"` 的处理忠实于 PLAN §5.3：终止小数零容差，非终止分数要求主 Decimal 为该分数在自身精度下的正确舍入且差 ≤1e-12（改坏 1e-13 仍检出，有回归测试）；Golden expected 未作迁就性修改。parity 报告 `golden_exact_match_cases=7/7`、`exact_match_cases=6`（口径不同，并列如实）。

### F11 [P2] CLOSED

报告行键含 `calculation_version=frictionledger.calc/v1`（复审探针实测行键序与值）；report schema required+const 同步修订；`parse_report` 缺失/不符版本拒绝；ledger CSV 与 sensitivity CSV 末列带版本；核心 batch summary 带版本。FL-A..D 与 batch-100 往返相等。

### F12 [P1] CLOSED

`1e999999999`、`1e100000`、`1e101`、51 位有效数字、`0E-999999999` 均在解析期结构化拒绝且秒级返回（实测 0.000s）；`1e100` 放行、报告 2,296 字节有界；`1e100` 报告往返相等。边界：有效位数 ≤50、|adjusted| ≤100、exponent ≥−150，程序化构造 TradeInput 同受复查；序列化 10,000 字符守卫在构造巨串前触发；输出回读走展开长度界（friction_bps 合法超 50 位不误伤）。schema 三份指数 pattern 同步收紧。

### F13 [P3] OPEN（残余，rename 阶段）

准备阶段已原子化：`atomic_write_many` 全部输出先写临时文件+fsync+预检（目标非目录、无重复目标），任一准备失败则所有目标不动、临时文件清理（复审探针实测：json 目标为目录时 csv 不落盘）。残余：rename 阶段仍是逐个 `os.replace` 序列，预检后若第二个 replace 失败（竞态窗口，如目标在预检后被换成目录），第一份已替换、第二份未替换，留下混合代次输出对（Codex 以 mock 注入第二 replace 失败复现，FIX handoff 亦自陈此残余）。原 F13 的主场景（第二次导出失败残留第一份）已关闭；完全事务性双文件替换需日志/备份机制，维持 P3 登记。

### F14 [P3] CLOSED

tick 恰落边界时 exit `rounding_cost=Decimal('0')`、`is_signed()=False`（复审探针实测）；`core/prices.py` 与 `core/rounding.py` 均折叠负零。

## 新增 Findings

### R01 [P0] 跨尺度分项在摩擦求和中静默丢失，summary 仍宣称守恒已验证

- 锚点：BOOK §6.3–§6.5、V03
- 位置：`core/prices.py:47-70`（同 F01 根因）、`core/ledger.py:161-186`（断言只查 gross−net==friction，不查分项和==friction）、`core/ledger.py:292-314`（summary "verified exactly"）
- 独立复现（复审 agent 实测，Codex 首报）：FL-A 改 quantity/multiplier=`1e40`、两边 mid=`1e40`、保留 spread/slippage、notional_rate=0、entry fixed=`0.01` → entry commission=`0.01`（分项正确），但 total_friction=`3E+117`，分项 Fraction 和 = `3×10^117 + 0.01`，差恰 `1/100`；gross−net==friction 成立（net 由已舍入的 friction 导出，断言无法发现），batch summary 仍写 "verified exactly"。跨尺度扫描（`rereview/cross_scale_sweep.txt`）：q=M=mid=`1e{k}` 时 k≤25 对账精确，k≥30 起每例静默丢 0.01。
- 影响：合法输入产出分项与总额不一致的账本且被错误认证——与原 F01 的"报告错误宣称守恒成立"同类，但更隐蔽（无异常）。修复方向：同 F01 定宽修正 + 断言增加分项对账（八分项和 == total_friction，精确比较），summary 文案以对账实测为准。

### R02 [P0] UI 止损百分比转换在环境精度下丢位，执行价与核心不一致

- 锚点：BOOK §5.1、§6.2、§6.6、§7.2
- 位置：`ui/components.py:101-115`（`percent_to_fraction_str` 做 `percent / Decimal(100)`、`fraction_to_percent_str` 做 `fraction * Decimal(100)`，均在环境默认 28 位上下文）、`ui/components.py:198`（UI 状态→trade 转换调用点）
- 独立复现（复审 agent 实测，Codex 首报）：百分比输入 `1.00000000000000000000000000001`（29 位有效数字，解析器按 50 位上限接受）→ UI 转换得 fraction 字符串 `'0.01'`（精确值 `0.0100000000000000000000000000001`）；反向转换精确 fraction → `'1'`，同样丢位。端到端（mid=100、零成本、tick=1、ENTRY_MID stop）：直达核心 trigger=`98.999…9900`、exit_fill=`98`、net_at_stop=`-20.99`；经 UI 转换 trigger=`99.00`、exit_fill=`99`、net_at_stop=`-11.00`，金额差 9.99。
- 影响：同一意图交易经 UI 与经核心/API 得到不同止损执行价与金额，普通价格与 tick 下即可触发（仅需百分比位数超 28）。首审"UI 无公式复制"核查未覆盖此单位转换的精度。修复方向：转换走定宽上下文或纯指数平移（`scaleb`），双向保位，并加 29+ 位百分比往返回归测试。

### R03 [P1] V09 性能门禁实测 FAIL（修复引入的回归）

- 锚点：BOOK §11 V09（10,000 笔核心 calculate_batch 中位 ≤3s）、`scripts/benchmark_10k.py:7-10`
- 位置：`core/prices.py:47-113`（每次运算重算 required_precision）、`core/ledger.py:106-123,281-292`、`validation.py:311-357`（Fraction 最终成交价检查在 calculate 路径重复执行）
- 证据（磁盘实测）：复审两次运行中位 5.22s / 3.13s（exit 1，`rereview/benchmark_10k_run1.log`、`benchmark_10k.log`）；Codex 独立测中位 3.61s；同机同负载 A/B：修复前 `93b4fb2` 中位 1.94s PASS（T010 时 0.97s），修复后慢约 1.6–2.7 倍。cProfile（2,000 笔，`rereview/benchmark_profile.txt`）：`required_precision` 约 38%、calculate 内重跑 `validate_trade` 约 37%、Fraction `_check_final_fill_positive` 约 22%。FIX-T011-2/3/5 handoff 自测 2.12s——裕量已被修复开销基本吃完，共享 VM 负载下门禁不可靠。
- 影响：冻结验收阈值 V09 未达成，阻断 T012 冻结。修复方向（保正确性前提下）：精度按 trade 形状缓存/只算一次、calculate 路径避免重复 validate（或将最终成交价检查结果随 TradeInput 携带）、Fraction 检查改 Decimal 定宽等价实现；优化后在受控负载下复测并留裕量。

## 已查干净（增量范围，工具证据）

1. 数值边界：50 位/±100/−150 边界两侧行为正确；sensitivity 轴接受 `1e-100` 拒绝 `1e-101`；序列化守卫在构造巨串前触发；程序化 TradeInput 绕不过边界。
2. 最终成交价验证：42 组合矩阵 + Codex 48 组合矩阵均无 parse/calculate 分歧（F01 的 RuntimeError 路径除外，属精度而非价格形成分歧）。
3. Oracle 独立性：`fraction_oracle.py` 仍只 import Fraction；形成价判定源自 §6.2 公式原文；8 类 mutation 全 KILLED（复审复跑）。
4. 契约：examples 与 batch-100 往返相等；版本 const/回读拒绝/CSV 列均实测（F09 词法残余除外）。
5. 极端 tick/量级：mid `1e100` + tick `1e-100` 计算与往返正常；bounds 极端组合守恒精确（复审探针 A1/A2）；friction_bps 与精确分数差 ≈1e-173（正确舍入）。
6. 离线与确定性：offline_probe PASS；benchmark 三跑 checksum 一致（`61a05eb3…`，与 T010 相同，金额结果未变）。

## FIX 任务清单（交协调员派工；审查者不改码）

| FIX | 内容 | 关闭 findings | 验收要点 |
|---|---|---|---|
| FIX-T011-6 精度定宽修正 | `required_precision` 按中间量指数范围定宽：覆盖乘积 top 之和与跨尺度求和跨度（如以各乘积链的最坏 top/exp 界定宽，或等价精确策略）；守恒断言增加分项对账（八分项和 == total_friction 精确）；断言触发不得以 traceback 到达用户（精度修好后断言应永不触发，CLI 另加内部错误结构化兜底） | F01 R01 | F01/R01 复现输入转绿（gross=1e120/friction=0.01 精确；分项对账差 0）；跨尺度扫描 k=5..50 全精确；新增回归覆盖"大乘积+微小固定费"与分项对账；全量测试绿 |
| FIX-T011-7 UI 百分比转换保位 | `percent_to_fraction_str`/`fraction_to_percent_str` 改定宽或 scaleb 纯平移，双向保位 | R02 | 29+ 位百分比 UI 与直达核心结果一致（trigger/fill/net 全等）；往返测试 |
| FIX-T011-8 V09 性能 | 精度缓存、避免 calculate 重复 validate、Fraction 检查等价优化（保 F05/F07 语义与 F02 精确 tick） | R03 | benchmark 中位 ≤3s 且留裕量（建议 ≤2s），受控负载复测；全部正确性门禁不回退 |
| FIX-T011-9 契约词法对齐 | 解析器与 schema 对首尾空白、指数前导零位数二选一对齐并同步 schema/文档 | F09 残余 | 同一文档 schema 与解析器结论一致的一致性测试（含 " 10 "、"1e0001"） |
| 登记（P3，不阻断） | 双导出 rename 阶段事务性（备份+回滚或接受残余并文档化） | F13 残余 | 随任一 FIX 顺手或单独小修 |

## 复审条件

FIX-T011-6..9 合并后再次复审：重跑全部复现探针（含本报告 F01/R01/R02 输入与跨尺度扫描）、全量测试、parity、mutations、benchmark（受控负载）、覆盖率核查，并对新修复 diff 做增量审查；P0/P1=0 后方可进入 T012 冻结。

**VERDICT: FAIL（P0=3、P1=1、P2=1、P3=1）**
