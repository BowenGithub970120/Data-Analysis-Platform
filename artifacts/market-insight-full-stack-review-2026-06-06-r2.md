# Market Insight 模块全栈审查报告（Round 2）

> 审查日期：2026-06-06  
> 审查范围：前后端全链路  
> 审查人：AI Code Review  
> 前置上下文：上一轮已修复了浮点数精度、预测范围 horizon、图表数据截断等问题，本次为第二轮深度审查

---

## 综合评分：6.8/10（后端 7.5/10 + 前端 6.0/10）

| 维度 | 得分 | 说明 |
|------|------|------|
| 数据精度 | 7.5/10 | 大部分已修复，仍有遗漏点 |
| 日期/预测范围 | 8.0/10 | 核心逻辑已修正，Router 参数漏修 |
| 图表渲染 | 6.5/10 | 代码逻辑复杂，重复声明 |
| 异常处理 | 6.0/10 | 多处 except:pass，已加注释说明 |
| API 契约 | 7.0/10 | forecastScenarios 未正确映射 |
| 配置管理 | 7.0/10 | JSON+SQLite+Pinia 三套仍并存 |
| 代码质量 | 7.0/10 | 整体可维护，重复声明等小问题 |

---

## P0：严重问题（2项，已全部修复）

### P0-1：Router `horizon` Query 上限仍为 `le=12` ✅ 已修复

**文件**：`backend/routers/market/market_insight_router.py` 第451行

**问题**：FastAPI Query 参数校验 `horizon: int = Query(default=1, ge=1, le=12)` 把 `le=12` 写死在路由层，即使后端 Service 已放宽到 24，前端传 `horizon=24` 也会被 FastAPI 在参数校验层直接拦截，返回 422。

**修复**：`le=12` → `le=24`

**影响**：之前"预测只能到 2026-03"的修复只改了 Service 层，没改 Router 层，导致修复实际不生效。这是本次审查发现的**最严重问题**。

---

### P0-2：`forecastScenarios` 数据未正确映射导致情景卡片不渲染 ✅ 已修复

**文件**：
- `src/views/market-analysis/insight/composables/useInsightComputed.ts` 第411行
- `src/views/market-analysis/insight/composables/useInsightActions.ts` 第192行

**问题**：后端返回的 `forecastScenarios` 是顶层数组字段 `[{scenario_id: "baseline", ...}, ...]`，但前端 `scenarioCards` computed 访问 `store.summary?.scenarios`（期望 `Record<string, ForecastScenarioPayload>`）。`loadPageData` 中未将 `forecastScenarios` 映射到 `summary.scenarios`，导致情景卡片（乐观/基准/悲观）永远不会渲染。

**修复**：在 `loadPageData` 中将 `result.data.forecastScenarios` 数组转为 `Record<string, ...>` 对象，注入到 `result.data.summary.scenarios`。

---

## P1：高优先级问题（3项，已全部修复）

### P1-1：`buildCountryLineRows` 浮点数未 round ✅ 已修复

**文件**：`backend/services/market_insight/result_builder.py` 第298行

**问题**：`float(row[country])` 保留了全部浮点精度（如 `125678.32459201`），与其他地方（`_json_safe` 已 round）不一致。

**修复**：`float(row[country])` → `round(float(row[country]), 2)`

---

### P1-2：`build_history_table` 浮点数未 round ✅ 已修复

**文件**：`backend/services/market_insight/result_builder.py` 第130行

**问题**：`float(row[col])` 未 round，导致历史表数据精度不一致。

**修复**：`float(row[col])` → `round(float(row[col]), 2)`

---

### P1-3：`buildSeriesTimeline` 中 `isFutureTarget` 重复声明 ✅ 已修复

**文件**：`src/views/market-analysis/insight/composables/useInsightCharts.ts` 第152-153行 / 第199行

**问题**：`isFutureTarget` 在 total_import 分支内（第153行）和国别分支外（第199行）各声明了一次。虽然功能不冲突，但维护困难。同时国别分支缺少对 `isHistoryTarget` 场景的 `currentTargetMonth` 截断条件。

**修复**：提取 `isFutureTarget` 到函数顶部统一声明；国别分支新增 `isHistoryTarget` 截断条件。

---

## P2：中优先级问题（3项，已全部修复/标注）

### P2-1：Router 缺少 `logger` 显式导入 ✅ 已修复

**文件**：`backend/routers/market/market_insight_router.py`

**问题**：文件中 17 处使用了 `logger.error(...)` / `logger.warning(...)`，但没有显式 `import logging` + `logger = logging.getLogger(__name__)`。当前可能通过其他模块的副作用导入而可用，但不符合最佳实践。

**修复**：在文件顶部添加显式导入。

---

### P2-2：`_transform_sheet_analysis` 中 `except: pass` 无注释 ✅ 已标注

**文件**：`backend/routers/market/market_insight_router.py` 第131行

**问题**：解析 Excel 日期范围失败时静默跳过，没有任何日志或注释说明原因。

**修复**：添加注释 `# 日期范围解析失败不影响结构分析结果`

---

### P2-3：`_log_performance_async` 最外层 `except: pass` 无注释 ✅ 已标注

**文件**：`backend/services/market_insight/result_builder.py` 第1060行

**问题**：虽然性能日志失败不应影响主流程，但缺少注释说明。

**修复**：添加注释 `# 性能日志写入失败不应影响主流程`

---

## P3：低优先级问题（观察项，未修复）

### P3-1：配置三套体系并存

**位置**：`config.py` JSON 文件 + SQLite 数据库 + Pinia persist

**问题**：`target_col`/`target_label` 在三个地方存储，存在潜在不一致风险。上次已修复 Pinia persist 同步，但架构上仍是三套。

**建议**：统一到 SQLite 为主，JSON 文件降级为备份/导入导出格式。

---

### P3-2：`calculateForecastHorizon` 中 `latestActualMonth` 可能为空

**文件**：`src/views/market-analysis/insight/composables/useInsightActions.ts` 第65-68行

**问题**：如果 `store.summary` 为空（首次加载前），`latestActualMonth` 为空字符串，`calculateForecastHorizon` 返回 1。这会导致首次加载时 horizon=1 而非基于当前时间的合理值。

**建议**：在 `latestActualMonth` 为空时，使用当前月份作为 fallback。

---

### P3-3：`available_target_months` 来自后端但前端重新计算覆盖

**位置**：`useInsightActions.ts` 第121行 / 第146行

**问题**：后端返回了 `available_target_months`，但前端 `buildTargetMonthOptions` 基于 `new Date()` 重新生成了 24 个未来月份，完全覆盖了后端返回的列表。这意味着后端返回的 `available_target_months` 对前端不可见。

**建议**：如果前端已自主计算，后端可以不再返回该字段以减少数据传输。

---

### P3-4：`default_target_month` 使用 `latest_date + MonthEnd(1)` 可能跳到未来月份

**文件**：`backend/services/market_insight/result_builder.py` 第676行

**问题**：`default_target_month = (latest_date + pd.offsets.MonthEnd(1)).strftime("%Y-%m")` — 如果最新数据是 2025-03-15，MonthEnd(1) 会是 2025-03-31，结果就是 2025-03，而不是下个月。

**当前行为**：`latest_date + MonthEnd(1)` 对于月末日期会正确跳到下个月，但对于月初/月中日期，`MonthEnd(1)` 只是把日期推到当月最后一天，不会改变月份。这可能导致 `default_target_month == latest_actual_month`。

**建议**：使用 `latest_date + pd.DateOffset(months=1)` 或 `(latest_period + 1).strftime("%Y-%m")` 确保跳到下个月。

---

## 修改汇总

| 文件 | 修改内容 | 优先级 |
|------|----------|--------|
| `backend/routers/market/market_insight_router.py` | `le=12` → `le=24`；添加 logger 导入；注释 except:pass | P0/P2 |
| `src/views/.../useInsightActions.ts` | forecastScenarios 数组→对象映射注入 summary.scenarios | P0 |
| `src/views/.../useInsightCharts.ts` | isFutureTarget 提取到顶部；国别分支补充 isHistoryTarget 截断 | P1 |
| `backend/services/.../result_builder.py` | buildCountryLineRows/build_history_table float→round(2)；注释 except:pass | P1/P2 |

---

## 数据流全链路验证

```
前端选择 target_month → calculateForecastHorizon(latest→target 差值)
    → API: GET /report?horizon=N&target_month=YYYY-MM
    → Router: FastAPI Query(le=24) ✅ 已修复
    → Service: calculate_market_insight(horizon, target_month)
        → Excel 路径: latest_period-12 ≤ target ≤ today+max_horizon ✅
        → SQLite 路径: latest_period-12 ≤ target ≤ today+max_horizon ✅
        → required_horizon = max(1, target_period - latest_period) ✅
    → 返回: forecastTimelineRows (从 forecast_start_month 开始，覆盖 required_horizon 期)
    → 前端 loadPageData: 解析 controls + summary + forecastTimelineRows
    → buildSeriesTimeline: 合并历史数据 + 预测时间线 ✅
    → buildLineTriplet: 生成 ECharts series (actual + forecast + bridge) ✅
    → scenarioCards: 从 summary.scenarios 渲染情景卡片 ✅
```
