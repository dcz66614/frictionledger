# P050-T011 第二轮复审报告 — FrictionLedger（FIX-T011-6..9 后）

- 复审对象：`ccff16a`（FIX-T011-6 精度跨度、FIX-T011-7 UI 百分比、FIX-T011-8 V09 性能、FIX-T011-9 词法对齐、F13 rename 事务，单提交合并）
- 复审方式：Codex `gpt-6.3-astra` 增量复审会话（`~/workspace/bin/codex-0.177.3 exec --model gpt-6.3-astra --skip-git-repo-check -`，提示词 stdin 管道，原始输出 `evidence/review/codex_t011_rereview2_raw.txt`）+ T011 第二轮复审 agent 对每条裁定独立复现、修复 diff 逐行审查与跨尺度模糊测试
- Codex 尝试记录：第 1 次即成功（exit 0，约 241 秒），未被 flag 拦截。Codex 原始裁定 P0=0/P1=0/P2=1/P3=2；复审 agent 独立复现了其全部新增 finding 证据（S01 强制低精度注入、S02/S03 真实文件系统故障注入，`evidence/review/rereview2/verify_s01_s03_out.txt`），定级与 Codex 一致，无校准分歧
- 审查者未修改任何源代码与测试（仅重建审查包、新增复审探针与本报告；`evidence/performance/` 基准文件由门禁脚本重写为实测 PASS 结果）

## 结论

**复审通过：P0=0、P1=0。候选冻结解除 HOLD，可进入 T012 冻结。**

| 级别 | 数量 | 编号 |
|---|---:|---|
| P0 | 0 | — |
| P1 | 0 | — |
| P2 | 1 | S01（守卫强度，非当前路径错误） |
| P3 | 2 | S02、S03（导出二次故障的静默处理） |

上轮遗留六条全部关闭：F01、R01（图传播定宽 + 分项对账守卫）、R02（UI 纯指数平移转换）、R03（V09 中位 1.26–1.34s，裕量约 55%）、F09（解析器与三份 schema 词法一致）、F13（rename 阶段事务 + 回滚）。新增 S01–S03 均为防御层残余：当前计算路径无任何错误结果（精度推导经逐行核查、400 例跨尺度模糊与 Oracle 逐字段精确一致），S01 只在"未来精度定宽回归低估 >60 位"这一假设条件下才会让守卫漏检，S02/S03 只在双重文件系统故障下静默。三条均不阻断冻结，建议作为小修随 T012 前后处理（见文末）。

## 覆盖率与门禁重跑

审查包重建（`scripts/build_review_packs.py`）：inventory 74 文件、20 包；`scripts/verify_review_coverage.py` exit 0，覆盖率 100.0%，20/20 READ，索引/磁盘/包内 SHA-256 逐文件一致（`evidence/review/rereview2/verify_coverage_final.log`）。Codex 处理全部 20 包并核对哈希与行范围（74 文件、17,862 行，0 不一致）；复审 agent 另逐行审查了修复 diff 的核心文件（prices 图传播与 bps 定宽、ledger 守卫与 batch 跨度、validation 词法/整数对检查/身份缓存、json_io 事务、ui 指数平移、fees/rounding 上下文跳过逻辑）。

| 门禁 | 结果 | 证据 |
|---|---|---|
| pytest -q | 565 passed，exit 0 | `rereview2/pytest.log` |
| parity 1000（seed 20261129） | 1007/1007，golden_exact 7/7，max_abs_error ≈2.39e-54，exit 0 | `rereview2/parity.log` |
| mutations | 8/8 KILLED，exit 0 | `rereview2/mutations.log` |
| verify_release.py | 12/12 PASS，exit 0 | `rereview2/verify_release.log` |
| offline_probe.py | PASS（静态扫描 + netns + Streamlit 审计），exit 0 | `rereview2/offline_probe.log` |
| benchmark_10k.py（V09 ≤3s） | **PASS ×2**：中位 1.264s、1.340s（负载 3.27/3.53/3.56 与 2.92/3.45/3.53）；CPU 时间中位 1.344s；Codex 独立测中位 2.190s（负载 5.61）/ CPU 1.352s | `rereview2/benchmark_10k_run*.log`、`benchmark_cpu_time.log`，见 R03 |

## 探针重跑

- 复审探针 `evidence/review/rereview/rereview_probes.py`：40/40 PASS（`rereview2/rereview_probes_out.txt`）。
- 第二轮专项探针 `evidence/review/rereview2/rereview2_probes.py`：31/31 PASS（`rereview2_probes_out.txt`）——F01/R01/R02 报告输入逐字复现、k=5..50 双形状跨尺度扫描、F09 27 样本解析器/schema 一致性、F13 rename 故障注入（有/无既有目标）、身份缓存健全性（replace 重验、表示敏感性）、friction_bps 精确性（FL-A=40、FL-E 误差 2.3e-61、跨尺度误差 0）、SHORT/止损/batch 合计/sensitivity 跨尺度、Oracle 极端形状逐字段相等、CLI 内部错误结构化 exit 2。
- 原探针逐字重跑：`verify_findings.py` F01–F07 全转绿、F08 段以 10,000 上限拒绝终止（修复生效证据，与上轮同）；`probes3.py` exit 0（prec40_move 的 conservation_ok=False 仍为探针自身环境上下文减法假象，Fraction 核对为 True）；`probes2.py` 仍为既有属性名缺陷（`r.entry`/`r.stop`，修复前即存在），对应行为由专项探针覆盖。
- 跨尺度模糊（复审 agent 新增，`rereview2/fuzz_cross_scale.py`）：400 例偏置"大乘积+微小固定费"形状的随机极端输入（adjusted ±100、50 位系数、tick、stop、双 convention），182 例计算成功且与 Fraction Oracle 逐字段精确一致、守恒与分项对账精确，218 例解析期拒绝，0 例 parse/calculate 分歧、0 失败。
- bps 终止商极端用例（复审 agent 补测）：分母 2^150·5^50、摩擦 123456789.99，friction_bps 与精确分数逐位相等（84 位系数，误差 0），验证定宽界的终止商项。

## 逐条裁定

### F01 [P0] CLOSED

- 锚点：BOOK §6.5、§7.2、V03/V13
- 位置：`core/prices.py:75-395`（`_Bound` 图传播：add/sub 跨度项、mul 乘积 top 之和、halve、/10000、tick fill、quantize、max、zero 标记；`trade_required_precision` 取全图最大 dig + margin 10、floor 50；bps 另加终止商项 `dig(F)+4·dig(D)+5` 与 1e-12 精度项）、`core/ledger.py:135-236`、`cli.py:152-158`
- 独立复现：报告输入（q=M=1e40、entry mid 1e40、exit mid 2e40、entry fixed 0.01）→ gross=`1E+120`、friction=`0.01`、net 精确（123 位系数），Fraction 守恒与分项对账均精确；CLI exit 0 无 traceback；注入 RuntimeError 时 CLI 输出结构化 `INTERNAL_ERROR` exit 2。定宽推导逐行核查无误：每条传播规则均为精确结果位数的最坏界，归纳覆盖 §6 全部中间量；`precision_context` 只升不降，嵌套安全。

### R01 [P0] CLOSED

- 锚点：BOOK §6.3–§6.5、V03
- 位置：同 F01 定宽；`core/ledger.py:207-236`（守恒 + 八分项对账双守卫，precision+60 复测、逆序求和）、batch 守卫逐行对账 + 合计守恒、summary 文案已改为"…and component sum == total_friction verified exactly"
- 独立复现：报告输入 → total_friction=`3×10^117 + 0.01`（精确值），分项 Fraction 和差 0，entry commission=`0.01`；k=5..50 双形状扫描全精确（上轮 k≥30 静默丢 0.01 的形状全部转绿）；batch 合计跨尺度（1e117 行 + FL-A 行）精确。守卫的残余强度问题单列 S01（不影响本条关闭：当前定宽下守卫复测的结论与 Fraction 独立核对一致）。

### R02 [P0] CLOSED

- 锚点：BOOK §5.1、§6.2、§6.6、§7.2
- 位置：`ui/components.py:101-132`（`_shift_exponent` 纯元组指数平移，上下文无关）
- 独立复现：百分比 `1.00000000000000000000000000001` → fraction `'0.0100000000000000000000000000001'`，反向往返逐字相等；29–50 位多形状往返精确；端到端（mid=100、零成本、tick=1、ENTRY_MID）UI 路径与直达核心 trigger=`98.9999999999999999999999999999900`、exit_fill=`98`、net_at_stop 全等（上轮差 9.99 已消除）。百分比位数超 50 或 fraction 指数低于 −150 时由核心同一边界拒绝，与直达输入一致，无 UI 独有分歧。

### R03 [P1] CLOSED

- 锚点：BOOK §11 V09（10,000 笔核心 calculate_batch 中位 ≤3s）
- 位置：`core/prices.py`（定宽 lru_cache、上下文只改 prec 且环境精度足够时跳过）、`validation.py:392-443`（身份键成功缓存）、`validation.py:319-390`（整数对最终成交价检查替代 Fraction）
- 受控复测（复审 agent，官方脚本）：负载 3.27/3.53/3.56 时中位 1.264s，负载 2.92/3.45/3.53 时中位 1.340s，均 PASS exit 0；CPU 时间（process_time，5 跑）中位 1.344s，与负载无关；Codex 在负载 5.61 下测得中位 2.190s / CPU 1.352s。checksum `61a05eb3…` 与 T010 及上轮一致，金额结果未变。裕量约 55%（CPU 口径），V09 达成。性能改动的正确性面：身份缓存经 replace 重验与表示敏感性（`15`+58 个 `0`+`E-159` 拒绝、`1.5E-100` 接受）实测健全；整数对检查与 Fraction 参考 400 例随机一致（修复方回归）+ 复审 42 组合矩阵无分歧；`object.__setattr__` 篡改 frozen 对象可绕过重验，属冻结契约外用法（Codex 与复审 agent 均判为 API caveat，不单独立项）。

### F09 [P2] CLOSED

- 锚点：BOOK §7.2
- 位置：`validation.py:51,136-146`（`\A…\Z` 全串锚定、无 strip、指数 `0` 或 1–3 位无前导零）、三份 schema 同一 pattern `^-?[0-9]+(\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\s\S])`
- 独立复现：27 词法样本解析器与三份 schema pattern 逐项一致（含 `" 10 "`、`"1e0001"`、`"1e001"`、`"10\n"` 均双拒，`"10"`、`"1e0"`、`"007"` 双受）；writer 输出（`decimal_str` 各量级形状）全部满足新语法，报告往返不受影响；examples/Golden 无被新语法误拒的存量写法。`1e999999999` 现于词法层拒绝（仍为 InvalidInputError、同字段、秒级），F12 语义不变。

### F13 [P3] CLOSED

- 锚点：BOOK §7.2、V13
- 位置：`io/json_io.py:258-338`（准备 → 备份既有目标 → 安装；失败时已装目标回滚、未装目标恢复备份、临时文件清理）
- 独立复现（真实文件系统故障注入）：第二安装 rename 失败时，有既有目标则旧代次完整恢复、无既有目标则两文件均不落盘，均无临时/备份残留；备份阶段失败、重复目标拒绝、跨目录成功路径均实测（Codex 以模拟文件系统得到相同结论）。二次故障的静默处理单列 S02/S03。

## 新增 Findings（均不阻断冻结）

### S01 [P2] 对账守卫的复测精度派生自被测精度，极端低估时可漏检

- 锚点：BOOK §6.3、§6.5、V03；PLAN §5.3
- 位置：`core/ledger.py:216-236`（守卫在 `prec+60` 复测）、`core/ledger.py:345-375`（batch 跨度派生自已算 gross/friction/net）、`core/stops.py:174-190`
- 独立复现（复审 agent 实测，Codex 首报）：注入 `trade_required_precision → 28` 模拟定宽回归后，R01 形状 k=15 被守卫正确拦截（RuntimeError），k=40 则漏检——friction=`3.000000000000000000000000000E+117` 静默丢 0.01 而 summary 仍宣称 verified。反事实验证：若守卫跨度独立派生自八分项本身（`span_precision(components)`=132），同一注入下对账立即检出不等。
- 影响：当前定宽推导正确且有 margin，守卫在现行路径上结论真实；风险仅在于未来定宽回归若低估 >60 位，守卫会与计算同错而失去兜底作用。修复方向（小修）：守卫与 batch 复测的精度改由分项与 gross/net 操作数独立派生跨度，并加一条强制低精度回归（k=40 注入须被拦截）。建议 T012 冻结前或冻结后首个维护提交处理，不阻断本次冻结裁定。

### S02 [P3] 回滚恢复失败被静默吞弃

- 锚点：BOOK §7.2、V13
- 位置：`io/json_io.py:312-333`
- 独立复现（真实文件系统）：双既有目标、第二安装失败且第二备份恢复再失败时，调用方只收到原始安装错误，目标 b 缺失、原内容留在未披露的 `b.csv.<随机>.bak` 中。
- 影响：双重故障下导出目标缺失且恢复线索不报告。修复方向：收集恢复异常，随原始错误一并报告受影响目标与保留的备份路径。

### S03 [P3] 成功导出后备份清理失败被静默吞弃

- 锚点：BOOK §7.2、V13
- 位置：`io/json_io.py:334-338`
- 独立复现（真实文件系统）：两安装均成功、第二备份 unlink 失败时，`atomic_write_many` 正常返回，旧代次 `.bak` 静默残留。
- 影响：旧导出数据无通知残留（当前代次内容正确）。修复方向：清理失败以警告/结构化结果上报，不影响已安装输出。

## 已查干净（增量范围，工具证据）

1. 图传播定宽：逐行核查 carry/乘积/halve/除 10000/tick/quantize/max/zero 规则与 bps 两项定宽（终止商界 `dig(F)+4·dig(D)+5` 对 2^a·5^b 缩减分母有充足裕量；精度项 `top_bps+13` 保证 1e-12）；Codex 四极端形状（精度 363–923）Oracle 零差异，复审 400 例模糊零失败。
2. 守卫真实性：守恒与分项对账为独立复测（逆序求和、+60 位），非同义反复；batch 逐行对账 + 合计守恒；S01 为其唯一强度残余。
3. 身份缓存：replace 新对象全量重验、表示敏感性正确、失败不缓存故错误字段路径恒由全量检查产生；weakref 回调防 id 复用误命中。
4. 整数对成交价检查：符号判定、BUY ceil/SELL floor 整数比与 Fraction 语义等价；42 组合矩阵 + Codex 96 组合无 parse/calculate 分歧。
5. 词法与 writer：三 schema pattern 逐字一致；`decimal_str` 输出恒满足新语法；1e100 报告往返相等；存量 examples/Golden 无误拒。
6. UI 转换：50 位百分比、指数下限边缘（adjusted −102 的 fraction 被核心边界拒绝、−98 接受）与直达路径一致；trade→state→trade 往返相等。
7. rename 事务：备份失败、第二安装失败、重复目标、跨目录均实测；`_reserve_backup_name` 的 mkstemp 后 unlink 存在理论竞态窗口，本地导出场景下维持 P3 以下观察（S02/S03 已覆盖可观测后果）。
8. 性能改动正确性：上下文只升不降（环境精度 6/28/500 下金额一致，Codex 实测）；值键 lru_cache 对尾随零规范化与表示敏感校验分离无冲突；新上下文助手在调用方 context 留下 Inexact/Rounded 标志位——可观测但无金额后果，登记为观察项。

## 后续小修建议（交协调员排期，不阻断 T012）

| 建议 | 内容 | 关闭 findings |
|---|---|---|
| FIX-T011-10（建议 T012 前） | 守卫/batch 复测精度改由分项与操作数独立派生跨度；加 k=40 强制低精度回归 | S01 |
| FIX-T011-11（可随维护提交） | 回滚恢复失败与备份清理失败结构化上报（目标 + 备份路径） | S02 S03 |

## 复审条件达成情况

上轮复审条件逐项达成：全部复现探针重跑转绿（F01/R01/R02 输入与 k=5..50 扫描）、全量测试 565 绿、parity 1007/1007、mutations 8/8、benchmark 受控负载 PASS（中位 ≤1.34s，裕量约 55%）、覆盖率核查 exit 0、新修复 diff 增量审查完成（Codex + 复审 agent 双路）。P0/P1=0，满足进入 T012 冻结的条件。

**VERDICT: PASS（P0=0、P1=0、P2=1、P3=2）**
