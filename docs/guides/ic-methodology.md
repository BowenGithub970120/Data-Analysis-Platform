# IC 方法论差异分析

## 概述

本项目存在两套 IC（Information Coefficient）计算方法，分别用于不同的量化分析场景：

| 模块                     | 方法                | 适用场景           |
| ------------------------ | ------------------- | ------------------ |
| **Module 1** (因子分析)  | Pearson 线性相关 IC | 单标的因子横向对比 |
| **Module 4** (Alphalens) | Spearman Rank IC    | 多标的截面因子分析 |

---

## Module 1: Pearson 线性相关 IC

### 实现位置

- **后端**: `backend/services/factor_service.py` (L328)
- **前端**: `src/api/quant/factor.ts`

### 算法公式

```python
# 20日滚动窗口 Pearson 相关
window = 20
for i in range(window, len(valid_fac)):
    ic = valid_fac.iloc[i - window : i, 0].corr(valid_fac.iloc[i - window : i, 1])
```

### 特点

| 特性         | 描述                                             |
| ------------ | ------------------------------------------------ |
| **相关类型** | Pearson（线性相关）                              |
| **窗口**     | 20 日滚动窗口                                    |
| **计算方式** | 因子值 vs 未来收益率                             |
| **输出**     | IC 时序、IC 均值、ICIR（IC/标准差）、IC 正收益率 |

### 适用场景

- ✅ 单标的因子有效性评估
- ✅ 多因子横向对比排名
- ✅ 因子 IC 趋势监控
- ❌ 不适用于大规模截面分析（计算量大）

---

## Module 4: Spearman Rank IC

### 实现位置

- **后端**: `backend/modules/alphalens_engine.py` (L500)

### 算法公式

```python
# 每日截面 Spearman 秩相关
ic = _perf.factor_information_coefficient(factor_data, group_adjust=group_adjust)
# 聚合 IC
mean_ic = _perf.mean_information_coefficient(
    factor_data, by_group=False, by_time=True
)
```

### 特点

| 特性         | 描述                                |
| ------------ | ----------------------------------- |
| **相关类型** | Spearman（秩相关/等级相关）         |
| **窗口**     | 每日截面计算                        |
| **计算方式** | 因子排名 vs 收益率排名              |
| **分组调整** | 支持行业分组中性化 (`group_adjust`) |

### 适用场景

- ✅ 多因子组合 IC 分析
- ✅ 因子分层回测（Quantile Returns）
- ✅ 因子换手率分析
- ✅ 行业中性化 IC 计算
- ❌ 不适用于单标的分析

---

## 方法论对比

| 维度         | Pearson IC           | Spearman IC      |
| ------------ | -------------------- | ---------------- |
| **敏感性**   | 对极端值敏感         | 对极端值不敏感   |
| **衡量**     | 线性关系强度         | 单调关系强度     |
| **稳定性**   | 较低（受异常值影响） | 较高（秩次转换） |
| **计算速度** | 较慢（需滚动窗口）   | 较快（截面计算） |
| **常见应用** | 单因子监控           | 多因子组合分析   |
| **业界认可** | 传统方法             | 量化行业标准     |

---

## 场景选择指南

```
┌─────────────────────────────────────────────────────────────┐
│                    IC 方法选择决策树                         │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  1. 分析目标？                                              │
│     ├─ 单标的因子有效性 → Pearson IC (Module 1)             │
│     └─ 多标的截面分析   → Spearman IC (Module 4)            │
│                                                             │
│  2. 数据分布？                                              │
│     ├─ 正态分布、无极端值 → Pearson IC                      │
│     └─ 非正态、有极端值   → Spearman IC                     │
│                                                             │
│  3. 需要分组中性化？                                        │
│     └─ 是 → Spearman IC (Module 4 支持 group_adjust)       │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 前端 API 调用

### Module 1 (Pearson IC)

```typescript
// POST /api/v1/factor/single
import { runSingleFactorAnalysis } from '@/api/quant/factor'
const result = await runSingleFactorAnalysis({
  symbol: '000001.SZ',
  factor_name: 'returns_5d',
  period: '1d',
  count: 250
})
// 返回: { all_factors: [{ ic_mean, icir, ic_positive_rate }] }
```

### Module 4 (Spearman IC)

```typescript
// POST /api/v1/factor/multi-factor
import { runMultiFactorAnalysis } from '@/api/quant/factor'
const result = await runMultiFactorAnalysis({
  prices: [...],
  factors: [...],
  method: 'ir',
  quantiles: 5,
  periods: [1, 5, 10]
})
// 返回: { ic_analysis: { ic, mean_ic, ... } }
```

---

## 后端路由

| 路由                          | 方法 | IC 类型            |
| ----------------------------- | ---- | ------------------ |
| `/api/v1/factor/single`       | POST | Pearson (滚动窗口) |
| `/api/v1/factor/multi-factor` | POST | Spearman (截面)    |
| `/api/v1/factor/tear-sheet`   | POST | Spearman (截面)    |

---

## 注意事项

1. **数据源**: Module 1 使用 easyxt 数据，Module 4 可用任意行情数据
2. **性能**: Pearson IC 需遍历滚动窗口，大数据量时较慢
3. **稳定性**: 建议使用 Spearman IC 作为主要 IC 指标
4. **分组中性化**: 只有 Spearman IC 支持行业分组调整
