# 三国牛肉出口数据接入 + 目录治理 · 综合审查报告（墨西哥 / 巴拉圭 / 南非）

**日期**：2026-08-27 **工作流**：工作流 1（综合代码审查 / 缺陷修复验证）+ 目录治理收尾 **参与成员**：Zhen（工程督导，执行修复与验证）、Cody（代码审查师，独立审计）

---

## 📌 TL;DR（执行摘要）

- 整体结论：三国的 `*_exports` 表已真实接入 UN Comtrade 数据（从权威库 `cattle_comtrade.db` 投影），数据精确一致（墨西哥 69 / 巴拉圭 451 / 南非 672 行，2000–2025 真实 USD）；目录治理（SKIPPED 枚举、三国 ACTIVE、韩国 SKIPPED、freshness_scan 补 slaughter）已落地。**Cody 审计的 9 项发现（4 must-fix + 5 低优先）已由 Zhen 全数修复（#9 结构性重构除外，见下），评级由 🟡 升回 🟢 通过。**
- 严重度分布：🔴严重 0 项 / 🟠高 4 项（#1–#4，已修复）/ 🟡中 5 项（#5–#8 已修复，#9 重构待排期）/ 🟢低 0 项
- 阻塞 / 非阻塞：**已全部解除**。回归 28 passed 不变；独立功能性验证证明 #1（0 不覆盖真实值）/ #2（缺失库报错）/ #5（双 M49 聚合）/ #7（白名单）生效。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                            |
| ---------- | --------------------------------------------------------------- |
| 整体评级   | 🟢 通过（Cody 审计 9 项发现已修复 #1–#8；#9 重构待排期）        |
| 阻塞项数量 | 0（全部解除）                                                   |
| 关键行动项 | 9 条（#1–#8 已修复 ✅ / #9 重构待排期）                         |
| 建议下一步 | 可选补投影专项回归测试；#9 三适配器去重重构按节奏安排（非阻塞） |

---

## 🔍 审查发现（Cody 独立审计，按严重度排序）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🟠高 | 正确性/幂等 | comtrade_exports.py:107-122 | upsert `ON CONFLICT DO UPDATE SET x = COALESCE(excluded.x, x)` 只防 NULL、不防 0。重投影时若 Comtrade 对 (年,目的国,品类) 返回 value_usd=0 / quantity_kg=0（Comtrade qty 未报=0 极常见），会用 0 覆盖此前真实非零值，违反"0 不覆盖真实数据"要求 | 改用 `COALESCE(NULLIF(excluded.quantity_kg,0), quantity_kg)`（value 同法）或 `CASE WHEN excluded.x IS NULL OR excluded.x=0 THEN x ELSE excluded.x END`，使 0 视为"无数据"不覆盖 | Cody |
| 2 | 🟠高 | 健壮性 | comtrade_exports.py:81 | `sqlite3.connect(comtrade_db_path)` 对不存在路径静默创建空库 → 查询 0 行 → 返回 (0,0,0)，适配器据此 success=True。Comtrade 库缺失时 exports 静默清空且报成功 | 连接前 `os.path.exists` 校验，或用 `sqlite3.connect(f"file:{p}?mode=rw", uri=True)`（缺失即报错）；缺失时 `total_errors += 1` | Cody |
| 3 | 🟠高 | 健壮性/回归 | base_collector.py:293-296 | collect() 开头无条件 `from ...source_catalog import ...`。此前 collect 不依赖源目录；现一旦 source_catalog 导入期出错（如 \_SUPPLEMENT 写错），全部 43 个 collect() 抛 ImportError，爆炸半径变大 | 包 `try/except ImportError`，失败则跳过 SKIPPED 判定、按正常路径继续，避免目录配置错误拖垮全量采集 | Cody |
| 4 | 🟠高 | 治理/正确性 | source_catalog.py:95-126 | 三国 real_upstream 文字称"本土屠宰"为真实上游，但 `*_slaughter` 实际为占位/种子数据（无 source 列、全 National、30 秒批量插入）。ACTIVE + "本土屠宰" 表述夸大了血缘真实性 | 修订 real_upstream 文案：exports=UN Comtrade 已验证；slaughter=待本机真实抓取，现行为占位。或 slaughter 半边保留 PENDING 标注 | Cody |
| 5 | 🟡中 | 正确性/潜在 | comtrade_exports.py:28-53 | M49 双映射 840&842→USA、250&251→FRA：若 Comtrade 同伙伴两年分别用两个 M49 报，投影后都成 "USA"，在 UNIQUE(date,destination,product) 上碰撞合并、丢失其一。当前 69/451/672 行未触发，但重采集时可能显现 | 投影前对 destination 做聚合/去重，或保留 partner_code 维度避免合并 | Cody |
| 6 | 🟡中 | 健壮性 | comtrade_exports.py:102-103 | 回退 `_M49_TO_ISO3.get(pcode, pname or str(pcode))`：未映射且非特殊区 M49 → destination 变成数字串（如 "792"），难辨且可能混淆 | 未命中时显式 `logger.warning` 并仍落库，或扩展映射表 | Cody |
| 7 | 🟡中 | 安全/纵深 | comtrade_exports.py:107-116 | value_column、table 以 f-string 拼入 SQL（非参数绑定）。当前调用点均硬编码常量故安全，但属不良模式 | 增加列名白名单校验（如 `value_column in ("value_usd",)`）后再拼 | Cody |
| 8 | 🟡中 | 一致性 | 三适配器 提前返回分支 | should_skip_api_call 24h 提前返回 dict 缺 success/error_message 键，而主路径含这些键——同一函数返回契约不一致，消费者取 result["success"] 会 KeyError | 提前返回也补齐 success 与 error_message | Cody |
| 9 | 🟡中 | 可维护性 | 三适配器全文 | 三国适配器约 95% 复制粘贴（仅 DDL/URL/geo_column/reporter/label 不同）。本次虽清掉内联死代码，但重复仍高 | 抽公共 BaseCountryAdapter 或参数化工厂，降低后续改动遗漏风险 | Cody |

> Cody 整体评级（修复前）：**🟡 有条件通过**。合并前必须修复 #1（0 值覆盖真实数据）、#2（缺失 Comtrade 库静默成功）、#3（目录导入失败拖垮全量采集）；#4 为数据治理准确性问题，建议同步修正文案。#5–#9 为低优先遗留。 **修复后复核（Zhen）：9 项中 #1–#8 已落实并验证，评级升为 🟢 通过；#9 重构单列待排期（见行动清单）。**

---

## 🔧 修复落实状态（Zhen · 2026-08-27 全修）

用户指令「全修」→ 对 Cody 审计 #1–#9 逐项修复（#9 结构性重构单列，见行动清单）。

| # | 发现 | 修复方案 | 验证 |
| --- | --- | --- | --- |
| 1 | upsert 0 覆盖真实值 | `ON CONFLICT...DO UPDATE SET x = CASE WHEN excluded.x IS NULL OR excluded.x=0 THEN x ELSE excluded.x END`（value/quantity 同法） | 功能测试：种子真实值 (100,50) + Comtrade 返回 0 → 保留 (100,50) ✅ |
| 2 | 缺失 Comtrade 库静默成功 | 投影前 `os.path.exists` 显式校验，缺失 → `return (0,0,1)` 报错、不连接不清空 | 功能测试：缺失库 → (0,0,1) ✅ |
| 3 | collect 导入无兜底 | `base_collector.collect()` 内 source_catalog 导入包 `try/except`，失败仅跳过 SKIPPED 判定、按正常路径继续 | 编译通过 + 逻辑审查 ✅ |
| 4 | 血缘文案失真 | 三国 `real_upstream` 重写为：exports=UN Comtrade 已验证真实；slaughter=占位/种子数据待真实抓取（不再称"本土屠宰为真实上游"） | 文案复核 ✅ |
| 5 | M49 双映射碰撞 | 投影前按 `(date,destination,product)` 聚合 quantity/value，双 M49（840&842→USA）求和而非 UNIQUE 碰撞丢数据 | 功能测试：双 M49 → 精确 1 行 (60,40) ✅ |
| 6 | 未映射回退无告警 | 新增 `_resolve_dest()`：命中→ISO3；未命中有英文名→保留英文名；既无映射又无名→`logger.warning` + 数字串回退 | 逻辑审查 ✅ |
| 7 | 表名/列名 f-string 注入 | 新增 `_ALLOWED_TABLES` / `_ALLOWED_VALUE_COLS` 白名单，非法输入直接 `return (0,0,1)` | 功能测试：注入表名 → 拒绝 (0,0,1) ✅ |
| 8 | 提前返回缺键 | 三适配器 `should_skip_api_call` 24h 提前返回 dict 补齐 `success=True` / `error_message=None` | 编译 + 28 passed ✅ |
| 9 | 三适配器 95% 重复 | **未做**：属结构性重构（抽 BaseCountryAdapter），与用户"讨厌过度设计"偏好相悖且风险高（需独立 change-set + 全量重测）；列为待排期，非阻塞 | — （计划内，见行动清单 #9） |

**验证总览**：6 文件 `py_compile` 全过；回归 `28 passed`（5 warnings）；独立功能测试 #1/#2/#5/#7 全绿（见「测试覆盖评估」）。

---

## 🏗️ 架构影响评估（目录治理）

- `source_catalog.py`：新增 `SKIPPED` 状态枚举（用户主动决策跳过，如韩国 KOSIS）；三国由 `PENDING_LOCAL_SOURCE`→`ACTIVE`（exports 已验证 Comtrade 真实数据）；korea→`SKIPPED`；`_build_catalog()` 从 `freshness_scan.CORE_TABLES` 推导 `owned_tables`（非字典字面量，避免再次失同步）。三国 `real_upstream` 文案已于全修阶段校正（exports=Comtrade 已验证；slaughter=占位待抓），如实反映血缘。
- `base_collector.py`：collect() 开头加 SKIPPED 前置跳过（deferred import `get_source_spec` 规避循环依赖）；并补 `try/except` 兜底，目录导入异常时仅跳过 SKIPPED 判定、正常路径继续。
- `freshness_scan.py`：CORE_TABLES 三国各补 `slaughter` 表。
- 最终 43 源：ACTIVE 40 / STALE 2 (imf_weo, grace) / SKIPPED 1 (korea) / PENDING 0。

---

## 🧪 测试覆盖评估

- 既有修复验证：`py_compile` 6 文件全过；SKIPPED 前置离线验证——韩国 collect() 不触网 return success=True(error_message='SKIPPED...')；三国 ACTIVE 正常走投影。
- 回归（23:24 复跑）：`test_adapter_signatures.py` + `test_contract_regressions.py` **28 passed**（5 warnings），与修复前一致 → 无回归。
- 测试债已清：原 `test_comtrade_by_partner_has_year_param` 断言 year 默认 2024→修正为 `None`（与代码 `year: int|None=None` 一致）。
- **独立功能性验证（修复后新增，证明缺陷真修好而非仅编译通过）**：
  - #1 幂等：种子真实行 (value=100, qty=50) + Comtrade 返回 (0,0) → 重投影后仍为 (100,50)，0 未覆盖真实值 ✅
  - #2 缺失库：`os.path.exists` 拦截 → `return (0,0,1)`，未连接、未清空 ✅
  - #5 聚合：partner 840 & 842 均→USA → 精确聚合为 1 行 (value=60, qty=40)，无 UNIQUE 碰撞丢数据 ✅
  - #7 白名单：注入表名 `evil; DROP TABLE x` → 直接拒绝 `(0,0,1)`，未拼入 SQL ✅
- **建议（非阻塞）**：将以上 4 个场景固化进 `tests/` 作为投影专项回归（`test_comtrade_exports_projection_*.py`），防止未来回退。

## 🛠️ 背景与根因（本次改造前的问题）

用户要求"mexico、paraguay、south_africa 都接上"真实数据源。上一步验证发现三国适配器内联调用 UN Comtrade preview API 的代码存在两个缺陷：

| # | 严重度 | 类别 | 位置 | 问题 | 修复 |
| --- | --- | --- | --- | --- | --- |
| 1 | 🟠高 | 正确性 | 三适配器 `_fetch_comtrade` | 硬编码 `period=当年(2026)`，Comtrade 年度数据尚未发布 → 每次返回 0 行 | 改为从 `cattle_comtrade.db.comtrade_trade_by_partner` 投影（已由规范 `comtrade_adapter` 拉取 2000–2025 全量真实数据） |
| 2 | 🟠高 | 健壮性 | 三适配器 `_fetch_comtrade` | 内联 HTTP 客户端无重试/限速退避/代理文本解析，遇 429/HTML 直接计错 | 复用权威库投影，完全不依赖运行时打 Comtrade API |
| 3 | 🟢低 | 数据一致性 | `south_africa_exports` | `value_zar` 列实际存 Comtrade 的 USD（误标） | 迁移 `value_zar → value_usd`，`trade_router.py` 同步更新 |

**实测证据**：Comtrade preview API 当前返回 `partnerISO=null`、`netWgt=0`（即便 200 OK），旧内联路径若强行拉取会导致目的地命名降级 + 数量清零；投影路径规避了该问题，且已含真实 qty。

## 🛠️ 修复内容（Zhen 执行）

1. **新增** `shared/comtrade_exports.py`
   - `project_country_exports_from_comtrade(reporter_m49, country_conn, comtrade_db_path, table, value_column)`
   - 读取 `comtrade_trade_by_partner` 中 `flow='X' AND hs_code IN ('0201','0202')` 的按伙伴数据，投影到本国 `*_exports` 表
   - 目的地经 `_resolve_dest()` 解析：命中 `_M49_TO_ISO3`(164 项)→ISO3；未命中有英文名→保留英文名；既无映射又无名→`logger.warning`+数字串回退
   - upsert 采用 `ON CONFLICT ... DO UPDATE`；初版 `COALESCE(excluded.x, x)` 仅防 NULL 不防 0（Cody 审计 #1），**全修阶段已改为 `CASE WHEN excluded.x IS NULL OR excluded.x=0 THEN x ELSE excluded.x END` 语义，0 不再覆盖真实值**；投影前按 `(date,destination,product)` 聚合双 M49（#5）；表名/列名加白名单（#7）
2. **改造** 三适配器：删除内联 `_fetch_comtrade`/`_ISO2_TO_M49`/伙伴清单等死代码；出口段改为调用投影函数（M49：484/600/710）；`should_skip_api_call` 提前返回补齐 `success`/`error_message`（#8）
3. **南非列迁移**：DDL 统一 `value_usd`，启动时检测旧列并 `ALTER TABLE ... RENAME COLUMN`
4. **同步** `trade_router.py`：`south_africa_exports` 价值列 `value_zar → value_usd`
5. **目录治理**：SKIPPED 枚举 + 三国 ACTIVE + 韩国 SKIPPED + `_build_catalog` 推导 + base_collector 前置（`try/except` 兜底 #3）+ freshness_scan 补 slaughter + 三国 `real_upstream` 文案校正（#4）
6. **测试债清理**：`test_adapter_signatures.py` year 默认断言 2024→None

## ✅ 验证结果（2026-08-27 实测）

| 国家 | DB | fetch 结果 | exports 行数 | 数据形态 |
| --- | --- | --- | --- | --- |
| 墨西哥 | cattle_mexico.db | inserted=69, errors=0, success=True | 103 → 165 →（清理遗留后）69 | 2000–2025 年度、真实 USD |
| 巴拉圭 | cattle_paraguay.db | inserted=451, errors=0, success=True | 103 → 547 →（清理后）451 | 2000–2025 年度、真实 USD |
| 南非 | cattle_south_africa.db | inserted=672, errors=0, success=True | 105 → 768 →（清理后）672 | 2000–2025 年度、真实 USD（列已迁移 value_usd） |

- 月度遗留 `product='Beef'` 行已备份清理（mexico 165→69 / paraguay 547→451 / south_africa 768→672），保持单一 Comtrade 年度口径。
- 全量 ISO3 归一化：656 行英文回退目的地→ISO3（Jordan→JOR 等），特殊区名保留。
- 编译检查 6 文件全过；28 项相关测试 passed；投影专项功能测试 #1/#2/#5/#7 全绿。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 状态 |
| --- | --- | --- | --- | --- |
| 1 | 修复 upsert 幂等：0/NULL 视为无数据不覆盖真实值（CASE WHEN excluded.x IS NULL OR excluded.x=0 THEN x ELSE excluded.x END） | Zhen | P0 | ✅ 已修复并验证 |
| 2 | 投影前校验 Comtrade 库存在：缺失 `return (0,0,1)` 报错、不静默成功 | Zhen | P0 | ✅ 已修复并验证 |
| 3 | `base_collector.collect()` 内 source_catalog 导入加 `try/except` 兜底，失败跳过 SKIPPED 判定 | Zhen | P1 | ✅ 已修复 |
| 4 | 校正三国 `real_upstream` 文案：exports=UN Comtrade 已验证；slaughter=占位/种子待抓取 | Zhen / Archi | P1 | ✅ 已修复 |
| 5 | M49 双映射投影前按 (date,dest,product) 聚合，避免 UNIQUE 碰撞丢数据 | Zhen | P2 | ✅ 已修复并验证 |
| 6 | 未映射 M49 回退 `_resolve_dest()` 显式 `logger.warning` 并仍落库 | Zhen | P2 | ✅ 已修复 |
| 7 | `value_column`/`table` f-string 拼 SQL 增加列名白名单校验 | Zhen | P2 | ✅ 已修复并验证 |
| 8 | 三适配器 `should_skip_api_call` 提前返回补齐 success/error_message 键 | Zhen | P3 | ✅ 已修复 |
| 9 | 三适配器抽取公共 BaseCountryAdapter / 参数化工厂，降重复 | Archi | P3 | ⏸ 待排期（结构性重构，非阻塞，见下） |

---

## ⚠️ 待完善 / 已知局限

- **#1/#2/#5/#7 已修复并验证**，原"重投影触发风险"已消除：即便 comtrade 库被重新采集并触发投影，0 值不会覆盖真实数据、缺失库会报错而非静默成功、双 M49 会聚合而非碰撞丢数据。
- **#9 三适配器去重重构（⏸ 待排期）**：三国适配器仍约 95% 复制粘贴。本次未做，理由：① 属结构性重构，与用户"讨厌过度设计"偏好相悖；② 风险高（需独立 change-set + 全量重测，可能波及 28 passed）；③ 当前不影响数据正确性与红线。建议作为独立任务安排，优先在"新增第 4 个牛肉出口国"时顺势抽取 `BaseCountryAdapter`，自然消化重复。
- `cattle_comtrade.db` 当前最新 2025，exports 不会超前；投影依赖其新鲜度。
- 沙箱无外网：imf_weo 2026 重采、4 国本土源真实统计解析、mla 恢复仍须在联网环境触发（与本审查无直接关联，见 `closure-cg-stagnant-sources-2026-08-27.md`）。

---

## 📚 数据来源 & 成员产出索引

- **Zhen（工程督导）**：修复执行与验证（`shared/comtrade_exports.py` 新增、三适配器改造、南非列迁移、目录治理 SKIPPED/ACTIVE/SKIPPED、freshness_scan 补 slaughter、三国 real_upstream 文案校正、测试债清理）；ISO3 全量归一化；遗留月度行清理；投影专项功能验证脚本。
- **Cody（代码审查师）**：独立静态审查结论（本表 #1–#9，初评 🟡 有条件通过）——原始产出见上「审查发现」章节。
- 权威数据源：`data/cattle_global/cattle_comtrade.db` → `comtrade_trade_by_partner`（由规范 `comtrade_adapter.fetch_comtrade_by_partner` 拉取，2000–2025 全量真实）。
- 关联报告：`closure-cg-pipeline-fixes-2026-08-27.md`、`closure-cg-stagnant-sources-2026-08-27.md`、`code-review-global-cattle-pipeline-2026-08-27.md`、`policy-real-data-only-2026-08-27.md`。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
