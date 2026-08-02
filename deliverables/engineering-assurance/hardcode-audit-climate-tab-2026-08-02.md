# 气候Tab 硬编码全面审计报告

**日期**：2026-08-02
**工作流**：综合审计（自定义）
**参与成员**：Cody（代码审查师）×2、Archi（系统架构师）

---

## 📌 TL;DR（执行摘要）

- **整体结论**：气候Tab核心数据管道和图表渲染**完全数据驱动**，不会阻碍最新数据反映到图表。但发现 7 个需要修复的问题（3严重+4高），另有 11 个低风险项。
- **严重度分布**：🔴严重 3 项 / 🟠高 4 项 / 🟡中 5 项 / 🟢低 3 项
- **阻塞/非阻塞**：无阻塞项，所有问题均为"随时间推移逐渐暴露"类，当前功能正常
- **updateFrequency 字段**：基本正确，但发现 2 个前后端不一致（ONI频率描述、pastureDrought缺失FREQUENCY_MAP条目）

---

## 🎯 核心结论卡片

| 项目 | 内容 |
|------|------|
| 整体评级 | 🟡 有条件通过 |
| 阻塞项数量 | 0 |
| 关键行动项 | 7 条 |
| 建议下一步 | 优先修复 NDVI end_year 钳制 + _TABLES 同步 + SOI 阈值统一，其余可逐步处理 |

---

## 🔴 严重问题（3 项 — 随时间推移会失效）

### HC-S01: NDVI 增量模式 end_year 被过度钳制，跨年后无法获取新数据

**来源**：Archi（HC-02）

**文件**：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/pasture_ndvi_adapter.py` 第 139-144 行

**问题**：
```python
current_year = datetime.now().year
end_year = current_year
if current_year - start_year <= 1:
    end_year = start_year
```
当增量模式下 `start_year` 追到当前年份（如 2026），`end_year = start_year`（即 2026）。但如果 NASA POWER API 的月度数据有 2-4 个月延迟，请求当前年份可能返回空数据。更重要的是，如果数据追到 2025（去年），`current_year - start_year = 1`，`end_year` 也被设为 `start_year`，意味着**永远无法请求到 2026 年的新数据**。

**影响**：Pasture NDVI 数据已停在 2025-12。即使 NASA POWER 后续发布了 2026 年数据，增量模式也无法获取。

**建议修复**：
```python
# 始终使用 current_year 作为 end_year，让 NASA POWER 自己返回可用数据
# 422 回退逻辑已经处理了超出范围的情况
end_year = current_year
```

---

### HC-S02: climate_collector.py 的 `_TABLES` 列表可能与 `CLIMATE_INDICES` 不同步

**来源**：Cody-2（#7）

**文件**：`backend/src/apps/crawler/cattle_global/infrastructure/collectors/climate_collector.py` 第 28-61 行

**问题**：采集器声明了 `_TABLES` 列表用于增量同步到目标 DB。如果 `climate_adapter.py` 中新增了数据源但 `_TABLES` 未同步更新，新数据将只存在于源 DB 而不进入目标 DB，**前端永远无法获取**。此外：
- `pastureDrought` 在 `CLIMATE_META` 中有条目，但 `FREQUENCY_MAP` 中没有对应配置
- `pastureWeather125` 和 `nassPastureCondition` 在 `EMPTY_CLIMATE` 中存在，但 `CLIMATE_META` 中无元数据条目

**影响**：新增数据源可能被静默忽略，前后端数据不一致。

**建议修复**：
1. 将 `_TABLES` 改为从 `CLIMATE_INDICES` 动态生成，确保自动同步
2. 补充 `pastureDrought` 的 `FREQUENCY_MAP` 条目（建议 `monthly_early`：每月 3-7 号）
3. 确认 `pastureWeather125` / `nassPastureCondition` 是否需要 `CLIMATE_META` 条目

---

### HC-S03: SOI 阈值前后端不一致（±7 vs ±8）

**来源**：Cody-2（#12）

**文件**：
- `src/utils/cattle-global/climate/climate-signals.ts` 第 147 行：`soiSupport = latestSoi < -7 ? 'El Niño' : latestSoi > 7 ? 'La Niña' : null`
- `src/views/market-analysis/cattle-global/components/climate/EnsoPhaseCard.vue`：使用 `±8` 作为 SOI 阈值

**问题**：同一指标的两个判断逻辑使用了不同的阈值，可能导致气候信号诊断与 ENSO 相位卡片展示的结论矛盾。

**影响**：用户看到的 ENSO 状态可能与诊断器输出不一致。

**建议修复**：统一为 BOM 官方标准 `±7`（或 NOAA 标准 `±8`），并在代码中添加注释说明来源。

---

## 🟠 高优先级（4 项）

### HC-H01: 历史 ENSO 事件库 `ANALOG_EVENT_META` 未包含 2024-2025 年最新事件

**来源**：Cody-1（#1）+ Cody-2（#6）— 合并

**文件**：`src/utils/cattle-global/climate/climate-signals.ts` 第 483-533 行

**问题**：`ANALOG_EVENT_META` 硬编码了 7 个历史 ENSO 事件，止于 2023-24 厄尔尼诺。`computeAnalogMatches()` 的 Top3 始终限于这 7 个固定事件。2025 年之后的新 ENSO 事件无法被纳入类比匹配池。

**建议修复**：
- **方案 A（推荐）**：将 `ANALOG_EVENT_META` 移至后端数据库，前端通过 API 动态获取
- **方案 B（快速）**：每季度 Review 并手动更新事件库

---

### HC-H02: IOD 周度数据新鲜度判断使用固定 7 天阈值，缺少回退警告

**来源**：Cody-2（#2）

**文件**：`src/utils/cattle-global/climate/climate-signals.ts` 第 249-250 行

**问题**：`const sevenDaysAgo = new Date(now.getTime() - 7 * 24 * 60 * 60 * 1000)`。当 BOM 周度数据超过 7 天未更新时，整个 IOD 诊断静默回退到更慢的 CPC 月度数据，用户无从知晓。

**建议修复**：在回退时添加 `console.warn` 或在 UI 上显示数据延迟提示（如 "BOM 周度数据已延迟，当前使用 CPC 月度数据"）。

---

### HC-H03: 占位符过滤集合 `_CLIMATE_PLACEHOLDERS` 可能不完整

**来源**：Cody-2（#3）

**文件**：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/climate_adapter.py` 第 379-395 行

**问题**：当前占位符集合包含 13 个已知值，但如果 NOAA 引入新的占位符（如 `-99999` 或 `NaN` 字符串），占位符会穿透过滤写入数据库。GISTEMP 的 `"***"`, `"****"`, `"NaN"` 已在 CSV 解析层处理，但数值型占位符的兜底不足。

**建议修复**：增加对字符串 `"NaN"`、`"***"` 以及极端值 `abs(v) > 10000` 的兜底过滤。

---

### HC-H04: GRACE CSV 文件名包含截止日期，旧文件阻止数据更新

**来源**：Archi（HC-11）

**文件**：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/grace_adapter.py` 第 50-60 行

**问题**：CSV 文件名 `GRCTellus.JPL.200204_202501.GLOBAL.RL06.1M.MSCNv03CRI.csv` 包含截止日期 `202501`。如果该 CSV 文件存在于 `data/grace/` 目录，代码会优先使用 CSV 解析，导致 2025-01 之后的数据无法获取。

**建议修复**：在 CSV 解析后检查最新数据日期，如果超过 N 个月，自动切换到模拟模式补充新数据；或删除过期的 CSV 文件。

---

## 🟡 中等（5 项）

| # | 来源 | 文件:行 | 问题 | 建议 |
|---|------|---------|------|------|
| M01 | Cody-1(#2)+Cody-2(#1) | `echarts/heatmap.ts:42` | 日历热力图兜底范围硬编码 `['2000', '2030']` | 改为动态计算：`[String(new Date().getFullYear()-30), String(new Date().getFullYear()+5)]` |
| M02 | Cody-2(#4) | `climate-base.ts:812-813` | GISTEMP 年度数据：未结束年份被静默跳过 | 当前年份即使无全年均值也显示，tooltip 标注"数据不完整" |
| M03 | Cody-2(#5) | `climate-signals.ts:258-259` | IOD 活动季判断使用固定月份 5-11 | 提取为常量 `IOD_ACTIVE_SEASON = [5, 11]` 并加注释来源 |
| M04 | Cody-2(#9) | `use-mjo-phase-data.ts:61-63` | MJO 相位图硬编码 90 天回溯窗口 | 改为"最近 N 个点"或动态窗口 |
| M05 | Cody-2(#10) | `climate-signals.ts:54` | ENSO 连续季度判定 `>=5` 硬编码 | 提取为 `ENSO_MIN_CONSECUTIVE_QUARTERS = 5` |

---

## 🟢 低风险（3 项）

| # | 来源 | 文件:行 | 问题 | 建议 |
|---|------|---------|------|------|
| L01 | Cody-1(#3)+Cody-2(#8) | `climate-base.ts:517-519` | JSDoc 写 `1948~2026` 年份范围，与实现不一致 | 删除具体年份，改为"拉全量数据（无日期过滤）" |
| L02 | Cody-2(#13) | `DecadalSection.vue:172` | X轴标签间隔硬编码 `% 10`，数据少时无标签 | 动态调整间隔或设置最小标签数 |
| L03 | Cody-2(#14) | `OverviewSection.vue:190-199` | MJO_PHASE_LABELS 三处重复定义 | 统一为单一定义来源 |

---

## ✅ 做得好的地方（确认无硬编码）

经三方交叉验证，以下方面确认**完全数据驱动**，不存在阻碍最新数据的硬编码：

| 模块 | 验证结果 | 验证来源 |
|------|---------|---------|
| `aggregateClimateData()` 数据聚合 | 动态获取表名列表，`dateRange` 参数过滤，无硬编码年份范围 | Cody-1 + Cody-2 |
| `buildMonthlyHeatmap` / `buildSignedBarChart` 等图表构建器 | 从数据动态提取 years/min/max/dates，ECharts 坐标轴无硬编码 min/max | Cody-1 + Cody-2 |
| `computeEnsoDiagnosis` / `computeIodDiagnosis` / `computeMjoDiagnosis` | 全部从 `ClimateData` 实时计算，不依赖硬编码年份判断 | Cody-1 + Cody-2 |
| `computeIodDiagnosis` 活动季判定 | 使用 `new Date()` 获取当前月份，`isActiveSeason` 动态判断 | Cody-1 |
| 后端所有适配器年份范围 | 使用 `datetime.now().year` 动态获取，无 `range(1950, 2025)` 类硬编码 | Archi |
| `should_skip` / `FREQUENCY_MAP` 跨年/跨月边界 | 正确处理 `last_fetch_date.year == now.year` 条件 | Archi |
| `fetch_state` 标记逻辑 | 使用 `INSERT OR REPLACE`，无永久标记问题 | Archi |
| 所有 Section Vue 组件 | 通过 props 接收数据，不自行为硬编码日期/年份判断 | Cody-1 |
| `climate-extra-aggregator.ts` 7 个 extractor | 完全数据驱动，无硬编码 | Cody-1 |
| GISTEMP CSV 解析 | 正确处理 `"***"`, `"****"`, `"NaN"` 等缺测标记 | Cody-2 |
| `fetchAllPages` 分页 | `pageSize=50000` 确保大表不被截断 | Cody-2 |
| `computeIodDiagnosis` 数据源 fallback | 周度/月度数据源自动回退逻辑 | Cody-2 |

---

## 📊 updateFrequency 字段核查

对 CLIMATE_META 中 31 个 `updateFrequency` 与后端 `FREQUENCY_MAP` 的交叉验证：

| 状态 | 数量 | 详情 |
|------|------|------|
| ✅ 一致 | 27 | 前后端频率描述匹配 |
| ⚠️ 描述差异 | 1 | ONI：前端写"每季度"但后端 `monthly_fast` 按月检查。功能正确（季度数据按月拉取不会遗漏），但描述可优化为"每月检查，实际每季度更新" |
| ⚠️ 延迟差异 | 1 | MJO RMM：前端写"~40天延迟"但后端 `daily` 每天拉。功能正确（每天拉不会遗漏），但描述暗示用户需要等40天才能看到数据 |
| 🔴 缺失 | 1 | `pastureDrought`：CLIMATE_META 有条目，但 `FREQUENCY_MAP` 无对应配置 |
| 🟡 缺失 | 2 | `pastureWeather125` / `nassPastureCondition`：`EMPTY_CLIMATE` 中有但 `CLIMATE_META` 无元数据条目 |

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
|---|------|---------|--------|---------|
| 1 | 修复 NDVI end_year 钳制逻辑（pasture_ndvi_adapter.py:142） | 后端 | P0 | 立即 |
| 2 | _TABLES 改为从 CLIMATE_INDICES 动态生成 + 补 pastureDrought 的 FREQUENCY_MAP | 后端 | P0 | 立即 |
| 3 | 统一 SOI 阈值（climate-signals.ts:147 vs EnsoPhaseCard.vue） | 前端 | P0 | 立即 |
| 4 | ANALOG_EVENT_META 后端化（从数据库加载 ENSO 事件库） | 全栈 | P1 | 本月 |
| 5 | IOD 7天回退添加用户可见警告 | 前端 | P1 | 本月 |
| 6 | 占位符过滤增加极端值兜底（abs(v) > 10000） | 后端 | P1 | 本月 |
| 7 | GRACE CSV 过期检测 + 自动回退模拟模式 | 后端 | P2 | 下月 |

---

## ⚠️ 待完善 / 已知局限

- 本次审计覆盖了前端 12 个 Vue 组件 + 6 个工具文件 + 后端 10 个适配器，但未覆盖 E2E 测试和数据一致性验证
- updateFrequency 字段基于 NOAA/BOM/NASA 的**历史**发布规律，如果数据源变更发布策略，需人工更新
- 领域知识硬编码（IOD 活动季 5-11 月、ENSO 5 季度标准等）基于当前气候科学共识，不排除未来调整
- `MJO_PHASE_LABELS` 三处重复定义属于技术债，本次未纳入修复范围

---

## 📚 数据来源 & 成员产出索引

- Archi（系统架构师）后端采集器扫描：发现 12 项（含 NDVI end_year 钳制、GRACE CSV 过期等）
- Cody-1（代码审查师）前端组件扫描：发现 7 项（含 ANALOG_EVENT_META、heatmap fallback 等）
- Cody-2（代码审查师）全链路+updateFrequency 核查：发现 15 项（含占位符过滤、_TABLES 同步、SOI 阈值不一致、updateFrequency 交叉验证等）

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
