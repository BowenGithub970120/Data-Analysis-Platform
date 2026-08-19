# CPI 预测引擎 — Hybrid 混合模式系统设计

> 日期: 2026-06-24 | 作者: Bob (Architect) | 版本: v1.0

---

## Part A: 系统设计

### 1. Implementation Approach

#### 1.1 核心技术挑战

| 挑战 | 分析 | 解决方案 |
| --- | --- | --- |
| SARIMAX 收敛失败 ~40% | 子项数据稀疏、噪声大，statsmodels SARIMAX 在某些内生变量上无法收敛 | 逐子项判断：`model is None` → 回退 HW |
| 混合模型的统一预测接口 | SARIMAX 需要外生变量 (`get_forecast(steps, exog=...)`)，HW 不需要 (`forecast(steps)`) | 新增 `forecast_sub_items_hybrid()` 按 `model_types` 路由 |
| 混合模型的统一评估 | SARIMAX 评估和 HW 评估使用不同的滚动训练逻辑 | `eval_sub_items()` 按 `model_types` 路由到 `evaluate_sub_items()` 或 `eval_sub_items_hw()` |
| 混合模型的拟合值提取 | SARIMAX 和 HW 都有 `.fittedvalues` 属性（同名），可直接统一遍历 | 无需特殊处理 |
| 向后兼容 | `hw_synthesis` 已交付，`sub_synthesis`/`sub_exog`/`staged` 不变 | 新增 `elif` 分支，旧代码保留 |

#### 1.2 框架与库选择

无新增依赖。所有功能使用现有库：

- `statsmodels` — SARIMAX + HoltWinters (ExponentialSmoothing)
- `pandas` / `numpy` — 数据处理
- 标准库 `logging` — 日志

#### 1.3 架构模式

采用现有的 **DDD 分层架构**，不改变模块结构：

```
engine.py (聚合器, 状态持有者)
  ├── sarimax.py (新增 train_sub_models_hybrid)
  ├── forecaster.py (新增 forecast_sub_items_hybrid)
  ├── hw_subitem.py (不变)
  ├── evaluator.py (不变, evaluate_sub_items 复用)
  └── config.py (不变, 可选新增常量)
```

### 2. File List

| 文件 | 变更类型 | 说明 |
| --- | --- | --- |
| `backend/src/apps/macro_analysis/infrastructure/cpi_engine/config.py` | 修改 | 可选新增 `HYBRID_MODE_CONFIG` 常量 |
| `backend/src/apps/macro_analysis/infrastructure/cpi_engine/sarimax.py` | 修改 | 新增 `train_sub_models_hybrid()` |
| `backend/src/apps/macro_analysis/infrastructure/cpi_engine/forecaster.py` | 修改 | 新增 `forecast_sub_items_hybrid()` |
| `backend/src/apps/macro_analysis/infrastructure/cpi_engine/engine.py` | 修改 | 6 处新增 `hybrid` 分支 + 新增实例属性 |
| `backend/src/apps/macro_analysis/domain/entities.py` | 修改 | `food_sub_mode` 默认值变更 |
| `backend/src/apps/macro_analysis/domain/services.py` | 修改 | 缓存逻辑 + 拟合值提取新增 `hybrid` |

### 3. Data Structures and Interfaces

#### 3.1 Class Diagram — CPICpiForecast (新增属性)

```mermaid
classDiagram
    class CPICpiForecast {
        +dict long_params
        +dict short_params
        +list food_candidate
        +list nonfood_candidate
        +dict best_long_exog
        +dict best_short_exog
        +DataFrame data
        +DataFrame data_raw
        +Series food_weight
        +dict stationarity
        +SARIMAXResultsWrapper model_food_long
        +SARIMAXResultsWrapper model_nonfood_long
        +Timestamp train_end_date
        +int train_window_months
        +float adf_alpha
        +float granger_alpha
        +dict sub_best_orders
        +dict sub_models
        +dict sub_weights
        +str food_sub_mode
        +dict hw_sub_models
        +dict hw_sub_params
        +dict sub_model_types
        +dict hybrid_sub_models
        +load_data(df, weight_df, adf_alpha)
        +grid_search_sub_orders() dict
        +train_sub_models() dict
        +grid_search_hw_params() dict
        +train_sub_models_hw() dict
        +train_sub_models_hybrid() tuple
        +train_long_model(end_date)
        +get_prediction() DataFrame
        +forecast_long_cpi(steps, exog_fut) DataFrame
        +forecast_with_sub_items(steps, exog_fut) DataFrame
        +eval_sub_items(start, end) DataFrame
    }

    class SARIMAXResultsWrapper {
        +params
        +bse
        +pvalues
        +fittedvalues
        +aic
        +bic
        +get_forecast(steps, exog) PredictionResults
        +get_prediction() PredictionResults
    }

    class HoltWintersResults {
        +fittedvalues
        +aic
        +bic
        +forecast(steps) Series
        +model
    }

    CPICpiForecast --> SARIMAXResultsWrapper : model_food_long, model_nonfood_long
    CPICpiForecast --> SARIMAXResultsWrapper : sub_models (dict)
    CPICpiForecast --> HoltWintersResults : hw_sub_models (dict)
    CPICpiForecast --> HoltWintersResults : hybrid_sub_models (dict)
    CPICpiForecast --> SARIMAXResultsWrapper : hybrid_sub_models (dict)
```

#### 3.2 新增函数签名

**sarimax.py — `train_sub_models_hybrid()`**

```python
def train_sub_models_hybrid(
    data: pd.DataFrame,
    sub_endog_map: dict[str, str | None],  # {endog_col: exog_col}
    sub_best_orders: dict,                  # {endog_col: {order, seasonal_order, ...}}
    hw_params: dict,                        # {endog_col: {trend, seasonal, ...}}
    spring_cols: list[str] = None,          # 默认 ["spring_pre", "spring_dur", "spring_post"]
) -> tuple[dict[str, SARIMAXResultsWrapper | HoltWintersResults | None], dict[str, str]]:
    """逐子项混合训练：先 SARIMAX，失败回退 HW。

    Returns:
        (models, model_types)
        - models: {endog_col: model_or_none}
        - model_types: {endog_col: "sarimax" | "hw"}
    """
```

**forecaster.py — `forecast_sub_items_hybrid()`**

```python
def forecast_sub_items_hybrid(
    hybrid_models: dict[str, SARIMAXResultsWrapper | HoltWintersResults | None],
    model_types: dict[str, str],  # {endog_col: "sarimax" | "hw"}
    steps: int,
    exog_fut: pd.DataFrame = None,
    sub_endog_map: dict = None,   # SARIMAX 子项需要知道外生变量列名
) -> pd.DataFrame:
    """混合预测：按 model_type 分别调 get_forecast / forecast。

    Returns:
        pd.DataFrame, index=0..steps-1, 列为各 endog_col
    """
```

### 4. Program Call Flow

#### 4.1 Hybrid 模式训练流程 (`train_long_model`)

```mermaid
sequenceDiagram
    participant S as services.py
    participant E as engine.py
    participant SM as sarimax.py
    participant HW as hw_subitem.py

    S->>E: train_long_model(end_date)
    Note over E: food_sub_mode == "hybrid"

    E->>E: grid_search_hw_params()
    Note over E: 填充 self.hw_sub_params

    E->>E: grid_search_sub_orders()
    Note over E: 填充 self.sub_best_orders

    E->>SM: train_sub_models_hybrid(data, SUB_ENDOG_MAP, sub_best_orders, hw_sub_params)

    loop for each endog_col in SUB_ENDOG_MAP
        SM->>SM: train_single_sarimax(data, exog_cols, params, endog_col=endog_col)
        alt SARIMAX 成功 (model is not None)
            SM->>SM: model_types[endog_col] = "sarimax"
            SM->>SM: models[endog_col] = sarimax_model
        else SARIMAX 失败 (model is None)
            SM->>HW: train_single_hw(data, endog_col, hw_params[endog_col])
            HW-->>SM: hw_model | None
            SM->>SM: model_types[endog_col] = "hw"
            SM->>SM: models[endog_col] = hw_model
        end
    end

    SM-->>E: (hybrid_models, model_types)
    E->>E: self.hybrid_sub_models = hybrid_models
    E->>E: self.sub_model_types = model_types

    E->>SM: train_long_models(data, food_exog, nonfood_exog, long_params)
    SM-->>E: (model_food_long=None, model_nonfood_long, train_end_date)
    Note over E: model_food_long = None (子项合成模式)
```

#### 4.2 Hybrid 模式预测流程 (`forecast_long_cpi`)

```mermaid
sequenceDiagram
    participant S as services.py
    participant E as engine.py
    participant FC as forecaster.py
    participant SM as sarimax.py
    participant HW as hw_subitem.py

    S->>E: forecast_long_cpi(steps=12, exog_fut)
    Note over E: food_sub_mode == "hybrid"

    E->>FC: forecast_sub_items_hybrid(hybrid_sub_models, model_types, steps, exog_fut, SUB_ENDOG_MAP)

    loop for each endog_col, model in hybrid_sub_models
        alt model_type == "sarimax"
            FC->>SM: model.get_forecast(steps, exog=exog_fut[exog_cols])
            SM-->>FC: predicted_mean
        else model_type == "hw"
            FC->>HW: model.forecast(steps)
            HW-->>FC: predicted_mean
        end
    end

    FC-->>E: sub_pred DataFrame

    E->>SM: model_nonfood_long.get_forecast(steps, exog=...)
    SM-->>E: nf_pred, nf_se

    E->>FC: sub_synthesis_forecast(sub_pred, sub_w_vals, food_weight_pct, nf_pred)
    FC-->>E: result DataFrame (food_ring, cpi_ring)

    E->>E: 置信区间计算 (仅非食品 SE)
    E->>FC: _compute_cpi_yoy(cpi_ring, hist_ring, steps)
    FC-->>E: yoy_list

    E-->>S: 完整预测 DataFrame
```

#### 4.3 Hybrid 模式拟合值流程 (`get_prediction`)

```mermaid
sequenceDiagram
    participant S as services.py
    participant E as engine.py

    S->>E: get_prediction()
    Note over E: food_sub_mode == "hybrid"

    Note over E: 逻辑与 hw_synthesis / sub_synthesis 一致
    Note over E: 差异：遍历 self.hybrid_sub_models 而非 hw_sub_models

    loop for each endog_col, model in hybrid_sub_models
        alt model is not None
            E->>E: sub_fv_dict[endog_col] = model.fittedvalues
            Note over E: SARIMAX 和 HW 的 fittedvalues 属性名相同
        end
    end

    E->>E: nf_fv = model_nonfood_long.fittedvalues

    Note over E: 逐月加权合成 food_ring 拟合值
    Note over E: cpi_fv = food_fv * fw + nf_reindexed * (1 - fw)

    E-->>S: DataFrame with cpi_ring
```

#### 4.4 Hybrid 模式评估流程 (`eval_sub_items`)

```mermaid
sequenceDiagram
    participant S as services.py
    participant E as engine.py
    participant EV as evaluator.py
    participant HW as hw_subitem.py

    S->>E: eval_sub_items(start, end)
    Note over E: food_sub_mode == "hybrid"

    Note over E: 分别收集 sarimax 子项和 hw 子项

    par SARIMAX 子项评估
        E->>EV: evaluate_sub_items(data, sub_best_orders, sub_endog_map=SUB_ENDOG_MAP_sarimax_only, start, end)
        EV-->>E: sarimax_eval_df
    and HW 子项评估
        E->>HW: eval_sub_items_hw(data, hw_sub_models_only, start, end, sub_endog_list=hw_endog_list)
        HW-->>E: hw_eval_df
    end

    E->>E: pd.concat([sarimax_eval_df, hw_eval_df])
    E-->>S: 合并的评估 DataFrame
```

### 5. Anything UNCLEAR

| # | 问题 | 假设/处理方式 |
| --- | --- | --- |
| Q1 | 收敛判断标准是否加入 `mle_retvals.converged` 和 pvalues 检查？ | **首版仅用 `model is None` 判断**，与 PRD §5 一致。后续迭代增强。 |
| Q2 | `hw_synthesis` 模式是否立即标记 deprecated？ | 是，`train_long_model` 和 `forecast_long_cpi` 中 `hw_synthesis` 分支开头加 `logger.warning`。 |
| Q3 | 混合模式下子项评估是否需要分别报告 SARIMAX/HW 数量？ | 是，在评估汇总日志中输出 `SARIMAX: N个, HW: M个`。 |
| Q4 | `hybrid` 模式是否需要独立的网格搜索缓存？ | 不需要，复用 `grid_search_sub_orders` 和 `grid_search_hw_params`。 |
| Q5 | `SUB_ENDOG_MAP` 中值为 `None` 的子项（粮食/奶类/烟酒）如何处理？ | 这些子项没有外生变量，SARIMAX 训练必然失败，直接走 HW 回退。在 `train_sub_models_hybrid` 中检测 `exog_col is None` → 跳过 SARIMAX，直接 HW。 |

---

## Part B: Task Decomposition

### 6. Required Packages

```
无新增依赖包。所有功能使用现有 statsmodels + pandas + numpy。
```

### 7. Task List (ordered by dependency)

#### T01: 核心函数新增（sarimax.py + forecaster.py）

| 属性 | 值 |
| --- | --- |
| **Task ID** | T01 |
| **Task Name** | 新增 `train_sub_models_hybrid()` 和 `forecast_sub_items_hybrid()` |
| **Source Files** | `backend/src/apps/macro_analysis/infrastructure/cpi_engine/sarimax.py`, `backend/src/apps/macro_analysis/infrastructure/cpi_engine/forecaster.py` |
| **Dependencies** | 无 |
| **Priority** | P0 |

**修改点详情：**

**sarimax.py** — 文件末尾新增 `train_sub_models_hybrid()`：

- 位置：在 `compute_staged_fusion_weights` 之后（约 L710）
- 新增函数 `train_sub_models_hybrid(data, sub_endog_map, sub_best_orders, hw_params, spring_cols=None) -> tuple[dict, dict]`
- 实现逻辑：
  1. 遍历 `sub_endog_map` 的每个 `(endog_col, exog_col)`
  2. 如果 `exog_col is None` → 跳过 SARIMAX，直接调 `train_single_hw`
  3. 否则构建 `exog_cols = spring_cols + [resolved_exog]`，调 `train_single_sarimax`
  4. 如果返回 None → `logger.info("回退 HW")` → 调 `train_single_hw`
  5. 记录 `model_types[endog_col]` 和 `models[endog_col]`
  6. 日志输出汇总：`SARIMAX: N个, HW: M个, 失败: K个`

**forecaster.py** — 在 `sub_synthesis_forecast` 之后新增 `forecast_sub_items_hybrid()`：

- 位置：在 `sub_synthesis_forecast` 之后、`forecast_staged_cpi` 之前（约 L400）
- 新增函数 `forecast_sub_items_hybrid(hybrid_models, model_types, steps, exog_fut=None, sub_endog_map=None) -> pd.DataFrame`
- 实现逻辑：
  1. 遍历 `hybrid_models`
  2. 如果 `model_type == "sarimax"` → 构建 `exog_cols`，调 `model.get_forecast(steps, exog=exog_fut[exog_cols])`
  3. 如果 `model_type == "hw"` → 调 `model.forecast(steps)`
  4. 如果 model is None → 填 NaN
  5. 返回 DataFrame

#### T02: 实体默认值变更 + 配置常量（entities.py + config.py）

| 属性 | 值 |
| --- | --- |
| **Task ID** | T02 |
| **Task Name** | 默认值变更 + 可选配置常量 |
| **Source Files** | `backend/src/apps/macro_analysis/domain/entities.py`, `backend/src/apps/macro_analysis/infrastructure/cpi_engine/config.py` |
| **Dependencies** | 无 |
| **Priority** | P0 |

**修改点详情：**

**entities.py** L64：

```python
# 变更前
food_sub_mode: str = "hw_synthesis"
# 变更后
food_sub_mode: str = "hybrid"
```

同时更新 L63 注释：`# 食品子项建模模式："hybrid"（默认）/ "sub_synthesis" / "sub_exog" / "staged" / "hw_synthesis"（deprecated）`

**config.py** — 在 `SUB_HW_DEFAULT_PARAMS` 之后（约 L242）新增可选常量：

```python
# ═══════════════════════════════════════════════════════════════
#  Hybrid 混合模式配置
# ═══════════════════════════════════════════════════════════════

HYBRID_MODE_CONFIG = {
    "sarimax_first": True,        # SARIMAX 优先
    "fallback_to_hw": True,       # 失败回退 HW
    "convergence_check": "none",  # 收敛判断："none" | "mle_retvals" | "pvalues"
}
```

#### T03: engine.py 核心分支（6 处 hybrid 分支 + 实例属性 + deprecated 警告）

| 属性             | 值                                                                    |
| ---------------- | --------------------------------------------------------------------- |
| **Task ID**      | T03                                                                   |
| **Task Name**    | engine.py 新增 hybrid 模式全流程分支                                  |
| **Source Files** | `backend/src/apps/macro_analysis/infrastructure/cpi_engine/engine.py` |
| **Dependencies** | T01, T02                                                              |
| **Priority**     | P0                                                                    |

**修改点详情：**

**① `__init__` — 新增实例属性**（约 L77-81，在 `hw_sub_params` 之后）：

```python
self.sub_model_types = {}     # {endog_col: "sarimax" | "hw"}
self.hybrid_sub_models = {}   # {endog_col: model}
```

**② `__init__` — 默认值变更**（约 L77）：

```python
# 变更前
self.food_sub_mode = "sub_synthesis"
# 变更后
self.food_sub_mode = "hybrid"
```

**③ `train_long_model` — 新增 `hybrid` elif 分支**（约 L431，在 `hw_synthesis` 分支之前）：

```python
elif self.food_sub_mode == "hybrid":
    # ══ Hybrid 混合模式：SARIMAX优先 + HW回退 ══
    # 1. HW 参数网格搜索
    if not self.hw_sub_params:
        self.grid_search_hw_params()
    # 2. SARIMAX order 网格搜索
    if not self.sub_best_orders:
        self.grid_search_sub_orders()
    # 3. 混合训练
    from .sarimax import train_sub_models_hybrid
    self.hybrid_sub_models, self.sub_model_types = train_sub_models_hybrid(
        data=self.data,
        sub_endog_map=SUB_ENDOG_MAP,
        sub_best_orders=self.sub_best_orders,
        hw_params=self.hw_sub_params,
    )
    # 4. 只训练非食品模型
    from .sarimax import train_long_models
    self.model_food_long = None
    self._sub_exog_cols = None
    _, self.model_nonfood_long, self.train_end_date = train_long_models(
        data=self.data,
        food_exog=self.best_long_exog["food"],
        nonfood_exog=self.best_long_exog["nonfood"],
        long_params=self.long_params,
        train_window_months=self.train_window_months,
        end_date=end_date,
    )
```

**④ `hw_synthesis` 分支添加 deprecated 警告**（L431 和 L757）：

```python
elif self.food_sub_mode == "hw_synthesis":
    logger.warning("hw_synthesis 模式已废弃，建议切换到 hybrid 模式")
    # ... 原有代码不变
```

**⑤ `forecast_long_cpi` — 新增 `hybrid` 分支**（约 L757，在 `hw_synthesis` 分支之前）：与 `hw_synthesis` 分支结构相同，差异：

- 用 `forecast_sub_items_hybrid()` 替代 `forecast_sub_items_hw()`
- 子项预测汇总日志中按 `model_types` 区分输出

**⑥ `get_prediction` — 新增 `hybrid` 分支**（约 L559，在 `hw_synthesis` 分支之前）：与 `hw_synthesis` 分支结构相同，差异：

- 遍历 `self.hybrid_sub_models` 而非 `self.hw_sub_models`

**⑦ `eval_sub_items` — 新增 `hybrid` 分支**（约 L281）：

```python
if self.food_sub_mode == "hybrid":
    # 分别收集 SARIMAX 和 HW 子项
    sarimax_endog = [k for k, v in self.sub_model_types.items() if v == "sarimax"]
    hw_endog = [k for k, v in self.sub_model_types.items() if v == "hw"]

    dfs = []
    if sarimax_endog:
        sarimax_eval = evaluate_sub_items(
            data=self.data, sub_orders=self.sub_best_orders,
            sub_endog_map={k: SUB_ENDOG_MAP[k] for k in sarimax_endog},
            start=start, end=end,
        )
        dfs.append(sarimax_eval)
    if hw_endog:
        hw_eval = eval_sub_items_hw(
            data=self.data, hw_models={
                k: self.hybrid_sub_models.get(k) for k in hw_endog
            },
            start=start, end=end, sub_endog_list=hw_endog,
        )
        dfs.append(hw_eval)

    if dfs:
        return pd.concat(dfs, ignore_index=True)
    return pd.DataFrame()
```

**⑧ `forecast_with_sub_items` — 新增 `hybrid` 分支**（约 L970）：

```python
if self.food_sub_mode == "hybrid":
    from .forecaster import forecast_sub_items_hybrid, sub_synthesis_forecast

    sub_pred = forecast_sub_items_hybrid(
        self.hybrid_sub_models, self.sub_model_types, steps, exog_fut, SUB_ENDOG_MAP
    )
    sub_pred.index = exog_fut.index[:steps]
    # ... 后续与 hw_synthesis 分支相同（预测非食品 + 加权合成）
```

#### T04: services.py 缓存逻辑 + 拟合值提取适配

| 属性             | 值                                                   |
| ---------------- | ---------------------------------------------------- |
| **Task ID**      | T04                                                  |
| **Task Name**    | services.py 缓存跳过 + 子项拟合值提取适配 hybrid     |
| **Source Files** | `backend/src/apps/macro_analysis/domain/services.py` |
| **Dependencies** | T02, T03                                             |
| **Priority**     | P1                                                   |

**修改点详情：**

**① 缓存跳过逻辑**（约 L264）：

```python
# 变更前
if config.food_sub_mode in ("staged", "hw_synthesis"):
# 变更后
if config.food_sub_mode in ("staged", "hw_synthesis", "hybrid"):
```

原因：hybrid 模式的 `hybrid_sub_models` 和 `sub_model_types` 不可序列化（混合类型），跳过模型缓存。

**② 缓存命中时的子项模型训练**（约 L277-286）：

```python
# 新增 hybrid 分支
elif config.food_sub_mode == "hybrid":
    if not engine.hw_sub_params:
        engine.grid_search_hw_params()
    if not engine.sub_best_orders:
        engine.grid_search_sub_orders()
    if not engine.hybrid_sub_models:
        # 缓存命中时仍需训练子项混合模型
        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.sarimax import train_sub_models_hybrid
        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.config import SUB_ENDOG_MAP
        engine.hybrid_sub_models, engine.sub_model_types = train_sub_models_hybrid(
            data=engine.data,
            sub_endog_map=SUB_ENDOG_MAP,
            sub_best_orders=engine.sub_best_orders,
            hw_params=engine.hw_sub_params,
        )
```

**③ 子项拟合值提取**（约 L436-503）：

```python
# 变更前
if engine.food_sub_mode == "hw_synthesis":
    # HW 模式拟合值提取
else:
    # SARIMAX 模式拟合值提取

# 变更后
if engine.food_sub_mode == "hybrid":
    # Hybrid 模式：从 hybrid_sub_models 提取
    for endog_col, label in SUB_ENDOG_LABELS.items():
        model = engine.hybrid_sub_models.get(endog_col)
        # ... 其余逻辑相同（model.fittedvalues 属性名统一）
elif engine.food_sub_mode == "hw_synthesis":
    # HW 模式（不变）
else:
    # SARIMAX 模式（不变）
```

**④ 子项评估前的模型训练**（约 L436-443）：

```python
# 变更前
if engine.food_sub_mode == "hw_synthesis":
    ...
else:
    engine.grid_search_sub_orders()
    engine.train_sub_models()

# 变更后
if engine.food_sub_mode == "hybrid":
    # hybrid 模式在 train_long_model 中已完成子项训练，无需额外操作
    pass
elif engine.food_sub_mode == "hw_synthesis":
    ...
```

#### T05: 端到端验证 + 回归测试

| 属性 | 值 |
| --- | --- |
| **Task ID** | T05 |
| **Task Name** | 端到端验证 hybrid 模式 + 回归测试现有模式 |
| **Source Files** | `backend/src/apps/macro_analysis/infrastructure/cpi_engine/verify_hw.py`（参考）, 新建 `verify_hybrid.py` |
| **Dependencies** | T01, T02, T03, T04 |
| **Priority** | P1 |

**验证要点：**

1. 运行 `verify_hybrid.py`：加载数据 → `food_sub_mode="hybrid"` → 完整训练+预测流程
2. 验证日志输出：`SARIMAX: X个, HW: Y个` 的汇总统计
3. 验证预测结果：`cpi_ring` 和 `cpi_yoy` 无 NaN
4. 回归测试：`sub_synthesis`、`sub_exog`、`staged` 模式不受影响
5. `hw_synthesis` 模式仍可运行但输出 deprecated 警告

### 8. Shared Knowledge

```
- 所有 SARIMAX 模型类型为 statsmodels SARIMAXResultsWrapper
- 所有 HW 模型类型为 statsmodels HoltWintersResults
- SARIMAX 和 HW 都有 .fittedvalues 属性（pd.Series），可统一处理
- SARIMAX 预测用 model.get_forecast(steps, exog=...).predicted_mean
- HW 预测用 model.forecast(steps) 返回 pd.Series
- 收敛失败判断首版仅用 model is None
- hybrid_sub_models 和 sub_model_types 不参与模型缓存（不可序列化）
- sub_synthesis_forecast() 接口不变，统一用于加权合成
- 所有模式共用 nonfood SARIMAX 预测逻辑
- 置信区间仅基于非食品 SE（食品侧无 SARIMAX SE）
```

### 9. Task Dependency Graph

```mermaid
graph TD
    T01["T01: sarimax.py + forecaster.py<br/>新增 train_sub_models_hybrid()<br/>+ forecast_sub_items_hybrid()"]
    T02["T02: entities.py + config.py<br/>默认值变更 + 可选常量"]
    T03["T03: engine.py<br/>6处 hybrid 分支 + 实例属性<br/>+ deprecated 警告"]
    T04["T04: services.py<br/>缓存逻辑 + 拟合值提取适配"]
    T05["T05: 端到端验证<br/>verify_hybrid.py + 回归测试"]

    T01 --> T03
    T02 --> T03
    T02 --> T04
    T03 --> T04
    T03 --> T05
    T04 --> T05
```
