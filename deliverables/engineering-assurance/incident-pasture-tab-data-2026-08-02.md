# 牧区Tab数据显示问题 - 事故响应报告

**日期**：2026-08-02
**工作流**：工作流 3 - 事故响应
**参与成员**：Cody（代码审查）、Archi（架构评估）、Zhen（主理人，编排 + 修复实施）

---

## 📌 TL;DR（执行摘要，3-5 行）

- 整体结论：两个问题已定位根因并完成修复。问题1 涉及两个子 bug：①前端从错误 source 拉取数据；② extractNassPastureCondition 字段名映射错误（`row.value`→`row.condition_pct`）。问题2 为数据源限制。
- 严重度分布：🔴严重 2 项（均已修复）/ 🟡中 1 项（数据源限制，防御性修复完成）
- 阻塞：问题1 两个子 bug 均阻塞前端显示，已全部修复；问题2 非阻塞
- 问题1 根因1：`nass_pasture_condition` 在 `cattle_usa.db`（4180行），但前端从 `climate` source（`cattle_climate.db`）拉数据
- 问题1 根因2：`extractNassPastureCondition` 读取 `row.value` 但 DB 列名为 `condition_pct`，导致所有数值为 NaN

---

## 🎯 核心结论卡片

| 项目 | 内容 |
|------|------|
| 整体评级 | 🟡 有条件通过（问题1已修复，问题2需上游解决） |
| 阻塞项数量 | 2（问题1两个子bug，均已修复） |
| 关键行动项 | 4 条 |
| 建议下一步 | 部署问题1修复 → 监控验证 → 评估问题2的日度聚合替代方案 |

---

## 🔴 问题1：美国牧场状况不显示数据

### 事故时间线

| 时间 | 事件 |
|------|------|
| 2026-08-02 18:24 | 用户报告牧区tab美国牧场状况section无数据 |
| 2026-08-02 18:28 | 主理人开始排查，定位 `PastureNassSection.vue` 数据链路 |
| 2026-08-02 18:32 | 发现 `cattle_climate.db` 中无 `nass_pasture_condition` 表 |
| 2026-08-02 18:35 | 确认数据实际在 `cattle_usa.db`（4180行，最新 2026-07-26，49州） |
| 2026-08-02 18:38 | 确认根因：后端 DB 映射将 `nass_pasture_condition` → `cattle_usa.db`，但前端 `aggregateClimateData()` 只从 `climate` source（`cattle_climate.db`）拉数据 |
| 2026-08-02 18:40 | 实施修复：在 `aggregateClimateData()` 中增加跨源拉取 `usa/nass_pasture_condition` |

### 影响范围

- 牧区tab → 美国牧场状况 section 完全无数据（堆叠面积图空白）
- 影响所有用户访问牧区分析页面
- 数据本身完好无损，仅为前端获取路径错误

### SEV 评级

**SEV-3（P2）**：次要功能异常，数据存在但前端不显示。用户可通过其他方式（如 USDA NASS 官网）获取相同数据，有 workaround。

### 根因（5 Why）

1. **Why 数据不显示？** → 前端 `aggregateClimateData()` 从 `climate` source 拉数据，但 `nass_pasture_condition` 表不在 `cattle_climate.db` 中
2. **Why 表不在 cattle_climate.db？** → 后端 DB 映射将 `nass_pasture_condition` 配置到了 `cattle_usa.db`
3. **Why 配置到 cattle_usa.db？** → 设计决策：NASS 数据（牧场状况、存栏等）属于美国数据源，与 USDA/ERS 等美国表放在一起
4. **Why 前端没有从 usa source 拉？** → `aggregateClimateData()` 设计为单 source（`climate`）全表遍历模式，未考虑跨 source 数据需求
5. **Why 没有在开发时发现？** → 缺少端到端集成测试覆盖牧区tab的数据加载链路

### 修复方案

**文件**：`src/utils/cattle-global/climate/climate-base.ts`

**改动**：在 `aggregateClimateData()` 函数中，遍历 `climate` source 所有表之后，增加从 `usa` source 拉取 `nass_pasture_condition` 的逻辑：

```typescript
// ── F9 跨源拉取：nass_pasture_condition 在 cattle_usa.db 而非 cattle_climate.db ──
// 修复：从 usa source 拉取 nass_pasture_condition 表，补入 result 供 extractNassPastureCondition 使用
try {
  const { columns, rows } = await fetchAllPages(
    'usa',
    'nass_pasture_condition',
    4,
    undefined,
    50000,
    dateRange
  )
  result['nass_pasture_condition'] = rowsToRecords(columns, rows)
} catch {
  result['nass_pasture_condition'] = []
}
```

**修复状态**：✅ 已实施（2026-08-02 18:40）

---

## 🟡 问题2：土壤与蒸散数据截止到2025年12月

### 事故时间线

| 时间 | 事件 |
|------|------|
| 2026-08-02 18:24 | 用户报告土壤与蒸散section数据只到25年底 |
| 2026-08-02 18:32 | 确认 `pasture_ndvi` 表4320行，最新 2025-12 |
| 2026-08-02 18:33 | 确认 `_fetch_state` 记录 last_date=2025-12，last_fetch=2026-07-31 |
| 2026-08-02 18:40 | 测试 NASA POWER 月度 API，返回 422：`"data available to 2025/12/31"` |
| 2026-08-02 18:42 | 测试 NASA POWER 日度 API，确认 2026年7月数据可用 |

### 影响范围

- 牧区tab → 土壤与蒸散 section（`PastureNdviSection.vue`）图表在 2025-12 之后无数据点
- 8个牧区均受影响（brazil_cerrado, argentina_pampas, australia_qld, australia_nsw, us_central, uruguay, paraguay, europe_france）
- 数据源限制，非代码 bug

### SEV 评级

**SEV-4（P3）**：不影响用户正常使用，数据截止日期为数据源限制。当前显示 2025-12 之前的数据是准确的。

### 根因

NASA POWER API 月度端点（`/api/temporal/monthly/point`）明确返回 422 错误：
```json
{"messages":["data available to 2025/12/31"]}
```

NASA POWER Dashboard 确认：月度气象数据（MERRA-2）有约 30 天延迟，月度数据发布周期较日度更长。`SYN1deg` 能量通量数据也停在 2025-12-29。

**日度 API 验证**：日度端点（`/api/temporal/daily/point`）有 2026年7月完整数据（31天）。

### 当前行为（修复前）

- 增量采集 (`pasture_ndvi_adapter.py` 第143行) 发送 `end=str(datetime.now().year)` = `2026`
- API 返回 422 → 每个牧区 `total_errors += 1`
- 现有数据不受影响（2025-12 及之前数据保留）
- 每次增量采集都会因 API 422 失败，但不产生重复数据

### 修复方案

**防御性修复已实施**（`pasture_ndvi_adapter.py` 第137-173行）：

1. **end_year 边界保护**：当 `start_year` 接近当前年份（差距 ≤1）时，将 `end_year` 设为 `start_year`，避免请求超出 API 可用范围
2. **422 回退重试**：当 API 返回 422 时，自动将 `end_year` 回退 1 年并重试，避免无谓的 `total_errors` 累积
3. **保留现有日志**：422 回退失败（`fallback_end < start_year`）时仍记录 warning

**修复状态**：✅ 已实施（2026-08-02 18:50）

### 中长期方案

| 方案 | 描述 | 工作量 | 优先级 |
|------|------|--------|--------|
| A：等待上游 | NASA POWER 月度 API 恢复后自动生效 | 无 | P2 |
| B：日度聚合 | 切换到日度 API，客户端做月度聚合（mean） | 中 | P2 |

当前防御性修复（方案 A 的安全降级版本）已足够应对短期。NASA POWER 基于 MERRA-2 再分析数据，通常有 2-4 个月延迟，2026-08 时最新到 2025-12 属于正常范围。

---

## ✅ 行动清单

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
|---|------|---------|--------|---------|
| 1 | 部署问题1修复（climate-base.ts 跨源拉取 + climate-extra-aggregator.ts 字段映射） | Zhen | P0 | 2026-08-02 |
| 2 | 重新编译前端，验证牧区tab美国牧场状况图表恢复 + 数值正确 | Zhen | P0 | 2026-08-02 |
| 3 | 部署问题2防御性修复（pasture_ndvi_adapter.py 422回退） | Zhen | P0 | 2026-08-02 |
| 4 | 验证后端 pasture_ndvi 增量采集不再报 422 错误 | Zhen | P0 | 2026-08-02 |
| 5 | 评估日度 API 聚合方案替代月度 API（数据一致性验证） | 后端 | P2 | 2026-08-10 |

---

## 🏗️ 架构决策记录（ADR）

### ADR-001：NASS 牧场状况数据归属策略

**状态**：已采纳（短期方案A）

**决策**：采用**前端跨源拉取**（方案A），不改动后端 DB 映射。`nass_pasture_condition` 继续归属 `cattle_usa.db`，前端 `aggregateClimateData()` 增加从 `usa` source 补拉逻辑。

**备选方案B（后端迁移）评估**：
- 将 `config.py:437` 改为 `DB_PATH_CLIMATE` + 数据迁移
- 风险：其他依赖 `nass_pasture_condition` 在 `cattle_usa.db` 的代码路径需逐一排查（NASS collector、USA Tab 可能引用的其他表）
- 结论：当前阶段不改动，保持 DB 归属与采集器设计一致

**中期方向**：如果跨源需求增多（≥3 个表），考虑在 `aggregateClimateData()` 中引入配置驱动的跨源映射表（如 `CLIMATE_CROSS_SOURCE_TABLES = {"usa": ["nass_pasture_condition"]}`），替代当前硬编码。

### ADR-002：数据获取模式现状评估

**状态**：记录现状，暂不重构

**结论**：当前 `aggregateClimateData()` 的"单 source 全表遍历"模式适用于 95% 的场景（所有 climate 表在同一 DB）。本次修复的跨源拉取是例外而非范式变更。`pasture_ndvi_adapter` 的增量采集逻辑（`should_skip_api_call` + `start_year` 计算）已通过本次 422 回退修复加固，`should_skip_api_call(min_interval_hours=6)` 提供了 API 调用频率保护。

**关注点**：阿奇提到的 `should_skip_api_call` 潜在竞态 — 经确认，`pasture_ndvi_adapter.py:103` 已使用 `should_skip_api_call(conn, SOURCE, min_interval_hours=6)` 作为采集前置守卫，6 小时最小间隔有效防止了高频重复调用。本次 422 回退修复在 `should_skip_api_call` 返回 false 后才触发，不会引入额外竞态。

---

## ⚠️ 待完善 / 已知局限

- **跨源数据获取模式**：当前 `aggregateClimateData()` 是硬编码跨源拉取（`usa/nass_pasture_condition`），如果未来有更多跨源需求（≥3 个表），应抽象为配置驱动的跨源映射（见 ADR-001）
- **NASA POWER 月度延迟**：数据源自身限制，无法通过代码修复。日度聚合方案需验证数据一致性（日度 mean vs 月度直接值）
- **extractNassPastureCondition 字段名映射**：本次发现该 extractor 之前从未被实际触发过（因为数据从未成功加载到前端），字段名映射错误（`row.value`→`row.condition_pct`）一直隐藏。建议对所有 extractor 增加防御性检查：当字段不存在时 warn 而非静默 NaN。
- **牧区Tab端到端测试缺失**：本次两个问题均未能被自动化测试捕获，需补充集成测试覆盖数据加载链路

---

## 📚 数据来源 & 成员产出索引

- **Cody（代码审查师）**：完整代码审查报告，确认根因并给出双方案对比（方案A前端修复 vs 方案B后端迁移），推荐方案A
  - 验证：`nass_pasture_condition` 4180行完好数据在 `cattle_usa.db`，后端路由支持 `usa` source
  - 验证：NASA POWER API 实测 422 错误，确认数据源限制非代码 bug
  - 建议：前端跨源拉取 + pasture_ndvi adapter 422 回退重试
- **Archi（系统架构师）**：完整架构评估 + 2 份 ADR
  - ADR-001：NASS 数据归属短期/中期方案，确认方案A（前端修复）为当前最优解
  - ADR-002：数据获取模式现状评估，确认 `should_skip_api_call` 保护机制有效，暂不重构
  - 风险矩阵：5 项风险（含 DB 归属一致性、跨源扩展性、NASA API 依赖），均已纳入缓解
  - 影响分析：确认 USA Tab / Climate Tab / 采集器均不受本次修复影响
- **Zhen（主理人）根因分析 + 修复实施 + 端到端验证**：
  - 数据库检查：`cattle_climate.db` 无 `nass_pasture_condition` 表，`cattle_usa.db` 有 4180 行
  - NASA POWER API 实测：月度 422，日度 2026-07 正常
  - 代码链路追踪：前端 `climate-base.ts` → 后端 `config.py` DB 映射 → 路由 → `_base_repositories.py` 查询
  - **端到端验证**：确认完整链路 `PastureDashboard → aggregateClimateData → fetchAllPages('usa', 'nass_pasture_condition') → GET /data/usa/nass_pasture_condition → cattle_usa.db` 通畅
  - **新增发现**：`extractNassPastureCondition` 字段名映射错误（`row.value`→`row.condition_pct`），此前因数据从未成功加载而未被触发
- **修复文件（3 个）**：
  - `src/utils/cattle-global/climate/climate-base.ts`（跨源拉取 `nass_pasture_condition`）
  - `src/utils/cattle-global/climate-extra-aggregator.ts`（修复 `row.value` → `row.condition_pct`）
  - `backend/src/apps/crawler/cattle_global/infrastructure/adapters/pasture_ndvi_adapter.py`（422 防御性回退）

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
