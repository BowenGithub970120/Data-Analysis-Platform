# CPI 预测引擎 — 增量 PRD：SARIMAX+HW 混合模式（hybrid）

> 日期: 2026-06-24 | 状态: 待审查 | 类型: 增量 PRD（仅描述变更部分）

---

## 1. 修正原因

### 1.1 上一版 PRD 的设计问题

上一版 PRD（T01-T05 已实现）将 `hw_synthesis` 模式设计为：**所有食品子项全部替换为 Holt-Winters**，不再使用 SARIMAX。这存在以下问题：

1. **过度替换**：SARIMAX 在约 60% 的子项上能正常收敛并产出合理预测，这些子项不应被降级。
2. **信息丢失**：SARIMAX 可以利用外生变量（春节因子、蔬菜价格、猪肉价格等）提升预测精度，HW 无法利用这些信息。
3. **与研报方法论偏离**：东吴证券研报的核心方法论是 SARIMAX + 外生变量，HW 应仅作为收敛失败时的兜底。

### 1.2 正确设计

**SARIMAX 优先，HW 兜底**：对每个子项先尝试 SARIMAX 训练，若收敛失败（模型为 None 或产生收敛警告），则自动回退到 Holt-Winters。

---

## 2. 模式定义变更

### 2.1 新增模式：`"hybrid"`

| 属性     | 值                                                                          |
| -------- | --------------------------------------------------------------------------- |
| 模式名   | `"hybrid"`                                                                  |
| 语义     | SARIMAX 优先，收敛失败的子项回退 Holt-Winters                               |
| 子项训练 | `train_sub_models_hybrid()` — 逐子项：先 SARIMAX，失败→HW                   |
| 子项预测 | SARIMAX 子项用 `get_forecast(steps, exog=...)`，HW 子项用 `forecast(steps)` |
| 加权合成 | 统一走 `sub_synthesis_forecast()`，接口不变                                 |
| 子项评估 | SARIMAX 子项走 `evaluate_sub_items`，HW 子项走 `eval_sub_items_hw`          |

### 2.2 现有模式保持不变

| 模式              | 语义                  | 变更                                      |
| ----------------- | --------------------- | ----------------------------------------- |
| `"sub_synthesis"` | 全量 SARIMAX 子项合成 | 不变                                      |
| `"sub_exog"`      | 子项作为外生变量      | 不变                                      |
| `"staged"`        | 分阶段长/短窗口       | 不变                                      |
| `"hw_synthesis"`  | 全量 HW 子项合成      | **保留但标记为 deprecated**，后续版本移除 |

### 2.3 默认值变更

```
变更前: food_sub_mode 默认值 = "hw_synthesis"
变更后: food_sub_mode 默认值 = "hybrid"
```

影响位置：

- `entities.py:64` — `MacroForecastConfig.food_sub_mode` 默认值
- `engine.py:77` — `CPICpiForecast.food_sub_mode` 默认值

---

## 3. 核心流程变更

### 3.1 训练流程（`train_long_model` 新增 `hybrid` 分支）

```
train_long_model() 当 food_sub_mode == "hybrid":
  ┌─────────────────────────────────────────────────────┐
  │ 1. grid_search_hw_params()  — HW 参数网格搜索      │
  │ 2. grid_search_sub_orders() — SARIMAX order 搜索    │
  │ 3. train_sub_models_hybrid():                       │
  │    for each sub_item in SUB_ENDOG_MAP:               │
  │      a. 尝试 SARIMAX 训练（用 grid_search 最优参数） │
  │      b. if model is None or 收敛警告:                │
  │           → 回退 HW 训练（用 grid_search 最优参数）  │
  │      c. 记录每个子项使用的模型类型 (sarimax/hw)      │
  │ 4. 只训练非食品 SARIMAX（与 sub_synthesis 一致）     │
  │ 5. model_food_long = None（不训练 food_ring SARIMAX）│
  └─────────────────────────────────────────────────────┘
```

关键新增函数（在 `sarimax.py` 或新建 `hybrid.py`）：

```python
def train_sub_models_hybrid(
    data, sub_orders, hw_params, sub_endog_map
) -> tuple[dict, dict]:
    """混合训练：SARIMAX优先，失败回退HW。

    Returns:
        (models, model_types)
        - models: {endog_col: SARIMAXResultsWrapper | HoltWintersResults | None}
        - model_types: {endog_col: "sarimax" | "hw"}
    """
```

### 3.2 预测流程（`forecast_long_cpi` 新增 `hybrid` 分支）

```
forecast_long_cpi() 当 food_sub_mode == "hybrid":
  ┌─────────────────────────────────────────────────────┐
  │ 1. 遍历 sub_models:                                 │
  │    if model_type == "sarimax":                       │
  │      → model.get_forecast(steps, exog=exog_fut[...])│
  │    elif model_type == "hw":                          │
  │      → model.forecast(steps)                        │
  │ 2. 合并子项预测为 sub_pred DataFrame                 │
  │ 3. 预测非食品（同 sub_synthesis）                    │
  │ 4. sub_synthesis_forecast() 加权合成                 │
  │ 5. 置信区间 + 同比计算                               │
  └─────────────────────────────────────────────────────┘
```

### 3.3 评估流程（`eval_sub_items` 新增 `hybrid` 分支）

```
eval_sub_items() 当 food_sub_mode == "hybrid":
  ┌─────────────────────────────────────────────────────┐
  │ for each sub_item:                                  │
  │   if model_type == "sarimax":                       │
  │     → evaluate_sub_items() 逻辑（滚动1步SARIMAX）    │
  │   elif model_type == "hw":                          │
  │     → eval_sub_items_hw() 逻辑（滚动1步HW）         │
  │ 合并评估结果                                         │
  └─────────────────────────────────────────────────────┘
```

### 3.4 拟合值获取（`get_prediction` 新增 `hybrid` 分支）

与 `hw_synthesis` 逻辑高度相似，差异仅在于：SARIMAX 子项用 `model.fittedvalues`，HW 子项用 `model.fittedvalues`（两者属性名相同，可统一处理）。

---

## 4. 与已完成 T01-T05 代码的冲突分析

### 4.1 保留不变的文件

| 文件 | 说明 |
| --- | --- |
| `hw_subitem.py` | 全部 5 个函数保留不变：`train_single_hw`, `train_sub_models_hw`, `forecast_sub_items_hw`, `grid_search_hw_params`, `eval_sub_items_hw` |
| `config.py` | `SUB_HW_PARAM_GRID`, `SUB_HW_DEFAULT_PARAMS` 保留不变 |
| `verify_hw.py` | 端到端验证脚本保留不变 |
| `sarimax.py` | 现有函数保留不变，新增 `train_sub_models_hybrid()` |
| `forecaster.py` | `sub_synthesis_forecast()` 不变；新增 `forecast_sub_items_hybrid()` |

### 4.2 需要修改的文件

| 文件 | 变更内容 | 影响范围 |
| --- | --- | --- |
| `config.py` | 新增 `HYBRID_MODE_CONFIG` 常量（可选） | 小 |
| `engine.py` | ① `food_sub_mode` 默认值 `"hw_synthesis"` → `"hybrid"`；② `train_long_model()` 新增 `hybrid` elif 分支；③ `forecast_long_cpi()` 新增 `hybrid` 分支；④ `get_prediction()` 新增 `hybrid` 分支；⑤ `eval_sub_items()` 新增 `hybrid` 分支；⑥ `forecast_with_sub_items()` 新增 `hybrid` 分支 | 中 |
| `entities.py` | `food_sub_mode` 默认值 `"hw_synthesis"` → `"hybrid"` | 小 |
| `sarimax.py` | 新增 `train_sub_models_hybrid()` | 中 |
| `forecaster.py` | 新增 `forecast_sub_items_hybrid()` | 中 |

### 4.3 无需修改的文件

- `data_preprocessor.py` — 数据预处理与模式无关
- `evaluator.py` — 候选组合评估与子项模式无关
- `exog_predictor.py` — 外生变量预测与子项模式无关
- `granger.py`, `spring_factors.py`, `cache.py` — 均与子项模式无关
- `services.py` — 仅透传 `food_sub_mode`，逻辑不变
- 前端所有文件 — `food_sub_mode` 枚举值增加 `"hybrid"` 选项即可

### 4.4 `hw_synthesis` 模式处理策略

**保留但标记 deprecated**，不删除：

- `engine.py` 中 `hw_synthesis` 分支保留
- 添加 `logger.warning("hw_synthesis 模式已废弃，建议切换到 hybrid 模式")`
- 在下个主要版本中移除

---

## 5. 收敛判断标准

SARIMAX 训练"失败"的判定条件（满足任一即判定失败）：

1. **模型为 None**：`train_single_sarimax()` 返回 None（Exception 捕获）
2. **收敛警告**：`model.mle_retvals.get('converged')` 为 False（如果该属性存在）
3. **参数估计异常**：`model.pvalues` 全部 > 0.9（所有参数不显著，暗示模型未学到有效结构）

> 注意：条件 2 和 3 为可选增强，首版实现建议先用条件 1（最可靠、已有），后续迭代加入条件 2/3。

---

## 6. 实例状态新增字段

在 `CPICpiForecast.__init__()` 中新增：

```python
self.sub_model_types = {}   # {endog_col: "sarimax" | "hw"}
self.hybrid_sub_models = {} # {endog_col: SARIMAXResultsWrapper | HoltWintersResults | None}
```

替代当前分别存储的 `self.sub_models` 和 `self.hw_sub_models`（向后兼容：hybrid 模式下填充 `hybrid_sub_models`，旧模式仍用各自字段）。

---

## 7. 待确认问题

| # | 问题 | 建议 |
| --- | --- | --- |
| Q1 | 收敛判断标准是否加入 `mle_retvals.converged` 和 pvalues 检查？ | 首版仅用"模型为 None"判断，后续迭代增强 |
| Q2 | `hw_synthesis` 模式是否立即标记 deprecated 并打印警告？ | 是，打印 `logger.warning`，不阻断执行 |
| Q3 | 混合模式下，子项评估是否需要分别报告 SARIMAX/HW 子项的数量和指标？ | 建议在评估汇总日志中区分输出 |
| Q4 | `hybrid` 模式是否需要独立的网格搜索缓存？ | 不需要，复用 `grid_search_sub_orders` 和 `grid_search_hw_params` 结果 |
| Q5 | 前端 `food_sub_mode` 下拉框是否需要新增 "混合模式 (Hybrid)" 选项？ | 是，作为独立选项，建议作为默认值 |
