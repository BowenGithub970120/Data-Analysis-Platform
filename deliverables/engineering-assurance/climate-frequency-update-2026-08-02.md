# 气候数据更新频率标注 & 智能跳过策略

**日期**：2026-08-02
**工作流**：混合（代码审查 + 系统设计）
**参与成员**：Cody（code-reviewer）、Archi（architect）

---

## 📌 TL;DR（执行摘要，3-5 行）

- 前端：`climate-base.ts` 全部 31 个 CLIMATE_META 条目已添加 `updateFrequency` 字段，ChartTableCard 组件已有渲染支持
- 后端：`climate_adapter.py` 新增 `FREQUENCY_MAP` + `should_skip()` 函数，增量模式下按数据源频率智能跳过
- 严重度分布：🔴严重 0 项 / 🟠高 0 项 / 🟡中 0 项 / 🟢低 0 项
- 非阻塞，可直接使用

---

## 🎯 核心结论卡片

| 项目 | 内容 |
|------|------|
| 整体评级 | 🟢 通过 |
| 阻塞项数量 | 0 |
| 关键行动项 | 2 条（观察 + 可选优化） |
| 建议下一步 | 运行一次增量 fetch 验证跳过逻辑效果 |

---

## 🔧 前端修改：updateFrequency 标注

**文件**：`src/utils/cattle-global/climate/climate-base.ts`

### 修改摘要
为 CLIMATE_META 全部 31 个条目添加 `updateFrequency` 字段，位于 `frequency` 之后、`source` 之前。`ChartTableCard.vue` 第 14-15 行已原生支持 `meta.updateFrequency` 渲染。

### 频率分类覆盖

| 频率分类 | 条目数 | 示例 |
|---------|--------|------|
| 每日更新 | 3 | mjoRmm、grainFutures、pastureWeatherDaily |
| 每周更新 | 2 | ninoWeekly、iodWeekly |
| 每月-快（5-10号） | 15 | soi、ninoSst、iod、nao 等 |
| 每月-慢（10-15号） | 5 | pdo、amo、pastureNdvi 等 |
| 每月-早（3-7号） | 2 | pastureDrought、pastureWeatherMonthly |
| 每季度 | 2 | oni、roni |
| 每年 | 1 | gistempAnnual |
| 每两月 | 1 | mei |

### 审查结论（Cody）
- **安全性**：无影响（纯字符串常量）
- **性能**：无影响
- **正确性**：`ChartTableCard.vue` 已支持可选的 `updateFrequency` 字段，向后兼容
- **可维护性**：字段位置统一，便于后续维护
- **结论：Approve** ✅

---

## 🔧 后端修改：智能跳过策略

**文件**：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/climate_adapter.py`

### 修改点

1. **导入 datetime**（第 24 行）：`from datetime import datetime, timezone`

2. **FREQUENCY_MAP**（第 269 行起）：34 个数据源的频率分类映射
   - 6 类：daily / weekly / monthly_fast / monthly_slow / monthly_early / quarterly

3. **should_skip() 函数**（第 318 行起）：
   - 纯函数，按频率规则返回 True/False
   - 每条分支带 debug 级别日志
   - 支持的日期格式：`YYYY-MM-DD` 和 `YYYY-MM`

4. **增量循环集成**（第 451-482 行）：
   - `if not full_refresh:` 守卫 —— full_refresh 不受影响
   - 从 fetch_state 读取 `last_data_date` 判断是否需要重新拉取
   - 未在 FREQUENCY_MAP 中的数据源正常下载

5. **额外修复**：CREATE TABLE DDL 补充了 `last_data_date TEXT DEFAULT ''` 列

### 跳过规则

| 频率 | 跳过条件 |
|------|---------|
| daily | 上次数据日期 ≥ 今天（已获取当天数据） |
| weekly | 上次数据日期 ≥ 本周一 |
| monthly_fast | 上次数据日期 ≥ 上月（且当前 ≥ 本月 5 号） |
| monthly_slow | 上次数据日期 ≥ 上月（且当前 ≥ 本月 10 号） |
| monthly_early | 上次数据日期 ≥ 上月（且当前 ≥ 本月 3 号） |
| quarterly | 上次数据日期 ≥ 上季度末（且当前 ≥ 次月 10 号） |

---

## ✅ 行动清单

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
|---|------|---------|--------|---------|
| 1 | 运行一次增量 fetch 验证跳过逻辑效果（关注 total_skipped 计数） | 用户 | P1 | 下次 fetch |
| 2 | 可选：ChartTableCard 中 updateFrequency 的 UI 样式微调 | 用户 | P2 | 按需 |
| 3 | 如果跳过逻辑误判，调整 FREQUENCY_MAP 分类 | 用户 | P2 | 发现问题时 |

---

## ⚠️ 待完善 / 已知局限

- `should_skip()` 是"软"启发式，非权威检查。极端情况下可能漏拉（如数据源非规律性提前发布）
- FREQUENCY_MAP 覆盖 34 个数据源，但气候适配器实际采集的数据源数量可能更多（未覆盖的自动降级为"始终拉取"）
- 跳过逻辑仅在增量模式下生效，full_refresh 完全不受影响

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）前端审查：CLIMATE_META 31 条目 updateFrequency 添加 + 代码审查通过
- Archi（架构师）后端实现：FREQUENCY_MAP + should_skip() + 增量循环集成
- 频率调研依据：`deliverables/engineering-assurance/climate-data-frequency-analysis-2026-08-02.md`

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
