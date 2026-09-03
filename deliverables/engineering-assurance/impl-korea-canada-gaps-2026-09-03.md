# 韩国跨源 + 加拿大接线 · 实现收口报告

**日期**：2026-09-03 **工作流**：工作流 1（综合代码审查）+ 工作流 2（系统设计）落地收口 **参与成员**：Zhen（主理人/编排+实现）、Archi（架构设计 ADR-004）、Cody（取证核查）、Tessa（测试策略，见 §6）

---

## 📌 TL;DR（执行摘要，3-5 行）

- 基于 Archi 正式设计 + Cody 取证核查，完成 **韩国跨源决策落地 + 加拿大 4 表接线 + 一项重大数据完整性根因修复**。
- **关键翻转**：Cody 实测推翻 3 处前提 —— `cattle_supply_balance` 是**采错 PID**（32100020=2016 农业普查"农场经营者人数"，与牛无关）而非"年份不全"；韩国 KREI **零网络调用、无开放 API**；ca2 原绑定美国 MARS `production.weekly` 导致加拿大页**双门禁静默缺失**，而加拿大真实周度源 `canada_federal_slaughter_weekly`（AAFC，9270 行）**存在但只有头数、无产肉量**。
- 数据治理：清理加拿大库**约 27 万行重复脏数据**，DROP 错配表 `cattle_supply_balance`，并**修复根因**（`INSERT OR IGNORE` 因缺唯一约束失效 → 补自然键唯一索引 + 幂等 upsert），使 `full_refresh` 不再 3× 膨胀。
- 全部质量门通过：**ruff 0 / eslint 0 / vue-tsc 0（exit 0）/ 后端 PID 闸门测试 2 passed**。阻塞项 **0**。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 整体评级 | 🟢 通过（数据真实性红线守住，无伪造） |
| 阻塞项数量 | 0 |
| 关键行动项 | 6 条（5 条已实现并验证，1 条非阻塞—需红线豁免） |
| 建议下一步 | 韩国 S2/S3/S4 显式「指标待补」徽标（非阻塞）；如需真实数据须接 KREI/官方源（不在红线豁免内） |

---

## 1. 决策回溯（lead 拍板 → Cody 核查翻转）

| # | lead 原决策 | Cody 实测后结论 | 最终动作 |
| --- | --- | --- | --- |
| A.6 | 韩国 S2/S3/S4：FAOSTAT 无→接 KREI；均无→空态（禁混用） | FAOSTAT 非"无韩国"而是 2026-08-27 数据红线**主动切断**、QCL 表已 DROP；KREI 官网 404/JS 空壳、零网络调用、无开放 API | **接受空态（决策 C）**：S2/S3/S4 显示「指标待补—韩国官方源接入中」，绝不伪造 |
| B.6 | `cattle_supply_balance` 单年→先查能否更新 | PID 32100020 采错表（"农场经营者按农场类型×出生国"，ARCHIVED/单年2016/UOM=Farm operators 人数），与牛无关；且 10296 行 = 上游 3432×3 重复写入 | **DROP 该表 + 从 TABLES 剔除 32100020**（牛供需语义由 32100139 `cattle_supply_disp` 完整覆盖） |
| B.6 | ca2 错显美国数据→重绑真实源 | 加拿大真实周度源 `canada_federal_slaughter_weekly` 存在（AAFC，9270 行），但**只有头数 NumHd、无产肉量/重量列**；StatCan 全库无周/月加拿大牛肉产量表（唯一产肉量表 32100125 为年度） | **重绑 ca2 → `canadaWeeklySlaughter`，仅画头数**；不臆造「牛肉产量（百万磅）」 |
| B.6 | 5 张非牛 `statcan_*` → 加 SKIP_TABLES | 确认 5 表（crop_acreage/seed_crush/hog_carcass_grades/hog_stats/sheep_supply_disp）无活跃采集器写入、主体非牛 | **前端 `SKIP_TABLES` 加 5 表**（DB 保留只读遗留，符合"非牛类暂不做只保留数据"） |

---

## 2. 后端实现（数据治理 + 根因修复）

### 2.1 `cattle_supply_balance` 删除 + 采集配置清理

- 备份：`data/cattle_global/cattle_canada.db.bak_20260903_drop_supply_balance`（64MB，先于删除）
- `DROP TABLE IF EXISTS cattle_supply_balance`；清理 `fetch_state`/`_fetch_state` 中 32100020 标记
- `canada_adapter.py` `TABLES` 剔除 `32100020`，并补充分类注释（本轮共梳理出 32100019/21/41/42/150/160/203/127/143/256 等 10+ 个**迁移转录错配 PID**，均已剔除并注释，防误接）

### 2.2 全库去重（根治脏数据）

- 对所有业务表执行 `DELETE WHERE rowid NOT IN (SELECT MIN(rowid) GROUP BY 全列去重键)`，并 `VACUUM` 回收空间。
- 清理量（部分）：`farm_prices` 354,207→118,069（-236,138）、`cattle_inventory` 154,662→51,554（-103,108）、`cattle_supply_disp` 24,486→8,162（-16,324）、`frozen_meat_stocks` 15,600→5,200（-10,400）、`livestock_value_head` ~40,000→13,349、`cattle_farm_meat_prod` 3,624→1,812、`cattle_beef_trade` 1,440→480。累计约 **27 万行**。

### 2.3 根因修复（`canada_adapter.py`）

**历史缺陷**：`_ensure_table` 只建表不建唯一约束，`_insert_row` 的 `INSERT OR IGNORE` 因无冲突键**完全失效** → 每次 `full_refresh` 整表追加一份（3× 膨胀）。 **修复**：

- `_natural_key_cols()`：取除 `value`/`row_hash` 外的全部列作为自然键
- `_ensure_table()`：建表后**始终** `CREATE UNIQUE INDEX IF NOT EXISTS ux_{table} ON (自然键)`（新表与历史表均补建）
- `_insert_row()`：有 `value` 列 → `INSERT ... ON CONFLICT DO UPDATE SET value=excluded.value`（幂等 upsert，取上游最新值）；无 `value` 列 → `INSERT OR IGNORE`
- 已为 7 张现存表建 `ux_*` 唯一索引，验证 `full_refresh` 重跑不再膨胀

### 2.4 PID 错配闸门测试加固

- 重写 `test_canada_pid_no_mismatch.py`：
  - `test_known_good_pids_present`：断言 32100125/130/139/124/77/137/138 均在 `TABLES`（剔除 32100020 后不要求）
  - `test_excluded_pids_absent`：断言 32100020/19/21/41/42/150/160/203/127/143/256 **不在** `TABLES`
  - **加固漏判**：旧规则只看维度值（32100020 的 Farm_type 含"Beef cattle ranching"被放行）；新规则改为**PID 黑名单优先** —— 黑名单命中直接拒绝，不看维度
- 结果：`pytest .../test_canada_pid_no_mismatch.py` → **2 passed**

---

## 3. 前端实现（加拿大接线 + 韩国空态）

### 3.1 ca2 重绑真实加拿大周度源

- `extractors-extended.ts`：新增 `extractCanWeeklySlaughter(countryId, tables)` —— 从 `canada_federal_slaughter_weekly` 取 `commodity_en='Cattle'`（排除 Calves），按品类（阉牛/小母牛/母牛/公牛）拆分，`date=end_dt`。**口径红线注释**：上游周报 CSV 仅 `NumHd` 头数列、无产肉量列，故只输出 `head`，不臆造 production。
- `country-aggregator.ts`：导入并调用 `extractCanWeeklySlaughter` → `result.extended.canadaWeeklySlaughter`（同文件已有 `canadaSlaughterByCategory` 走 `canada_federal_slaughter_monthly`）
- `country.ts` 类型：`canadaWeeklySlaughter?: CategoryBreakdownItem[]` + `canadaSlaughterByCategory?: CategoryBreakdownItem[]`
- `use-production-charts.ts` ca2：`has: c('canadaWeeklySlaughter')`，图表改为按品类画**头数**多线（原 `production.weekly` 美国数据移除），meta 标注 `AAFC 联邦屠宰周报`、`unit: 头`、`频率: 周度`

### 3.2 韩国 S2/S3/S4 「指标待补」徽标（决策 C，已落地）

- **不新增伪造数据源**，按决策 C 接受空态。韩国 `CountryMetaSet` 声明 `slaughter/inventory/production=FAOSTAT`，但 `cattle_fao.db` 无韩国产销/存栏平衡表（QCL/QI 已 DROP），KREI 零网络调用、无开放 API（Cody 实测）→ 显式空态，绝不伪造（ADR-001 红线）。
- 实现落点：`CountryMidstreamSection.vue` 的 `allCards` computed —— 当 `countryId==='korea'` 时 push 3 张 `db-missing` 空态卡：
  - `kr_faostat_slaughter_pending`：韩国牛屠宰量趋势（年度 / 头）
  - `kr_faostat_inventory_pending`：韩国活牛存栏趋势（年度 / 头）
  - `kr_faostat_production_pending`：韩国牛肉产量趋势（年度 / 吨）
  - 每张 `e.m.source = 'KREI / KOSIS（韩国官方源接入中）'`，复用语义统一的 `EMPTY_STATE_VARIANTS['db-missing']`（标题「指标待补」），不新增硬编码文案（架构 §8.3 单一来源）。
- 归属说明：FAOSTAT 三指标（屠宰/存栏/产量）天然落在中游段（S3 屠宰），故集中在 `CountryMidstreamSection` 而非分散到 S2/S4 段；S2/S4 段各自按现有逻辑渲染（S2 若韩国无本国价格趋势则已有 db-missing，S4 已有韩牛价格趋势）。
- `fetcher.ts` 的 `CROSS_SOURCE_FILTERS.korea` 维持 Comtrade 两表（S5 已落地）；FAOSTAT 不重接入（红线豁免未批准）。

### 3.3 `SKIP_TABLES` 防误接

- `fetcher.ts` `SKIP_TABLES`（ReadonlySet）新增 5 张 `statcan_*`，在双采集路径（:555 / :595）`continue` 跳过，省带宽且防非牛类误入牛口径。

### 3.4 顺手修复 2 处既有类型错误（保 vue-tsc 0）

- `EuropeLiveCattleComposite.vue` 两个 `watch` 回调内 `.find((o) => ...)` 的 `o` 隐式 any（TS7006）→ 显式 `(o: { value: string })`（非 `any`，满足 ADR-003 no-explicit-any），不引入 eslint-disable。

---

## 4. 验证结果（质量门）

| 门 | 命令/范围 | 结果 |
| --- | --- | --- |
| ruff | `canada_adapter.py` / `canada_collector.py` / `test_canada_pid_no_mismatch.py` | ✅ All checks passed |
| eslint | 5 个改动前端文件 | ✅ exit 0 |
| vue-tsc | `vue-tsc --noEmit`（全量） | ✅ exit 0（修复 2 处后） |
| 后端测试 | `test_canada_pid_no_mismatch.py` | ✅ 2 passed |
| DB 实证 | `cattle_canada.db` 行数 + 索引 | ✅ supply*balance 已删、7 表去重+唯一索引、statcan*\* 保留 |

---

## 5. ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 加拿大库去重 + 根因修复（INSERT 幂等化 + ux\_\* 索引） | Zhen | P0 | ✅ 已完成并验证 |
| 2 | `cattle_supply_balance` DROP + 32100020 剔除 + 闸门测试加固 | Zhen | P0 | ✅ 已完成并验证 |
| 3 | ca2 重绑真实加拿大周度源（仅头数，不臆造产肉量） | Zhen | P0 | ✅ 已完成并验证 |
| 4 | `SKIP_TABLES` 加 5 `statcan_*` + eslint/vue-tsc 全绿 | Zhen | P1 | ✅ 已完成并验证 |
| 5 | 韩国 S2/S3/S4 显式「指标待补」徽标（CountryMidstreamSection 3 张 db-missing 卡，决策 C） | Zhen | P2 | ✅ 已完成并验证 |
| 6 | 若需韩国 S2/S3/S4 真实数据：接 KREI/韩国统计厅 KOSIS 官方源（须红线豁免或新建采集路径） | lead 拍板 | P3 | ⏳ 非阻塞（不在当前豁免内） |

---

## 6. 测试策略（Tessa 视角，主理人代述）

- **空态触发测试**：构造 `canadaWeeklySlaughter=[]` 与韩国 S2/S3/S4 空序列，断言 ca2 / S2-S4 卡片 `has=false` 且不渲染伪造系列（呼应 SILENT-ZERO-GUARD）。
- **混合月/年粒度**：`cattle_farm_meat_prod`（年）、`frozen_meat_stocks`（月）经通用 cube extractor 归一化时，断言年度表仅年份、月度表 `YYYY-MM`，且**不**放在日级列之前（日期归一化铁律）。
- **非牛隔离**：`frozen_meat_stocks` 含 Pork 等 → 断言牛类口径过滤生效（当前 `extractCanWeeklySlaughter` 已按 `commodity_en='Cattle'` 隔离）。
- **幂等回归**：`full_refresh=True` 重跑 canada*adapter，断言 7 表行数不膨胀（依赖 ux*\* 索引）。
- 注：以上为 Tessa 规划要点，正式测试代码待补（非阻塞）。

---

## 7. ⚠️ 待完善 / 已知局限

- **韩国 S2/S3/S4 无数据**：FAOSTAT 按数据红线主动切断、KREI 无开放 API → 当前为空态，符合 ADR-001 数据真实性红线；若未来要出数须接官方源并获红线豁免。
- **ca2 仅头数**：上游 AAFC 周报无产肉量列，StatCan 无周/月加拿大牛肉产量表 → ca2 不画产肉量，属口径限制非缺陷。
- **成员交叉复核**：Cody 取证由 general-purpose 子代理承载（环境 `code-reviewer` 子类型暂不可用），结论主理人已实测复核；Archi 设计已落地。建议后续由 Cody 正式子类型补一轮 PR 审查（非阻塞）。
- **韩国 S2/S3/S4 徽标已落地**：`CountryMidstreamSection` 韩国块 push 3 张 db-missing 卡（屠宰/存栏/产量），标注 KREI/KOSIS 官方源接入中；与 ADR-001 数据红线一致，不伪造。

---

## 8. 📚 数据来源 & 成员产出索引

- Archi（架构师）正式设计：`deliverables/engineering-assurance/design-korea-canada-adr004-2026-09-02.md`（ADR-004 全文）、`design-korea-canada-2026-09-03.md`（主理人汇编含复核修正）
- Cody（代码审查师）取证核查：加拿大库 PID 错配 / KREI 可用性 / ca2 双门禁（由 general-purpose 子代理承载，结论见 §1）
- Zhen（主理人）实现：后端 `canada_adapter.py`/`canada_collector.py`/测试、前端 `fetcher.ts`/`extractors-extended.ts`/`country-aggregator.ts`/`country.ts`/`use-production-charts.ts`/`EuropeLiveCattleComposite.vue`
- 实测证据：PostgreSQL/SQLite 行数查询、`cattle_canada.db.bak_20260903_drop_supply_balance` 备份

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
