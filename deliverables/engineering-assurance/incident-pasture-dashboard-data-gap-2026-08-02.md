# 牧区 Dashboard 数据断供 & NASS 图表不显示 — 综合排查报告

**日期**：2026-08-02
**工作流**：工作流 3 — 事故响应（混合工作流 1 代码审查）
**参与成员**：Cody（代码审查师）、Archi（系统架构师）、Rex（SRE 工程师）

---

## 📌 TL;DR（执行摘要，3-5 行）

- 用户报告牧区 Dashboard 两个问题：(A) 土壤湿度/蒸散/温度图表只到 2025-12；(B) 牧场状况评级分布图不显示任何数据。
- (A) 根因：`pasture_ndvi` 表数据来自 NASA POWER **月度端点**（6-8 月滞后），不是代码 bug。替代方案：切换到 `gee_ndvi` 日度数据（最新 2026-07-30）。
- (B) 根因：`extractNassPastureCondition` 透传 `"PCT EXCELLENT"` 格式的 `conditionClass`，前端 `CONDITION_CLASSES` 期望 `"EXCELLENT"` 格式，Map 查找永远 miss。
- 严重度分布：🔴严重 1 项 / 🟠高 2 项 / 🟡中 3 项 / 🟢低 0 项
- 阻塞：问题 (B) 为阻断性 bug（图表完全不可用），问题 (A) 为数据源滞后（用户体验严重受损）

---

## 🎯 核心结论卡片

| 项目 | 内容 |
|------|------|
| 整体评级 | 🔴 不通过 — NASS 图表阻断性 bug + NDVI 数据 8 月滞后 |
| 阻塞项数量 | 2（NASS conditionClass 不匹配、NDVI 数据断供） |
| 关键行动项 | 4 条 |
| 建议下一步 | P0 先修 NASS 字段映射 + NDVI 切 gee_ndvi 数据源 |

---

## 问题 A：土壤湿度/蒸散/温度图表只到 2025-12

### 🔍 数据流分析

```
NASA POWER API (月度端点)
  → pasture_ndvi_adapter.py (调用参数 GWETPROF,EVLAND,T2M)
    → pasture_ndvi 表 (cattle_climate.db)
      → climate-extra-aggregator.ts → extractPastureNdvi()
        → PastureNdviSection.vue (三张图表)
```

### 根因

**不是代码 bug，是 NASA POWER 月度端点固有滞后。**

- NASA POWER API 月度数据 (`/api/temporal/monthly/point`) 的 GWETPROF 参数有 **6-8 个月处理滞后**
- 适配器逻辑正确：当 `end=2026` 时 NASA 返回 HTTP 422 → 适配器回退到 `end=2025` → 拿到 2025-12 数据
- 实测确认：请求 `start=2025&end=2026` 返回 HTTP 422，`start=2025&end=2025` 返回 2025-01~12

### 用户体验影响（Archi 评定：🔴 高）

| 维度 | 影响 |
|------|------|
| 数据新鲜度 | 图表最新数据 2025-12，距今 8 个月空白 |
| 用户信任 | 打开 Dashboard 看到半年前数据——信任度严重受损 |
| 同页不一致 | 同页温度与热应激到 2026-08，GEE NDVI 到 2026-07-30，唯独土壤与蒸散停在 2025-12 |
| 前端误导 | meta 声明 `source: "ERA5-Land / Copernicus"` 实际是 NASA POWER；声明 `updateFrequency: "滞后2-3个月"` 实际滞后 6-8 个月 |

### 替代方案评估

| 方案 | 复杂度 | 数据新鲜度 | 推荐度 |
|------|--------|-----------|--------|
| **B: 切换到 gee_ndvi** (改前端 aggregator) | 低 | 高 (日度→月度聚合) | ⭐⭐⭐⭐⭐ |
| A: 换 NASA POWER 日度端点 (改适配器) | 中 | 高 | ⭐⭐ |
| C: 切换到 pasture_weather_monthly | 中 | 高 (仅温度) | ⭐ |
| D: 不做改变 | 无 | 低 (永久滞后) | ❌ |

**推荐方案 B**：`gee_ndvi` 表已包含 `soil_moisture, evapotranspiration, temperature` 三个字段（日度，到 2026-07-30），与 `pasture_ndvi` 完全对应。只需修改前端 aggregator 按月聚合 `gee_ndvi` 数据即可，已有 API 端点 `/api/v1/cattle-global/gee-ndvi/series`。

### Meta 信息不一致（技术债）

| 文件:行 | 声明值 | 实际值 | 偏差 |
|---------|--------|--------|------|
| `PastureNdviSection.vue:61` | source: "ERA5-Land / Copernicus" | NASA POWER API | **完全错误** |
| `PastureNdviSection.vue:62` | updateFrequency: "每月5-10号（滞后2-3个月）" | 滞后 6-8 个月 | 2-3x 偏差 |
| `climate-base.ts:382` | source: "MODIS / ERA5" | NASA POWER | **既不是 MODIS 也不是 ERA5** |

---

## 问题 B：牧场状况评级分布图不显示任何数据

### 🔍 数据流分析

```
NASS Quick Stats API
  → nass_pasture_crop_adapter.py
    → nass_pasture_condition 表 (cattle_usa.db, 4180行, 最新 2026-07-26)
      → climate-extra-aggregator.ts → extractNassPastureCondition()
        → PastureNassSection.vue → 图表（不显示！）
```

### 精确根因（Cody 审查结论）

| 层 | 文件:行 | 实际值 | 期望值 |
|---|---------|--------|--------|
| 数据库 | `nass_pasture_condition.condition_class` | `PCT EXCELLENT`, `PCT GOOD`, `PCT FAIR`, `PCT POOR`, `PCT VERY POOR` | — |
| 聚合器（透传） | `climate-extra-aggregator.ts:171` | 同上（不做任何转换） | 应转换为 `EXCELLENT`, `GOOD`, `FAIR`, `POOR`, `VERY_POOR` |
| 前端常量 | `PastureNassSection.vue:96` | `['EXCELLENT', 'GOOD', 'FAIR', 'POOR', 'VERY_POOR']` | — |

**核心代码路径**：
1. `extractNassPastureCondition` 第 171 行：`conditionClass: row.condition_class as string` → 输出 `"PCT EXCELLENT"`
2. `PastureNassSection.vue` 第 125 行：`classMap.set(p.conditionClass, [])` → Map key = `"PCT EXCELLENT"`
3. `PastureNassSection.vue` 第 135 行：`classMap?.get('EXCELLENT')` → **永远 `undefined`**

另外 `PCT VERY POOR`（空格）vs `VERY_POOR`（下划线）也有次级不匹配。

### 修复方案

**在聚合器 `climate-extra-aggregator.ts` 第 171 行做数据归一化**：

```typescript
// 修改前：
conditionClass: row.condition_class as string,

// 修改后：
conditionClass: ((row.condition_class as string) || '')
  .replace(/^PCT\s+/, '')           // 去掉 "PCT " 前缀
  .replace(/\s+/g, '_')             // 空格转下划线
  .toUpperCase(),
```

同时更新 JSDoc 注释注明转换逻辑。前端 `CONDITION_CLASSES` 常量保持不变。

### 严重度（Cody 评定：🔴 严重）

| 问题 | 严重度 | 影响 |
|------|--------|------|
| `PCT EXCELLENT` vs `EXCELLENT` 前缀不匹配 | 🔴 严重 | 图表完全不显示数据，阻断性 bug |
| `VERY POOR` vs `VERY_POOR` 空格/下划线不匹配 | 🟠 高 | 即使修了前缀，VERY_POOR 仍不显示 |
| `condition_pct` 列名 | ✅ 已确认 | 数据库确实有 `condition_pct` 列，无问题 |

---

## 监控缺陷（Rex SRE 评估）

### 牧区适配器缺乏集中化采集监控

**风险等级：🔴 HIGH**

| 风险维度 | 评级 | 说明 |
|----------|------|------|
| 可观测性 | 差 | `_fetch_state` 表中无牧区记录，无法集中查询采集状态 |
| 故障检测延迟 (MTTD) | 极高 | `pasture_ndvi` 滞后 8 个月才被用户发现 → MTTD ~240 天 |
| 可告警性 | 差 | 无法基于 `last_fetch_at` 判断采集是否停滞 |

**额外发现**：牧区适配器的 `should_skip_api_call` 提前 return 路径绕过了 `record_fetch_meta` 调用（`conn.close()` 在 try 块内而非 finally 块），导致即使成功采集也无法在 `_fetch_state` 中留下记录。

### 数据新鲜度 SEV 评级

| 表名 | 最新数据 | 滞后 | 评级 |
|------|----------|------|------|
| `pasture_ndvi` | 2025-12 | ~8 月 | **SEV-2** |
| `us_pdsi_state` | 2026-06 | ~2 月 | SEV-4（NCDC 正常滞后） |
| `nass_pasture_condition` | 2026-07-26 | 正常 | SEV-4（仅前端 bug） |
| 其他 5 个牧区表 | 正常 | 正常 | 正常 |

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
|---|------|---------|--------|---------|
| 1 | 修复 `extractNassPastureCondition` 中 `conditionClass` 的 `PCT ` 前缀 → 归一化为 `EXCELLENT` 格式 | 前端开发 | P0 | 1h |
| 2 | 将 `PastureNdviSection` 数据源从 `pasture_ndvi` 切换到 `gee_ndvi`（按月聚合日度数据） | 前端开发 | P0 | 1-2d |
| 3 | 修复三处 meta 信息（`PastureNdviSection.vue`、`climate-base.ts`）：source 改为 "NASA POWER (GWETPROF)"，updateFrequency 改为实际值 | 前端开发 | P0 | 0.5d |
| 4 | 修复牧区适配器 `_fetch_state` 记录缺失：将 `record_fetch_meta` 移到 finally 块中确保始终写入 | 后端开发 | P1 | 1d |
| 5 | 建立数据新鲜度定时巡检（SQL 查询所有牧区表 MAX(date) vs 当前日期），告警阈值：>7d SEV-4，>30d SEV-3，>90d SEV-2 | SRE | P1 | 2d |
| 6 | 评估废弃 `pasture_ndvi` 表和适配器（如 gee_ndvi 完全覆盖） | 后端/架构 | P2 | 后续迭代 |

---

## ⚠️ 待完善 / 已知局限

- `gee_ndvi` 也调用 NASA POWER API（日度端点），与 `pasture_ndvi` 同源。如果 NASA POWER 服务整体不可用，两个表会同时受影响
- 系统**缺少真正的 MODIS 卫星 NDVI 数据**（`gee_ndvi_adapter.py` 注释写着 "MODIS MOD13Q1" 但实现退化为 NASA POWER 代理）
- 牧区适配器双 `fetch_state` 表体系（`_fetch_state` vs `fetch_state`）需要统一
- `PastureNdviGeeSection.vue` 的 meta source 标注 "NASA POWER (MODIS代理)" 也不准确——并非 MODIS 代理，而是 NASA POWER 的 GWETPROF 代理

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：NASS `conditionClass` 字段映射 bug 审查，确认 `climate-extra-aggregator.ts:171` 根因
- Archi（系统架构师）原始产出：`pasture_ndvi` vs `gee_ndvi` 字段替代性分析，架构迁移方案 B 推荐，meta 信息不一致技术债判定
- Rex（SRE 工程师）原始产出：牧区数据新鲜度 SEV 评级，`_fetch_state` 监控盲区分析，监控改进方案 4 条

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
