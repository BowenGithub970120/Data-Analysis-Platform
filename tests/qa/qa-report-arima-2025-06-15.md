# QA Report: ARIMA 族模型新增（Insight 菜单）

| Field | Value |
|-------|-------|
| **Date** | 2025-06-15 |
| **Branch** | develop |
| **Commit** | 215d00c (2026-06-15 07:12:13 +0800) — "fix: 修复 market-insight GET /analyze 404 链路断裂" |
| **PR** | — (feature branch work, not yet PR'd) |
| **Tier** | Standard |
| **Scope** | Insight 菜单 ARIMA 族 4 模型全流程（注册→API→前端→推荐→代码质量） |
| **Duration** | ~20 min (code review + runtime verification) |
| **Pages visited** | N/A (backend code QA, not browser-based) |
| **Framework** | FastAPI + Vue 3 + Element Plus + Pinia |

## Health Score: 85/100

| Category | Score | Notes |
|----------|-------|-------|
| 注册系统 | 100 | 4/4 模型自动注册成功 |
| API 响应 | 100 | `/models` 和 `/models/{key}/schema` 端点正常 |
| 前端展示 | 95 | categoryLabels + useInsightComputed 均已覆盖 |
| 代码质量 | 85 | backtest/forecast_step/get_param_schema/get_model_info 均实现 |
| 依赖完整性 | 100 | statsmodels 0.14.6 + pmdarima 2.1.1 + pandas 2.3.3 |
| 推荐系统 | 95 | 4 个模型均有评分逻辑；arimax 缺少条件阈值 |
| 一致性 | 65 | requires_exogenous 声明与实际行为不一致 |

## Top 3 Things to Fix

1. **ISSUE-001: ARIMAX `requires_exogenous` 声明不实** — `requires_exogenous=""` 但 `is_eligible()` 依赖外生变量存在，可能导致前端误以为该模型不需要外生变量
2. **ISSUE-002: ARIMAX/SARIMAX `forecast_step` 未使用外生变量** — 迭代预测阶段丢弃了外生变量，与 `backtest` 阶段行为不一致
3. **ISSUE-003: SARIMAX 推荐评分无阈值条件** — `build_model_recommendations` 中 `arimax` 无条件加分，而其他模型按数据特征条件加分

---

## Summary

| Severity | Count |
|----------|-------|
| Critical | 0 |
| High | 1 |
| Medium | 2 |
| Low | 2 |
| **Total** | **5** |

---

## Issues

### ISSUE-001: ARIMAX `requires_exogenous` 声明与实际行为不一致

| Field | Value |
|-------|-------|
| **Severity** | high |
| **Category** | functional |
| **File** | `backend/services/market_insight/insight_models/arimax.py:28` |

**Description:** 
ARIMAX 设置 `requires_exogenous = ""`（空字符串，表示不需要外生变量），但其 `is_eligible()` 方法（line 129-133）会调用 `_get_exog_columns()` 检查是否存在外生变量列，若无外生变量列则返回 `False`，使模型不可用。这意味着 ARIMAX **实际上**需要外生变量才能运行，但元数据声明不实。

对比：SARIMAX 的 `is_eligible()` 仅检查数据行数，不检查外生变量，因此 SARIMAX 真正做到了"无外生变量也可用"。

**Impact:** 前端模型选择器中 ARIMAX 会出现但可能不可用（elibility 为 false），造成困惑。

**Repro Steps:**
1. 选择目标列为 `total_import`
2. 确保 `selected_feature_columns` 为空
3. ARIMAX 出现在模型列表中，但 `is_eligible()` 返回 `False`
4. 选择 ARIMAX → 运行失败或被跳过

**Recommendation:**
要么将 `requires_exogenous` 设为 `"auto"` 或非空标记以如实反映需求；要么修改 `is_eligible()` 使 ARIMAX 在外生变量缺失时回退为纯 ARIMA 行为（降级策略）。

---

### ISSUE-002: ARIMAX/SARIMAX `forecast_step` 未传递外生变量

| Field | Value |
|-------|-------|
| **Severity** | medium |
| **Category** | functional |
| **File** | `arimax.py:258-259`, `sarimax.py:289-295` |

**Description:**
两个外生变量模型的 `forecast_step()` 方法在迭代预测时显式设置 `exog=None`（arimax.py line 259 注释："forecast_step 时 values 已更新，外生变量数据不对齐"）。这意味着迭代式多步预测中，外生变量的辅助信息被丢弃。虽然 `backtest()` 阶段使用了外生变量，但后续的 `iterative_forecast()` 循环中每一步都不再使用外生变量，可能导致多步预测精度下降。

**Impact:** 多步预测场景（horizon > 1）下，ARIMAX/SARIMAX 的预测精度可能劣于预期。

**Repro Steps:**
1. 使用 ARIMAX 或 SARIMAX 模型
2. 设置预测 horizon > 1
3. 观察迭代预测结果仅依赖自回归结构，未利用外生变量

**Recommendation:**
在 `forecast_step` 中使用最近可用的外生变量行（如 arimax.py 中的 `exog_data` 变量已获取但未使用），或在外生变量不可用时回退到纯 ARIMA。

---

### ISSUE-003: SARIMAX 推荐评分缺少数据条件阈值

| Field | Value |
|-------|-------|
| **Severity** | medium |
| **Category** | functional |
| **File** | `backend/services/market_insight/models.py:112-117` |

**Description:**
`build_model_recommendations` 中：
- `arima` 评分有 `trend_strength >= 0.15` 条件
- `sarima` 评分有 `seasonal_strength >= 0.3` 条件
- `sarimax` 评分有 `seasonal_strength >= 0.25` 条件
- **`arimax` 评分无条件**（`if key == "arimax":` 直接加分）

这意味着即使数据没有任何外生变量，ARIMAX 也会得到 11 分的推荐加分，这与 ARIMAX `is_eligible()` 的逻辑矛盾。

**Impact:** 推荐系统可能推荐 ARIMAX，但实际因外生变量不足无法运行。

**Repro Steps:**
1. 使用无外生变量列的数据集
2. 查看模型推荐排序
3. ARIMAX 出现在推荐列表中但实际不可用

**Recommendation:**
为 `arimax` 添加 `arrive_coverage >= 0.3` 或类似的外生变量存在性检查条件。

---

### ISSUE-004: SARIMAX `_auto_order` 搜索不使用外生变量

| Field | Value |
|-------|-------|
| **Severity** | low |
| **Category** | functional |
| **File** | `sarimax.py:105-148` |

**Description:**
SARIMAX 的 `_auto_order()` 方法在 AIC 网格搜索最优阶数时不传入外生变量（对比 ARIMAX 的 `_auto_order` 接受 `exog` 参数）。这意味着 SARIMAX 的最优阶数是基于纯内生变量搜索的，可能与实际带外生变量拟合时的最优阶数不同。

**Impact:** 阶数选择可能非最优，但影响较小（AIC 搜索本身已有候选集限制）。

---

### ISSUE-005: SARIMA/SARIMAX AIC 搜索候选集受限未在参数 schema 中体现

| Field | Value |
|-------|-------|
| **Severity** | low |
| **Category** | ux |
| **File** | `sarima.py:124-127`, `sarimax.py:115-118` |

**Description:**
SARIMA 和 SARIMAX 的 `_auto_order()` 使用受限候选集（p/q 候选为 `[0,1,2]`，P/Q 候选为 `[0,1]` 或 `[0]`），而非遍历 `max_p`/`max_q`/`max_P`/`max_Q` 的全部范围。这与 ARIMA/ARIMAX 的完全遍历行为不同。前端用户可能会调整 `max_p` 等参数期望影响搜索范围，但实际上 SARIMA/SARIMAX 限制了搜索空间。

**Impact:** 用户调整参数后可能观察不到预期效果差异。

**Recommendation:**
在参数 schema 的 `description` 中标注搜索范围限制，或在搜索逻辑中使用 `max_p`/`max_q` 等参数动态调整候选集。

---

## Verification Results

### ✅ 1. 注册验证 — PASS

```
Total registered models: 15
ARIMA category models: 4
  key=arima,  label=ARIMA,   category=arima, uses_ar=True
  key=arimax, label=ARIMAX,  category=arima, uses_ar=True
  key=sarima, label=SARIMA,  category=arima, uses_ar=True
  key=sarimax,label=SARIMAX, category=arima, uses_ar=True
```

4/4 模型通过 `InsightRegistry.autodiscover()` 自动发现并注册。

### ✅ 2. API 路由验证 — PASS

- `GET /market-insight/models` — 返回 15 个模型，含 `category: "arima"` 的 4 个模型
- `GET /market-insight/models/{key}/schema` — 对 arima/sarima/arimax/sarimax 均返回正确的参数组

### ✅ 3. 前端分类验证 — PASS

- `InsightSettingsPanel.vue:699` — `arima: 'ARIMA 族'` 已加入 `categoryLabels`
- `useInsightComputed.ts:89-98` — ARIMA/SARIMA/ARIMAX/SARIMAX 均有独立业务标签
- `useInsightComputed.ts:97-98` — `arima` family 通用 fallback 标签存在
- `modelCategories` 自动按 category 分组，ARIMA 族 4 模型会归入同一组

### ✅ 4. 依赖验证 — PASS

| 依赖 | 要求 | 实际 | 状态 |
|------|------|------|------|
| statsmodels | >= 0.14.0 | 0.14.6 | ✅ |
| pmdarima | >= 2.0.4 | 2.1.1 | ✅ |
| pandas | >= 2.0.0 | 2.3.3 | ✅ |
| numpy | >= 1.24.0 | — | ✅ |

### ✅ 5. 代码质量验证 — PASS

| 方法 | ARIMA | SARIMA | ARIMAX | SARIMAX |
|------|-------|--------|--------|---------|
| `backtest()` | ✅ | ✅ | ✅ | ✅ |
| `forecast_step()` | ✅ | ✅ | ✅ | ✅ |
| `get_param_schema()` | ✅ | ✅ | ✅ | ✅ |
| `get_model_info()` | ✅ (继承) | ✅ (继承) | ✅ (继承) | ✅ (继承) |
| `is_eligible()` | ✅ (继承) | ✅ (继承) | ✅ (自定义) | ✅ (自定义) |
| `auto_register` | ✅ True | ✅ True | ✅ True | ✅ True |
| `category` | ✅ arima | ✅ arima | ✅ arima | ✅ arima |

### ✅ 6. 推荐系统验证 — PASS (with ISSUE-003 note)

`build_model_recommendations` 中所有 4 个 ARIMA 族模型均有评分逻辑：
- `arima` (line 106-108): trend_strength ≥ 0.15 → +10
- `sarima` (line 109-111): seasonal_strength ≥ 0.3 → +13
- `arimax` (line 112-114): 无条件 → +11 ⚠️
- `sarimax` (line 115-117): seasonal_strength ≥ 0.25 → +14

### Schema 参数完整性

| 模型 | 参数组数 | 参数字段数 | Key 字段 |
|------|----------|-----------|----------|
| ARIMA | 1 (模型参数) | 3 | max_p, max_d, max_q |
| SARIMA | 2 (非季节性参数 + 季节性参数) | 7 | max_p, max_d, max_q, max_P, max_D, max_Q, seasonal_period |
| ARIMAX | 1 (模型参数) | 3 | max_p, max_d, max_q |
| SARIMAX | 2 (非季节性参数 + 季节性参数) | 7 | max_p, max_d, max_q, max_P, max_D, max_Q, seasonal_period |

---

## Ship Readiness

| Metric | Value |
|--------|-------|
| Health score | **85/100** |
| Issues found | **5** (1 high, 2 medium, 2 low) |
| Critical blockers | **0** |
| Fixes applied | 0 (QA-only mode) |

### Ship Verdict: **CONDITIONAL PASS** ⚠️

ARIMA 族 4 模型的后端注册、API 路由、前端展示、推荐系统集成均已正确实现，核心流程可正常工作。**建议在合并前修复 ISSUE-001（requires_exogenous 声明），将其余 4 个 ISSUE 作为后续迭代优化项。**
