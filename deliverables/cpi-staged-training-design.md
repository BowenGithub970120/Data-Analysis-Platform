# CPI预测分阶段训练方案设计

## 问题诊断

### 核心问题

`_fill_lag_and_diff_nan()` 对原始数据NaN用 `bfill/ffill` 补全，产生大量假数据：

| 变量             | 数据起始       | 截断后NaN | 占比 |
| ---------------- | -------------- | --------- | ---- |
| `food_meat_ring` | 2016-01        | 80/206    | 39%  |
| `food_oil_ring`  | 2016-01        | 80/206    | 39%  |
| `peanut_oil`     | 2006-01→截断后 | 72/206    | 35%  |
| `egg_weight`     | 2011-07→截断后 | 71/206    | 34%  |
| `crb`            | 2013-08→截断后 | 50/206    | 24%  |
| `coal`           | 2013-03→截断后 | 46/206    | 22%  |
| `crude`          | 1999-08→截断后 | 1/206     | 0.5% |
| `pmi`            | 2005-01→截断后 | 2/206     | 1%   |

截断起点 `non_food_ring.first_valid_index()` = 2009-07，共206行。

### 为什么 bfill 有问题

`food_oil_ring` 从 2016-01 才有数据，2009-07 到 2015-12 共 78 个月全部被 bfill 填充为 2016-01 的值。这意味着模型看到的是："食用油价格在过去7年里一直不变"——完全是假信号。

### SARIMAX dropna 的影响

- `sarimax.py:42` 的 `dropna()` 只作用于外生变量列
- 由于 `_fill_lag_and_diff_nan` 已用 bfill 填充了所有外生变量，外生变量理论上无NaN
- 所以 `dropna()` 在正常流程中不丢行——但前提是 bfill 成功填了所有NaN
- 内生变量 (`food_ring`, `non_food_ring`, `cpi_ring`) 的NaN 不被填充，但它们也不是 dropna 的目标

**真正的危害不是 dropna 丢行，而是 bfill 制造假数据导致 SARIMAX 学到错误规律。**

## 分阶段训练方案

### 变量分组

按数据可用性分两组：

**组1 — 长窗口变量**（从2009-07起基本齐全，NaN<10%）：

```
内生变量: food_ring, non_food_ring, cpi_ring
外生变量: crude, pmi, ppi_consumer, pig_grain, sow, pork, soi
权重: food_weight
```

**组2 — 短窗口变量**（从2016-01起齐全，或NaN>15%）：

```
食品子项: food_oil_ring, food_meat_ring, food_pork_ring, food_egg_ring, food_veg_ring, food_fruit_ring, food_aquatic_ring
外生变量: veg, crb, coal, peanut_oil, egg_wholesale, beef_wholesale, aquatic4, fruit6
权重: pork_weight, egg_weight, vegetable_weight, fruit_weight, aquatic_weight, meat_weight
```

### 训练策略

```
┌─────────────────────────────────────────────────────────┐
│                     数据时间轴                            │
│  2009-07 ──────────────── 2016-01 ─────────── 2026-06   │
│                                                         │
│  模型L (长窗口): [────────── 全部历史 ──────────]        │
│    内生: food_ring, non_food_ring                       │
│    外生: crude, pmi, ppi_consumer, sow, pork, soi      │
│    + 春节三因子                                          │
│    窗口: ~200个月真实数据，零假数据                       │
│                                                         │
│  模型S (短窗口):              [──── 120个月 ────]        │
│    内生: food_ring, non_food_ring                       │
│    外生: veg, crb, coal, + 子项合成food_ring             │
│    + 春节三因子                                          │
│    窗口: ~120个月真实数据，零假数据                       │
│                                                         │
│  最终预测 = α × 模型L + (1-α) × 模型S                   │
│            α 基于回溯评估的RMSE倒数加权                   │
└─────────────────────────────────────────────────────────┘
```

### 融合权重

不用固定权重，用**回溯评估的RMSE倒数加权**：

```
α_L = (1/RMSE_L) / (1/RMSE_L + 1/RMSE_S)
α_S = (1/RMSE_S) / (1/RMSE_L + 1/RMSE_S)
```

回溯窗口：最近36个月滚动评估。

### 实现改动

最小化改动，复用现有架构：

1. **`_fill_lag_and_diff_nan` 重构**：不再 bfill 原始数据NaN，只填充 lag/diff 产生的首部NaN
2. **新增 `train_staged_models()`**：独立训练两个窗口的模型
3. **新增 `forecast_staged_cpi()`**：两个模型分别预测，加权融合
4. **`engine.py` 新增 `food_sub_mode = "staged"`** 分支
5. **`config.py` 新增分组配置**

### 不改动的部分

- `evaluator.py` 不变（候选组合评估用长窗口数据即可）
- `exog_predictor.py` 不变
- 前端不变
- API 接口不变
