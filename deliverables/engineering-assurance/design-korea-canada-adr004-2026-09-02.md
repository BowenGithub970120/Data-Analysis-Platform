# 架构设计正式结论：韩国 S2/S3/S4 跨源接线 + 加拿大 4 表前端接线（含 ADR-004）

**日期**：2026-09-02 **作者**：Archi（系统架构师） **状态**：正式设计结论（取代 `design-skeleton-korea-canada-2026-09-02.md` 中所有 `【待 Archi 确认】` 占位） **关联**：`root-cause-e2e-gaps-2026-09-02.md`（行动项 5/6）；硬约束 ADR-001（SILENT-ZERO-GUARD）/ 口径标注 / 日期归一化铁律 / 用户铁律（破坏性前备份）/ ADR-003（any 须 eslint-disable）

> 标记约定：**✅ 已确认决策**（可直接落地）｜**⏳ 需主理人 / lead 拍板**（含治理冲突或数据缺口，按默认推荐执行）

---

## 0. 执行摘要（相对骨架的关键修正）

骨架由主理人（Zhen）基于假设起草；Archi 已**实测核实代码与数据库**，发现骨架中有 3 处需纠正的假设：

| # | 骨架假设 | 实测结论（已核实） | 影响 |
| --- | --- | --- | --- |
| 1 | 韩国 S2=price / S3=inventory / S4=futures / S1=production+slaughter | 通用 5 段结构固定为 **S1 饲料 / S2 养殖(inventory) / S3 屠宰(slaughter) / S4 消费(price+futures) / S5 出口(trade+imports)**（`chain-sections.ts:290-333`） | 映射必须重排，否则 section 指标错配 |
| 2 | 补 `CROSS_SOURCE_FILTERS.korea` FAOSTAT 过滤器即可让 S2/S3/S4 出数 | **韩国(410) 在 `cattle_fao.db` 零 FAOSTAT 数据**（faostat_trade 仅朝鲜 408；fao_prices 0 行；faostat_qcl/qi 表不存在） | 加过滤器仍为空，根因是**数据源缺失**，须显式空态 + 拍板 |
| 3 | 加拿大 `ORIGINAL_ORDER` 需增 card key | `ca1-ca4` **已存在于** `use-midstream-cards.ts:53-56`；`CANADA_CHAIN_SECTIONS` 已用 `createGenericCountrySections` | 无需新增 key；缺口是 4 表 extractor 未注册 |
| 4 | `cattle_supply_balance` 为年度供给时间序列 | 实测 **REF_DATE 仅 2016 单年**、UOM='Farm operators'、含大量非牛 Farm_type | 非时间序列，须单年结构卡 + 牛类过滤 |
| 5 | `cattle_beef_trade` 为「牛肉品类」 | 实测含 `Total mutton`/`Total lamb`（羊） | 须牛类过滤，否则污染口径 |

---

# 🅰️ 任务 A — 韩国 S2/S3/S4 跨源接线（含口径标注）

## A.0 实证事实（已核实，附行号/证据）

| 观测点 | 实测结果 | 证据 |
| --- | --- | --- |
| `CROSS_SOURCE_FILTERS.korea` | 2 条 Comtrade（`comtrade_trade`+`comtrade_trade_by_partner`，`reporter_name='韩国'`），**无 FAOSTAT** | `fetcher.ts:260-268` |
| `CountryMetaSet.korea` | 6 指标源标签：price/futures/trade=COMTRADE，slaughter/inventory/production=FAOSTAT | `fetcher.ts:380-387` |
| S5(imports) | 已落地（`korea_imports` 105 行，Comtrade 投影） | 根因报告 Gap 1 |
| `cattle_fao.db`.`faostat_trade` | **韩国(410 / 'Republic of Korea') 0 行**；唯一匹配是朝鲜(408 / 'Democratic People's Republic of Korea') 100 行 | 本文 DB 实测（SQL 见 A.2） |
| `cattle_fao.db`.`fao_prices` | **area LIKE '%Korea%' 0 行**（全表 75509 行，无韩国） | 本文 DB 实测 |
| `faostat_qcl`/`faostat_qi`/`faostat_pp` | **表不存在** | `cattle_fao.db` PRAGMA 实测 |
| 根因（数据采集层） | `FAO_AREA_CODES`（`remaining_sources.py:48-60`）**不含 410**；且 2026-08-27 红线已删除韩国 QCL 替代表（korea_hanwoo/korea_inventory 等 8 张） | `faostat_adapter.py:6-16`、`fao_collector.py:43-47` |

**结论（事实层）**：韩国 S2/S3/S4 的 **FAOSTAT 数据在 `cattle_fao.db` 中根本不存在**。缺过滤器只是表层问题；真正的阻塞是**数据源决策缺口**（见 A.6 ⏳）。设计必须严守 ADR-001：**无数据 ≠ 假成功**，须显式空态 + 口径标注。

## A.1 正式 Section→指标映射（✅ 已确认）

来源：`createGenericCountrySections`（`chain-sections.ts:290-333`）为韩国/加拿大等通用国家生成固定 5 段；段内指标由 `CountryMetaSet` 决定。

| Section | 段标题 | 对应指标（korea meta） | 数据源 | 当前状态 |
| --- | --- | --- | --- | --- |
| S1 | 饲料 (FEED) | forage（无 meta 指标直接对应） | — | 不在本任务范围 |
| S2 | 养殖 (LIVE_CATTLE) | **inventory**（年度/FAOSTAT/头） | FAOSTAT | ⚠️ **无数据**（FAOSTAT 韩国缺失） |
| S3 | 屠宰 (SLAUGHTER) | **slaughter**（年度/FAOSTAT/头） | FAOSTAT | ⚠️ **无数据** |
| S4 | 消费 (BEEF_PRICE) | **price**（月度/COMTRADE/吨）+ **futures**（月度/COMTRADE/吨） | COMTRADE | COMTRADE 过滤器已存在；⏳ 需验证段是否消费 |
| S5 | 出口 (EXPORT) | **trade**（月度/COMTRADE/吨）+ **imports**（已落地 korea_imports） | COMTRADE | S5 部分已落地 |
| — | （无专属段） | **production**（年度/FAOSTAT/吨） | FAOSTAT | ⏳ 无 S1-S5 对应段，须拍板归属（建议并入 S5 供给平衡或 S1） |

> 与骨架 A.2-2 的假设（S2=price 等）**相反**，须以本表为准。

## A.2 FAOSTAT 过滤器增补方案（✅ 已确认可落地写法）

**纠正骨架 A.3 的错误写法**：骨架写 `{ sourceDb: 'faostat', tableName: 'faostat_trade', column: 'reporter', value: 'Korea' }` 有两处错误：

1. `sourceDb` 应为 **`'fao'`**（所有其他国家过滤器一致用 `'fao'` 指向 `cattle_fao.db`，无 `'faostat'` 源）；
2. `faostat_trade` 无 `reporter` 列（实为 `country_name`/`country_code`），且 FAOSTAT 跨源统一用 `fao_prices.area` 过滤（见 `fetcher.ts:152/162/172` 等）。

**✅ 推荐落地条目**（与现有国家写法对齐）：

```typescript
// fetcher.ts — CROSS_SOURCE_FILTERS.korea（:260-268 增补）
korea: [
  { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '韩国' },
  { sourceDb: 'comtrade', tableName: 'comtrade_trade_by_partner', column: 'reporter_name', value: '韩国' },
  // ✅ 新增 FAOSTAT 跨源（cattle_fao.db）：
  //   - 当前韩国(410 / 'Republic of Korea') 在 fao_prices / faostat_trade 均为 0 行
  //   - 加此过滤器仅为「结构完备 + 未来若重新纳入 FAO_AREA_CODES 即可出数」
  //   - 返回空时由 SILENT-ZERO-GUARD 显式空态，绝不伪造
  { sourceDb: 'fao', tableName: 'fao_prices', column: 'area', value: 'Republic of Korea' },
],
```

**FAOSTAT 维度映射（供未来数据决策参考）**：

- Korea reporter/area 名 = **`'Republic of Korea'`**，M49 码 = **`410`**（依据 `faostat_adapter.py:_area_m49` 手工映射表）。
- item 维度（牛肉）：`BEEF_ITEM_CODES`（`remaining_sources.py:40-45`）：`00000867/00000870/00000866/00000947`。
- 注：**不新增 `faostat_trade` 过滤器**——贸易已由 Comtrade 覆盖，且 `faostat_trade` 对韩国为空，避免与 Comtrade 重复计数。

## A.3 口径标注 / 徽标组件方案（✅ 已确认复用，无需新组件）

**复用现有能力，不新增组件**（实测存在）：

- `MidstreamCard.badge?: string`（`use-midstream-shared.ts:17`）——角标，已用于 `'源停更'`。
- `MidstreamCard.e: { v: EmptyStateVariant; m }`（`use-midstream-shared.ts:23-27`）——空态变体。
- `CountryEmptyState.vue` + `empty-state-variants.ts` 已支持 5 变体（`db-missing`/`source-uncovered`/`insufficient-data`/`cross-source`/`no-plan`）。
- `ChartTableCard` 已渲染 `:badge="c.badge"`（`CountryMidstreamSection.vue:9,43`）。

**方案**：

1. 每条跨源 chart 的 card 设 `badge: NON_OFFICIAL_BADGE`（建议常量 `'非官方口径'`，加在 `midstream-labels.ts` 以集中管理、避免硬编码）。
2. `meta.source`（已在 `COUNTRY_META_MAP.korea` 声明 `COMTRADE`/`FAOSTAT`）原样展示于 card 标题/副标。
3. **禁止**把 FAOSTAT/COMTRADE 序列伪装成本土官方数据（硬约束：口径标注）。

```typescript
// midstream-labels.ts（新增常量，非硬编码）
export const NON_OFFICIAL_BADGE = '非官方口径' // 跨源序列统一角标

// use-inventory-charts.ts / use-production-charts.ts / use-slaughter-charts.ts
// 在构造 korea 的 inventory/slaughter 等跨源 card 时（gated by countryId==='korea'）：
if (countryId === 'korea') {
  card.badge = NON_OFFICIAL_BADGE
}
```

## A.4 降级策略（✅ 已确认设计，呼应 SILENT-ZERO-GUARD）

**显式空态设计**（复用 `CountryEmptyState` + `EMPTY_STATE_VARIANTS`，零新代码）：

| 场景 | 触发 | 渲染变体 | 文案（常量已存在） |
| --- | --- | --- | --- |
| FAOSTAT/COMTRADE 不可达 | `fetchCrossSourceData` 返回该源 `errors` | `cross-source` | 「数据源跨库验证中 / 多源数据正在对齐，暂未展示」 |
| 跨源返回 0 行（如韩国 FAOSTAT） | 该指标 `rows.length === 0` | `db-missing` | 「指标待补 / 数据采集未完成，请联系数据团队补录该指标」 |
| 样本 < 10 行 | `rows.length < 10` | `insufficient-data` | 「数据量不足」 |

**硬约束落地**：

- 跨源拉取失败**必须**走空态/报错分支，**禁止静默填空或回退到错误源**（ADR-001 SILENT-ZERO-GUARD）。
- 韩国 S2(inventory)/S3(slaughter) 因 FAOSTAT 韩国数据缺失 → 渲染 `db-missing` 空态，文案补充「FAOSTAT 未覆盖韩国 / 韩国官方源 KREI 接入中」。
- `fetchCrossSourceData` 已返回 `errors[]`（`fetcher.ts:669`），段组件须消费该数组决定空态；不得吞掉错误。

## A.5 关键文件改动清单（✅ 已确认）

| 文件 | 预期改动 | 状态 |
| --- | --- | --- |
| `src/utils/cattle-global/fetcher.ts` | `CROSS_SOURCE_FILTERS.korea`（:260-268）增补 1 条 FAOSTAT：`{sourceDb:'fao', tableName:'fao_prices', column:'area', value:'Republic of Korea'}` | ✅ 可直接落地 |
| `src/utils/cattle-global/midstream-labels.ts` | 新增 `NON_OFFICIAL_BADGE = '非官方口径'` 常量 | ✅ 可直接落地 |
| `src/views/.../composables/use-inventory-charts.ts` | korea 的 inventory card（`ca3` 等）加 `badge: NON_OFFICIAL_BADGE`；无数据时 `e:{v:'db-missing'}` | ✅ 可直接落地 |
| `src/views/.../composables/use-production-charts.ts` | korea 的 production card 同样加 badge + 空态 | ✅ 可直接落地 |
| `src/views/.../composables/use-slaughter-charts.ts` | korea 的 slaughter card 加 badge + 空态（⚠️ 数据缺失→db-missing） | ✅ 可直接落地 |
| `src/views/.../composables/use-midstream-cards.ts` | 无需改 ORIGINAL_ORDER（korea 段由 `KOREA_CHAIN_SECTIONS` 驱动，非 ORIGINAL_ORDER） | ✅ 无需改动 |

> ADR-003 影响：上述改动均为类型化 `CrossSourceFilter` / 既有 `MidstreamCard` 字段赋值，**不引入新 `any`**，无需新增 `eslint-disable`。

## A.6 仍需主理人 / lead 拍板（⏳ 治理决策）

**⏳ 韩国 FAOSTAT 数据彻底缺位的根因决策**（三选一，默认推荐 C）：

- **A. 重新纳入 FAO**：将 `410` 加入 `remaining_sources.py:FAO_AREA_CODES` 并重跑 `fetch_fao` → S2/S3/S4 出数，但**与 2026-08-27 数据真实性红线（删除韩国 QCL 替代表、禁止用 FAOSTAT 替代韩国官方数据）直接冲突**，需 lead 显式豁免，且必须标注「非官方口径」。
- **B. 接 KREI 真实源**：扩展 `korea_krei.py` 实现 S2/S3/S4 真实韩国官方数据（当前仅连通性 GET）。工程量大，但最合规。
- **C. 接受显式空态（默认推荐）**：维持现状 + A.2/A.4 设计，S2/S3/S4 显示 `db-missing` 空态「指标待补 — 韩国官方源接入中」。**完全符合 ADR-001**，不改变数据真实性铁律。

**⏳ 验证项（实现阶段确认，非设计阻塞）**：

- KOREA_CHAIN_SECTIONS 的通用段（CountryUpstream/Midstream/Downstream/TradeSection）是否**实际消费** `fetchCrossSourceData` 的 Comtrade 结果？若 S4(price/futures) 也空，则需补跨源聚合接入（与 brazil/argentina 对齐）。
- `production`(FAOSTAT) 无专属段 → 拍板归属（建议并入 S5 供给平衡卡或 S1）。

## A.7 验收标准 checklist

- [ ] `CROSS_SOURCE_FILTERS.korea` 含 1 条 FAOSTAT(`fao`/`fao_prices`/`area`/`Republic of Korea`)；写法与 `fetcher.ts:152` 等一致；无 `sourceDb:'faostat'` 误写
- [ ] 全前端构建通过，无新增 `any`（ADR-003）；eslint 0 error
- [ ] 每条韩国跨源 chart 显示 `meta.source` + 「非官方口径」角标
- [ ] FAOSTAT 不可达 / 返回 0 行时，S2/S3 段渲染 `db-missing` 空态，**无静默填空、无回退错误源**（ADR-001）
- [ ] Comtrade 不可达时，S4/S5 段渲染 `cross-source` 空态
- [ ] `fetchCrossSourceData` 的 `errors[]` 不被吞掉（空态据此触发）
- [ ] ⏳ lead 就 A.6 数据决策（A/B/C）签字；默认 C 无需代码变更

---

# 🅱️ 任务 B — 加拿大 4 表前端接线（ADR-004）

## ADR-004 全文

```markdown
# ADR-004: 加拿大牛类 4 表前端接线与 StatCan cube 通用抽取

**状态**: Accepted（设计已确认；含 ⏳ 拍板项见 B.6） **日期**: 2026-09-02 **作者**: Archi（系统架构师）
```

### 背景

`data/cattle_global/cattle_canada.db` 含 4 张 StatCan cube 表（`cattle_beef_trade` / `cattle_supply_balance` / `cattle_farm_meat_prod` / `frozen_meat_stocks`），`canada_router` 端点已存在，但前端零引用。4 表均为统一 cube 形态：**REF*DATE(混合月/年) + GEO(恒'Canada') + 1~2 分类维度 + UOM/UOM_ID/SCALAR*\* 元数据 + value REAL + row_hash**，无独立日期列。根因报告将其列为设计类非阻塞项（行动项 6）。

### 选项分析

| 方案 | 复杂度 | 可维护性 | 口径纯净风险 | 结论 |
| --- | --- | --- | --- | --- |
| 方案 X：4 个专属函数 | Med | Low（重复 4 份） | 中（每函数各自过滤易遗漏） | 否决 |
| **方案 Y：通用 StatCan cube extractor + 每表 1 配置（✅ 采纳）** | Low-Med | **High** | **低**（过滤逻辑集中） | **采纳** |
| 方案 Z：完全内联到 aggregator | Low | Low | 高 | 否决 |

### 决策

**采用通用 StatCan cube extractor**（`extractStatcanCube(config)`），输入 `{ tableName, dateCol:'REF_DATE', granularity:'monthly'|'yearly', dimCols:[...], cattleFilter?, agg? }`，从 `cattle_canada.db` 经 `getTableData('canada', tableName)`（通用 `/data/canada/{table}` 端点，已存在）抽取并归一化；**非牛品类经 `cattleFilter` 隔离**。4 张表各注册一个配置对象，复用同一函数。

### 影响

- 变更集中在 `extractors-extended.ts`（新增 1 通用函数 + 4 配置）与 `country-aggregator.ts`（注册 4 提取结果）；`ca1-ca4` 经既有通用段组件渲染。
- 5 张非牛遗留 `statcan_*`（crop_acreage/seed_crush/hog_carcass_grades/hog_stats/sheep_supply_disp）按 lead 决策保留只读、不接线（见 B.4/B.6）。
- 无破坏性 DB 操作（用户铁律：若后续 prune 须先备份至 `Data-analysis-archive`）。

---

## B.1 标题 / 状态 / 背景 / 决策（✅ 已确认）

- **标题**：ADR-004 加拿大牛类 4 表前端接线与 StatCan cube 通用抽取
- **状态**：Accepted（设计）；⏳ 含 B.6 拍板项
- **背景/决策**：见上方 ADR 块。核心取舍：**通用抽取 vs 4 专属**——选通用（4 表形态统一，降重复、易维护、与既有 `extractCanadaCropAcreage`/`extractCanadaSeedCrush` 风格一致）。

## B.2 4 表归属 S1–S5（✅ 已确认判定）

依据 `ORIGINAL_ORDER` + `createGenericCountrySections` + 数据语义（实测 schema）：

| 表 | 实测粒度/维度 | 归属段 | 理由 | 处理 |
| --- | --- | --- | --- | --- |
| `cattle_farm_meat_prod` | 年度 `YYYY`(1920-2025)，`Livestock`∈{Cattle,Calves}，value=Head/Tonnes/Kg | **S1 生产** | 农场肉类产量估计，纯牛类，时序长 | 直接出图（趋势） |
| `cattle_supply_balance` | **仅 2016 单年**，UOM='Farm operators'，`Farm_type`×`Country_of_birth` 多维，含大量非牛 | **S1 供给平衡**（单年结构卡） | 供给平衡结构，但仅 1 年 | 聚合为单年结构 + **牛类过滤**（见 B.4）；不做趋势 |
| `cattle_beef_trade` | 月度 `YYYY-MM`(2005-2024)，`Stocks_of_imported_meats`（含羊） | **S5 出口/库存** | 进口冷冻肉库存（月度） | 牛类过滤（Beef\*/Total veal） |
| `frozen_meat_stocks` | 月度 `YYYY-MM`(2005-2024)，`Type_of_meat`（含 Pork 等） | **S5 库存**（与 cattle_beef_trade 合并为「库存」卡） | 冷冻肉库存（月度） | 牛类过滤（Beef*/Veal*） |

> **重要纠正**：4 表**不覆盖 S2 养殖(inventory) / S3 屠宰(slaughter)**——那两张段由加拿大既有表 `cattle_inventory` / `canada_federal_slaughter_*` 覆盖（非本任务 4 表）。本任务 4 表填充 **S1（生产+供给平衡）+ S5（库存/贸易）**。骨架 B.2 暗示 4 表填 S2/S3/S4 是**错误**的。

## B.3 日期归一化方案（✅ 已确认，守日期归一化铁律）

**铁律**（项目记忆 / ADR 约束）：`_detect_date_column` 优先级 = 日级列 > `period_norm`(月级兜底) > 文本周期列 > 年份列；**StatCan cube 的 REF_DATE 混合月(`YYYY-MM`)/年(`YYYY`)，归一化列绝不放日级列之前**。

**本任务落地**：

- 4 表**无独立日期列**，时间键即 `REF_DATE`。
- **月级表**（`cattle_beef_trade`、`frozen_meat_stocks`）：归一化 date = `REF_DATE`（即 `YYYY-MM`），`period_norm = REF_DATE`，**不补日级**（避免新鲜度误报）。
- **年級表**（`cattle_farm_meat_prod`、`cattle_supply_balance`）：归一化 date = `REF_DATE`（即 `YYYY`），仅年份。
- 通用 extractor 以 `granularity` 参数驱动，直接把 `REF_DATE` 作为时间键；**绝不做日级填充**（参考 IBGE `period_norm` 兜底逻辑）。
- 因无日级列，`_detect_date_column` 会自然落到 `period_norm`/年份档，**不触发日级优先级**，符合铁律。

## B.4 `frozen_meat_stocks` / `cattle_beef_trade` 非牛品类隔离（✅ 已确认）

**通用 extractor 增加 `cattleFilter` 参数**（集中过滤，避免口径污染，呼应 ADR-002 类口径纯净）：

```typescript
// extractors-extended.ts — 通用 StatCan cube extractor（示意）
interface StatcanCubeConfig {
  tableName: string
  granularity: 'monthly' | 'yearly'
  dimCols: string[]
  /** 牛类过滤：保留行满足 predicate；不传=不过滤 */
  cattleFilter?: (row: Record<string, unknown>) => boolean
  /** 多维聚合：如 supply_balance 按 Farm_type 聚合 */
  agg?: { groupBy: string[]; sum: string }
}

// frozen_meat_stocks：仅牛类
const FROZEN_MEAT_CATTLE = (r: Record<string, unknown>) => /^Beef|^Veal/.test(r.Type_of_meat ?? '')

// cattle_beef_trade：仅牛类（排除 Total mutton / Total lamb）
const BEEF_TRADE_CATTLE = (r: Record<string, unknown>) =>
  /^Beef|^Total veal/.test(r.Stocks_of_imported_meats ?? '')

// cattle_supply_balance：仅牛类 Farm_type + 加拿大/全境出生
const SUPPLY_CATTLE = (r: Record<string, unknown>) =>
  /Beef cattle ranching|Dairy cattle/.test(r.Farm_type ?? '') &&
  /Canada|All countries of birth/.test(r.Country_of_birth ?? '')
```

- 隔离后牛类口径纯净；非牛（Pork/Mutton/Lamb/作物/猪禽）**不进入牛图表**。
- 5 张遗留 `statcan_*`（crop_acreage / seed_crush / hog_carcass_grades / hog_stats / sheep_supply_disp）：按 lead 决策**保留只读遗留，勿误接**。⏳ 建议加入 `fetcher.ts` 的 `SKIP_TABLES`（避免前端拉取非牛数据浪费带宽且防止误接）；DB 中不删（只读保留）。见 B.6。

## B.5 接入点（✅ 已确认）

| 接入点 | 现状 | 动作 |
| --- | --- | --- |
| `ORIGINAL_ORDER`（`use-midstream-cards.ts:53-56`） | **`ca1-ca4` 已存在** | **无需新增**（纠正骨架 B.3 假设） |
| `CANADA_CHAIN_SECTIONS`（`chain-sections.ts:387`） | 已用 `createGenericCountrySections(CANADA)` | 5 段已就绪，无需改 |
| `extractors-extended.ts`（:349/382/1663 已有 canada 提取器） | 4 表未提取 | **新增通用 `extractStatcanCube` + 4 配置** |
| `country-aggregator.ts`（:320-321 注册 CropAcreage/SeedCrush） | 4 表未注册 | **仿照注册 4 个提取结果**（如 `canadaBeefTrade`/`canadaSupplyBalance`/`canadaFarmMeatProd`/`canadaFrozenStocks`） |
| `midstream-labels.ts` | 已有 `M.CA` 等 meta | 确认/补充 `ca1-ca4` 标签（title/unit/source/频率） |
| 渲染组件 | 通用 `CountryMidstreamSection` 等 | **走通用组件，非专属 Composite**（与根因报告一致） |
| `canada_router` | `/farm-meat-production`、`/frozen-stocks`、`/supply-disposition` + 通用 `/data/canada/{table}` 均存在 | **无需新后端**；extractor 经 `getTableData('canada', table)` 消费 |

> 数据流：`canada_router`(/data) → `fetchCountryTables('canada')` 已拉全表（4 表非 SKIP）→ `country-aggregator` 调 `extractStatcanCube` → 归一化后注入 `CountryAggregatedData` → `ca1-ca4` 经通用段渲染。

## B.6 权衡与风险（✅ 已确认 + ⏳ 拍板）

**权衡**：

- **通用 vs 专属**：通用降重复/易维护，但需处理混合粒度与多维展开。采用「通用函数 + 每表配置」平衡（非纯硬编码、非纯魔法）。
- **混合粒度**：月表→`YYYY-MM`、年表→`YYYY`；通用 extractor 用 `granularity` 参数分流，不伪造日级（守铁律）。
- **多维展开**：`cattle_supply_balance` 为 `Farm_type×Country_of_birth` 多维且**仅 2016** → 用 `agg.groupBy:['Farm_type']` 聚合为单年结构卡，**不做时间序列**（避免误导）。

**风险 / 发现项**：

1. ⚠️ **`cattle_supply_balance` 仅 2016 单年**：若强做趋势图会误导。建议仅作单年结构卡 + 空态说明「数据截至 2016」；若 lead 认为价值低可降级为 `no-plan` 空态。
2. ⚠️ **`ca2` 当前错误绑定** `production.weekly`（USDA MARS，美国数据，`use-production-charts.ts:223-252`）→ 对加拿大为错误/空卡。⏳ 需重绑到加拿大周度数据或置 `db-missing` 空态（实现阶段修复，非本 ADR 阻塞）。
3. ⚠️ `cattle_beef_trade` 含羊类 → 必须 `BEEF_TRADE_CATTLE` 过滤，否则污染牛口径。
4. ⏳ **5 张 `statcan_*` 是否加入 `SKIP_TABLES`**：建议加（省带宽+防误接），但 lead 原话「保留只读遗留」可能意为保留可访问——请拍板。无论是否 SKIP，extractor 均不消费它们。

## B.7 关键文件改动清单（✅ 已确认）

| 文件 | 预期改动 | 状态 |
| --- | --- | --- |
| `src/utils/cattle-global/extractors-extended.ts` | 新增 `extractStatcanCube(config)` 通用函数 + 4 个配置（frozen_meat_stocks/cattle_beef_trade/cattle_supply_balance/cattle_farm_meat_prod），含 `cattleFilter` 牛类隔离 | ✅ 可落地 |
| `src/utils/cattle-global/country-aggregator.ts` | 仿 :320-321 注册 4 个提取结果到 `CountryAggregatedData`（如 `canadaBeefTrade` 等） | ✅ 可落地 |
| `src/utils/cattle-global/midstream-labels.ts` | 确认 `ca1-ca4` 标签（title/unit/source=`StatCan`/频率）；补 S1 生产卡标签 | ✅ 可落地 |
| `src/utils/cattle-global/fetcher.ts` | ⏳ 建议将 5 张 `statcan_*` 加入 `SKIP_TABLES`（待 B.6 拍板） | ⏳ 拍板后 |
| `src/views/.../composables/use-*.ts`（ca1-ca4） | 确认 `ca1-ca4` 消费新聚合字段；`ca2` 重绑/置空（见 B.6 风险2） | ✅/⏳ |
| 后端 `canada_router.py` | **无需改动**（端点已存在） | ✅ 无需 |

> ADR-003：extractor 内部遍历行为用 `any` 行时，须按既有规范在行首加 `// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界（ADR-003）`（参考 `use-midstream-shared.ts:18` 写法），不得裸写 `any`。

## B.8 验收标准 checklist

- [ ] `extractStatcanCube` 通用函数落地，`fetcher`/`aggregator` 注册 4 表，eslint 0 error（any 均带 eslint-disable）
- [ ] 月级表 date=`YYYY-MM`、年表 date=`YYYY`；**无日级伪造**（日期归一化铁律）
- [ ] `frozen_meat_stocks` 仅含 `Beef*`/`Veal*`；`cattle_beef_trade` 仅含 `Beef*`/`Total veal`；非牛类不出现在牛图表
- [ ] `cattle_supply_balance` 仅 2016 → 渲染为单年结构卡（聚合牛类 Farm_type），无趋势误导
- [ ] `ca1-ca4` 经通用 `createGenericCountrySections` 渲染（非专属 Composite）
- [ ] `ORIGINAL_ORDER` 含 `ca1-ca4`（已存在），`midstream-labels` 标签完整
- [ ] 5 张 `statcan_*` 未被误接（⏳ SKIP_TABLES 拍板后验证）
- [ ] 后端 `canada_router` 未改；前端经 `/data/canada/{table}` 消费
- [ ] ⏳ lead 就 B.6 拍板项（supply*balance 单年处理 / ca2 重绑 / statcan*\* SKIP）签字

---

## 1. 已确认决策 vs 仍需拍板 — 总览

### ✅ 已确认（可直接落地）

- A.1 Section→指标映射（S2=inventory/S3=slaughter/S4=price+futures/S5=trade+imports）
- A.2 FAOSTAT 过滤器写法（`'fao'`/`fao_prices`/`area`/`Republic of Korea`，纠骨架误写）
- A.3 复用 `badge`+`CountryEmptyState` 做口径徽标与空态（无新组件）
- A.4 降级策略（cross-source/db-missing 空态，守 SILENT-ZERO-GUARD）
- B.1/B.2 4 表归属（S1 生产+供给平衡 / S5 库存+贸易；不覆盖 S2/S3）
- B.3 日期归一化（月→YYYY-MM / 年→YYYY，不伪造日级）
- B.4 非牛隔离（`cattleFilter` 集中过滤）
- B.5 接入点（`ca1-ca4` 已存在、走通用组件、后端无需改）

### ⏳ 仍需主理人 / lead 拍板

- **A.6**：韩国 FAOSTAT 数据缺失根因决策（A 重纳 FAO / B 接 KREI / **C 接受空态(默认)**）
- **A.6**：`production`(FAOSTAT) 无专属段，归属拍板
- **B.6**：`cattle_supply_balance` 仅 2016 单年——结构卡 vs 降级空态
- **B.6**：`ca2` 错误绑定 `production.weekly`(US MARS) 修复责任
- **B.6**：5 张 `statcan_*` 是否加入 `SKIP_TABLES`

> 默认推荐：所有 ⏳ 项在无 lead 异议时按文中「默认推荐」执行（韩国走 C 接受空态；supply*balance 单年结构卡；statcan*\* 加 SKIP_TABLES），均不阻塞当前出图，符合根因报告「0 阻塞项」。
