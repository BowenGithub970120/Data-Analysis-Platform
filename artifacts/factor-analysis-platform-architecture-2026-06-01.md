# 因子分析平台 — 系统架构设计

> 版本：v1.0 | 日期：2026-06-01 | 作者：高见远（Gao）— 架构师

---

## Part A：系统设计

### 1. 实现方案

#### 1.1 核心技术挑战

| # | 挑战 | 分析 | 方案 |
|---|------|------|------|
| C1 | 5Tab → 3Tab 合并 | `SingleFactorResearch` 和 `FactorAnalysisCharts` 存在 IC KPI / IC 图表重复；`AlphalensAnalysis` + `PortfolioAnalysis` + `FactorCorrelation` 功能高度耦合 | 按数据流合并：单标的时序 → 单因子Tab；截面多标的 → 多因子Tab；正交化 → 独立Tab |
| C2 | 双引擎调度 | `factor_engine`（时序IC/分组/IC衰减/自相关）和 `alphalens_engine`（截面标准化 Tear Sheet）职责边界不清，当前 `factor_service.py` 对 `easyxt_core.factor_analysis` 有硬依赖 | 明确分工：`factor_engine` 负责单标的时序分析 + 预处理管道；`alphalens_engine` 负责多标的截面 Tear Sheet。Service 层按 mode 路由 |
| C3 | EasyXT 废弃 | `easyxt_core/factor_analysis.py` 和 `easyxt_core/easy_xt_adapter/_factor.py` 需删除，但 `factor_service.run_real_factor_series` 和 `run_single_tear_sheet` 均依赖 `get_engine()` | 迁移数据获取路径到 `factor_engine.generate.formula_engine` + 统一 `DataAPI`，废弃后用 `factor_engine` 的 `compute_factor` 替代 |
| C4 | 策略反哺条冗余 | 3张 156px 高的卡片只展示几行字 | 合并为单行精简条（icStats KPI 条模式） |
| C5 | Composable 碎片化 | 6 个 composable 中 `useFactorState` 承载全部 ref + computed + chart 实例，难以按 Tab 隔离 | 按新 Tab 结构拆分为 3 套 composable（单因子/多因子/正交化），共享类型和常量不变 |

#### 1.2 框架和库选型

| 层 | 选型 | 理由 |
|----|------|------|
| 前端框架 | Vue 3 + Composition API | 已有代码库，延续技术栈 |
| 状态管理 | Pinia（store）+ composable（本地状态） | 符合现有模式 |
| UI 组件 | Element Plus（静态导入） | 项目工程铁律 |
| 样式 | Tailwind CSS + SCSS（`@use` 子文件自引依赖） | 现有方案 |
| 图表 | ECharts（ResizeObserver + DOM 尺寸检查） | 现有方案，不变 |
| 后端框架 | FastAPI (8002) | 现有方案 |
| 后端分层 | routers → services → modules（DDD） | 现有方案 |
| 因子引擎 | `factor_engine`（自有） | IC分析/分组回测/IC衰减/预处理管道/公式引擎 — 保留全部 |
| 截面引擎 | `alphalens_engine`（Alphalens 0.4.6） | 截面标准化 Tear Sheet — 保留，增加独立路由 |
| 验证 | ruff (py310, line-length=120) | 现有方案 |
| PDF导出 | reportlab | 现有方案 |

#### 1.3 架构模式

```
┌────────────────────────────────────────────────────────────┐
│                    前端 (Vue 3 SPA)                         │
│  index.vue (3-Tab 壳)                                      │
│  ├─ SingleFactorPanel.vue     ← 单因子分析                 │
│  ├─ MultiFactorPanel.vue      ← 多因子分析                 │
│  └─ OrthogonalPanel.vue       ← 因子正交化 (P2)           │
│                                                             │
│  Composable 拆分:                                           │
│  ├─ useSingleFactor.ts    (单因子状态+操作+图表)            │
│  ├─ useMultiFactor.ts     (多因子状态+操作+图表)            │
│  └─ useOrthogonal.ts      (正交化状态+操作, P2)           │
│  共享: types/factor.ts + constants/factor-ui.ts             │
└───────────────────────────┬────────────────────────────────┘
                            │ HTTP (Vite proxy /api/v1/factor/*)
┌───────────────────────────▼────────────────────────────────┐
│               后端 (FastAPI :8002)                           │
│  factor_router.py — 薄路由层                                │
│      ├─ POST /single          → factor_service              │
│      ├─ POST /tear-sheet      → alphalens_engine            │
│      ├─ POST /multi-factor    → factor_service + alphalens  │
│      ├─ POST /correlation     → factor_service              │
│      ├─ POST /orthogonal      → factor_engine (P2, 新增)    │
│      ├─ POST /analyze         → 统一入口（智能路由）         │
│      └─ GET  /catalog /status /demo                         │
│                                                              │
│  factor_service.py — 业务编排层                              │
│      ├─ 调度 factor_engine (时序分析)                       │
│      └─ 调度 alphalens_engine (截面分析)                    │
│                                                              │
│  factor_engine/ — 自有时序引擎                              │
│      ├─ analysis/  (IC/分组/IC衰减/IC自相关/序列化)         │
│      ├─ generate/  (公式引擎/因子生成)                      │
│      ├─ preprocess/ (去极值/标准化/中性化管道)               │
│      └─ operators/ (86个算子注册)                           │
│                                                              │
│  alphalens_engine.py — 截面标准化引擎                       │
│      └─ AlphalensEngine (IC/收益/换手率/Tear Sheet)        │
│                                                              │
│  ✗ easyxt_core/factor_analysis.py — 删除                    │
│  ✗ easyxt_core/easy_xt_adapter/_factor.py — 删除/忽略      │
└──────────────────────────────────────────────────────────────┘
```

---

### 2. 文件列表

#### 2.1 前端 — 新增

| 文件路径 | 说明 |
|----------|------|
| `src/views/quant-analysis/factor/components/SingleFactorPanel.vue` | 单因子分析面板（合并原 SingleFactorResearch + FactorAnalysisCharts） |
| `src/views/quant-analysis/factor/components/MultiFactorPanel.vue` | 多因子分析面板（合并原 AlphalensAnalysis + PortfolioAnalysis + FactorCorrelation） |
| `src/views/quant-analysis/factor/components/OrthogonalPanel.vue` | 因子正交化分析面板（P2 新增） |
| `src/views/quant-analysis/factor/composables/useSingleFactor.ts` | 单因子 composable（状态+操作+图表） |
| `src/views/quant-analysis/factor/composables/useMultiFactor.ts` | 多因子 composable（状态+操作+图表） |
| `src/views/quant-analysis/factor/composables/useOrthogonal.ts` | 正交化 composable（P2） |

#### 2.2 前端 — 修改

| 文件路径 | 变更说明 |
|----------|----------|
| `src/views/quant-analysis/factor/index.vue` | 5Tab → 3Tab；策略反哺条精简；删除旧 Tab 内容区 |
| `src/views/quant-analysis/factor/composables/index.ts` | 重写导出，对齐新 composable |
| `src/views/quant-analysis/factor/composables/useFactorState.ts` | 删除所有迁移到 useSingleFactor/useMultiFactor 的状态，仅保留页面级共享 |
| `src/views/quant-analysis/factor/composables/useFactorActions.ts` | 拆分动作到各子 composable，本文件改为薄转发 |
| `src/views/quant-analysis/factor/composables/useFactorCharts.ts` | 拆分图表逻辑到各子 composable，本文件清空或删除 |
| `src/views/quant-analysis/factor/composables/useFactorComputed.ts` | 拆分计算属性到各子 composable，本文件清空或删除 |
| `src/views/quant-analysis/factor/composables/useFactorFormatters.ts` | 保留（纯工具函数，各 composable 共享） |
| `src/views/quant-analysis/factor/composables/useStrategyScoring.ts` | 保留（仅 index.vue 使用） |
| `src/views/quant-analysis/factor/constants/factor-ui.ts` | 更新 `MODULE_TABS` 为 3 个 Tab 配置 |
| `src/views/quant-analysis/factor/types/factor.ts` | 新增 `OrthogonalRequest` / `OrthogonalResult` 类型 |
| `src/api/quant/factor.ts` | 新增 `analyzeOrthogonal` API + 类型；删除废弃端点 |

#### 2.3 前端 — 删除

| 文件路径 | 说明 |
|----------|------|
| `src/views/quant-analysis/factor/components/SingleFactorResearch.vue` | 被 SingleFactorPanel 替代 |
| `src/views/quant-analysis/factor/components/FactorAnalysisCharts.vue` | 被 SingleFactorPanel 替代 |
| `src/views/quant-analysis/factor/components/AlphalensAnalysis.vue` | 被 MultiFactorPanel 替代 |
| `src/views/quant-analysis/factor/components/PortfolioAnalysis.vue` | 被 MultiFactorPanel 替代 |
| `src/components/quant-analysis/FactorCorrelation.vue` | 被 MultiFactorPanel 内嵌替代 |

#### 2.4 后端 — 新增

| 文件路径 | 说明 |
|----------|------|
| `backend/modules/factor_engine/analysis/orthogonal.py` | 因子正交化分析模块（残差收益/增量信息/冗余检验） |
| `backend/modules/factor_engine/analysis/chart_serializer_orthogonal.py` | 正交化 ECharts 序列化（可选，也可合并入 orthogonal.py） |

#### 2.5 后端 — 修改

| 文件路径 | 变更说明 |
|----------|----------|
| `backend/routers/quant/factor_router.py` | 新增 `POST /orthogonal` 端点；更新 tags 描述；更新统一入口 mode 支持 |
| `backend/services/factor_service.py` | `run_real_factor_series` / `run_single_tear_sheet` 移除 `easyxt_core` 依赖，改用 `factor_engine`；新增 `run_orthogonal_analysis` |
| `backend/models/factor.py` | 新增 `OrthogonalRequest` / `OrthogonalResult` Pydantic 模型；`UnifiedAnalysisRequest.mode` 增加 `"orthogonal"` |
| `backend/modules/factor_engine/__init__.py` | 导出 `orthogonal` 模块 |
| `backend/modules/factor_engine/analysis/__init__.py` | 导出 `orthogonal` 模块 |

#### 2.6 后端 — 删除

| 文件路径 | 说明 |
|----------|------|
| `backend/easyxt_core/factor_analysis.py` | EasyXT 因子分析壳 — 废弃删除 |
| `backend/easyxt_core/easy_xt_adapter/_factor.py` | EasyXT Factor Library 适配 — 废弃删除/忽略 |

---

### 3. 数据结构和接口

#### 3.1 类图

```mermaid
classDiagram
    direction TB

    class FactorRouter {
        +analyze_single(req: SingleTearSheetRequest) dict
        +run_tear_sheet(req: TearSheetRequest) dict
        +analyze_multi_factor(req: MultiFactorRequest) dict
        +analyze_correlation(req: CorrelationRequest) dict
        +analyze_orthogonal(req: OrthogonalRequest) dict
        +analyze_unified(req: UnifiedAnalysisRequest) dict
        +get_factor_catalog() dict
        +get_status() dict
    }

    class FactorService {
        +get_factor_catalog() dict
        +get_engine_status() dict
        +get_demo_data(n_assets, n_dates) dict
        +run_single_tear_sheet(symbol, period, count, ...) dict
        +run_tear_sheet(prices, factors, ...) dict
        +run_multi_factor_analysis(prices_raw, factors, ...) dict
        +run_correlation_analysis(factors, method) dict
        +run_orthogonal_analysis(factors, target_factor) dict
        +export_factor_pdf(factor_name, symbol, ...) dict
    }

    class FactorEngine {
        +FactorAnalyzer : analyzer
        +FormulaEngine : formula
        +Pipeline : preprocess
        +OperatorRegistry : operators
    }

    class FactorAnalyzer {
        +factor_name: str
        +group_cnt: int
        +period: int
        +run(df) dict
    }

    class AlphalensEngine {
        +quantiles: int
        +periods: list~int~
        +max_loss: float
        +available: bool
        +prepare(prices, factors) dict
        +analyze_ic(prices, factors) dict
        +analyze_returns(prices, factors) dict
        +analyze_turnover(prices, factors) dict
        +run_full_tear_sheet(prices, factors) dict
    }

    class OrthogonalAnalyzer {
        +target_factor: str
        +control_factors: list~str~
        +run(df) dict
        +_regress_residual(df) DataFrame
        +_incremental_info(df) dict
        +_redundancy_test(df) dict
    }

    class SingleFactorPanel {
        +params: SingleFactorParams
        +icKpis: ICKpiItem[]
        +chartTabs: ChartTabItem[]
        +loadData() void
        +saveToLibrary() void
    }

    class MultiFactorPanel {
        +alphaParams: AlphaParams
        +multiParams: MultiParams
        +tearSheetResult: TearSheetResult
        +correlationMatrix: CorrelationResult
        +compositeResult: MultiFactorResult
        +runAnalysis() void
        +runCorrelation() void
    }

    class OrthogonalPanel {
        +orthogonalParams: OrthogonalParams
        +orthogonalResult: OrthogonalResult
        +runOrthogonal() void
    }

    FactorRouter --> FactorService : delegates
    FactorService --> FactorEngine : orchestrates (时序)
    FactorService --> AlphalensEngine : orchestrates (截面)
    FactorEngine --> FactorAnalyzer : contains
    FactorAnalyzer --> OrthogonalAnalyzer : composes (P2)
    SingleFactorPanel --> FactorService : calls /single
    MultiFactorPanel --> FactorService : calls /tear-sheet, /multi-factor, /correlation
    OrthogonalPanel --> FactorService : calls /orthogonal
```

#### 3.2 核心 TypeScript 类型（新增/变更）

```typescript
// === types/factor.ts 新增 ===

/** 因子正交化请求参数 */
export interface OrthogonalParams {
  targetFactor: string
  controlFactors: string[]
  symbols: string[]
  period: string
  count: number
  source?: string
  method: 'ols' | 'gruca'   // OLS回归 / Gram-Schmidt
}

/** 正交化分析结果 */
export interface OrthogonalResult {
  target_factor: string
  control_factors: string[]
  method: string
  residual_stats: {
    ic_mean: number
    icir: number
    ic_win_rate: number
    data_points: number
  }
  residual_chart: EChartsOption
  incremental_info: {
    incremental_ic: number
    incremental_icir: number
    explained_ratio: number
  }
  redundancy_test: {
    vif: number
    tolerance: number
    is_redundant: boolean
  }
}

/** 更新后的 Tab 定义 */
export interface ModuleTab {
  key: 'single' | 'multi' | 'orthogonal'
  label: string
  icon: string
}
```

#### 3.3 核心 Pydantic 模型（新增）

```python
# === models/factor.py 新增 ===

class OrthogonalRequest(BaseModel):
    """因子正交化分析请求"""
    target_factor: str = Field(..., description="目标因子名称")
    control_factors: list[str] = Field(..., min_length=1, max_length=10, description="控制因子列表")
    symbols: list[str] = Field(..., min_length=2, max_length=50, description="标的列表")
    period: str = Field(default="1d", description="K线周期")
    count: int = Field(default=250, ge=60, le=1000)
    source: str | None = Field(default="akshare")
    method: Literal["ols", "gruca"] = Field(default="ols", description="正交化方法")
    quantiles: int = Field(default=5, ge=2, le=10)


# === UnifiedAnalysisRequest.mode 更新 ===
class UnifiedAnalysisRequest(BaseModel):
    mode: Literal["single", "multi", "correlation", "orthogonal"] = Field(...)
    # ... 其余字段同前，新增 orthogonal 相关参数
```

#### 3.4 更新后的常量配置

```typescript
// === constants/factor-ui.ts 更新 ===

export const MODULE_TABS = [
  { key: 'single', label: '单因子分析', icon: 'ri-flashlight-line' },
  { key: 'multi', label: '多因子分析', icon: 'ri-stack-line' },
  { key: 'orthogonal', label: '因子正交化', icon: 'ri-git-merge-line' },
]
```

---

### 4. 程序调用流程

#### 4.1 单因子分析（合并后的流程）

```mermaid
sequenceDiagram
    participant U as 用户
    participant SFP as SingleFactorPanel
    participant API as factorApi
    participant R as factor_router
    participant S as FactorService
    participant FE as FactorEngine
    participant AE as AlphalensEngine

    U->>SFP: 选择标的+因子, 点击"加载"
    SFP->>API: analyzeSingle({symbol, factor_name, ...})
    API->>R: POST /api/v1/factor/single
    R->>S: run_single_tear_sheet(...)

    par 时序分析
        S->>FE: get_kline_data(symbol) → DataFrame
        S->>FE: compute_factor(df, factor_name) → Series
        S->>FE: FactorAnalyzer.run(df) → {ic_summary, group_stats, charts}
    and 截面分析
        S->>S: _build_prices_and_factors(peers)
        S->>AE: run_full_tear_sheet(prices, factors)
        AE-->>S: {ic_analysis, returns_analysis, turnover_analysis}
    end

    S-->>R: {kline, factor_values, factor_stats, tear_sheet, all_factors}
    R-->>API: {data, error, message}
    API-->>SFP: SingleFactorResult

    SFP->>SFP: 渲染 KPI 概览条 (IC均值/ICIR/胜率/数据量)
    SFP->>SFP: 渲染 el-tabs 图表区 (6个图表Tab)
    SFP->>SFP: 渲染统计表格 (因子描述 + 全因子IC概览)
```

#### 4.2 多因子分析（合并后的流程）

```mermaid
sequenceDiagram
    participant U as 用户
    participant MFP as MultiFactorPanel
    participant API as factorApi
    participant R as factor_router
    participant S as FactorService
    participant AE as AlphalensEngine

    U->>MFP: 配置多标的+多因子, 点击"分析"
    MFP->>API: getRealFactorSeries({symbols, factor_name, ...})
    API->>R: POST /real-factor-series
    R->>S: run_real_factor_series(...)
    S-->>MFP: {prices, factors}

    par 截面 Tear Sheet
        MFP->>API: runTearSheet({prices, factors, ...})
        API->>R: POST /tear-sheet
        R->>S: run_tear_sheet(...)
        S->>AE: run_full_tear_sheet(prices, factors)
        AE-->>MFP: {ic_analysis, returns_analysis, turnover_analysis}
    and 因子相关性
        MFP->>API: getCorrelation({factors})
        API->>R: POST /correlation
        R->>S: run_correlation_analysis(...)
        S-->>MFP: CorrelationResult
    and 组合因子
        MFP->>API: analyzeMultiFactor({prices, factors, method, ...})
        API->>R: POST /multi-factor
        R->>S: run_multi_factor_analysis(...)
        S->>AE: analyze_ic + analyze_returns (组合因子)
        S-->>MFP: MultiFactorResult
    end
```

#### 4.3 因子正交化分析（P2 新增）

```mermaid
sequenceDiagram
    participant U as 用户
    participant OP as OrthogonalPanel
    participant API as factorApi
    participant R as factor_router
    participant S as FactorService
    participant OA as OrthogonalAnalyzer

    U->>OP: 选择目标因子+控制因子, 点击"分析"
    OP->>API: analyzeOrthogonal({target_factor, control_factors, symbols, ...})
    API->>R: POST /orthogonal
    R->>S: run_orthogonal_analysis(...)

    S->>S: get_kline_data × N(symbols) → 构建 DataFrame
    S->>OA: OrthogonalAnalyzer.run(df)

    par 残差收益
        OA->>OA: _regress_residual(df) → residual Series
        OA->>OA: calc_ic_series(residual, return_col)
    and 增量信息
        OA->>OA: _incremental_info(df) → incremental IC / explained_ratio
    and 冗余性检验
        OA->>OA: _redundancy_test(df) → VIF / tolerance
    end

    OA-->>S: {residual_stats, residual_chart, incremental_info, redundancy_test}
    S-->>R: OrthogonalResult
    R-->>OP: {data, error, message}

    OP->>OP: 渲染残差收益图 + 增量信息卡 + 冗余检验表
```

---

### 5. 待明确事项

| # | 事项 | 假设 | 影响范围 |
|---|------|------|----------|
| U1 | `easyxt_core/factor_analysis.py` 中 `get_engine()` 还被 `factor_service.run_real_factor_series` 引用，迁移后需确认是否有其他模块依赖 | 假设仅有 `factor_service.py` 依赖，删除后改用 `factor_engine.generate.formula_engine` + `DataAPI` | 后端 service 层 |
| U2 | 正交化分析 (P2) 的 `OrthogonalAnalyzer` 具体算法选型 | 使用 OLS 残差正交化 + VIF 冗余检验，Gram-Schmidt 作为备选 | 后端 `orthogonal.py` |
| U3 | 前端 `FactorCorrelation.vue` 当前位于 `src/components/quant-analysis/`，重构后内嵌到 `MultiFactorPanel` | 迁移相关性热力图逻辑到 MultiFactorPanel 子区域 | 前端 MultiFactorPanel |
| U4 | 策略反哺条精简后的具体展示形式 | 合并为单行 KPI 条：`策略结论 | 评分 | 反哺建议`，一行内水平排列，高度 48px | 前端 index.vue |
| U5 | 批量 IC 弹窗是否保留在 index.vue | 保留，但入口按钮移到单因子 Tab 的参数面板中 | 前端 index.vue + SingleFactorPanel |
| U6 | `alphalens_engine.py` 中 `FACTOR_CATALOG` 和 `_BUILTIN_FACTORS` 与 `factor_engine` 的目录是否统一 | 统一由 `factor_engine` 提供因子目录，`alphalens_engine` 不再重复定义 | 后端 alphalens_engine.py |

---

## Part B：任务分解

### 6. 依赖包

```
# 前端 — 无新增依赖（全部沿用现有）
# 后端 — 无新增依赖（alphalens 0.4.6 已安装在 C:\ML\.venv）
```

### 7. 任务列表

#### T01: 项目基础设施 + 后端引擎迁移（删除 EasyXT + 重构 Service 路由）

**任务名称**：项目基础设施 & 后端引擎迁移  
**优先级**：P0  
**依赖**：无  
**源文件**：

| 操作 | 文件 |
|------|------|
| 删除 | `backend/easyxt_core/factor_analysis.py` |
| 删除 | `backend/easyxt_core/easy_xt_adapter/_factor.py` |
| 修改 | `backend/services/factor_service.py` — `run_real_factor_series` / `run_single_tear_sheet` 改用 `factor_engine` 路径 |
| 修改 | `backend/models/factor.py` — 新增 `OrthogonalRequest`；`UnifiedAnalysisRequest.mode` 增加 `"orthogonal"` |
| 修改 | `backend/routers/quant/factor_router.py` — 新增 `POST /orthogonal`；更新 tags；更新统一入口 |
| 修改 | `backend/modules/factor_engine/__init__.py` — 导出 orthogonal |
| 修改 | `backend/modules/factor_engine/analysis/__init__.py` — 导出 orthogonal |
| 新增 | `backend/modules/factor_engine/analysis/orthogonal.py` — OrthogonalAnalyzer 类 |
| 修改 | `backend/modules/alphalens_engine.py` — 移除重复的 `FACTOR_CATALOG` / `_BUILTIN_FACTORS`，改为从 `factor_engine` 导入 |
| 修改 | `src/api/quant/factor.ts` — 新增 `analyzeOrthogonal` + 类型；删除废弃端点 |
| 修改 | `src/views/quant-analysis/factor/constants/factor-ui.ts` — `MODULE_TABS` 更新为 3 Tab |
| 修改 | `src/views/quant-analysis/factor/types/factor.ts` — 新增正交化类型 |

**验收标准**：
- `from backend.easyxt_core.factor_analysis import get_engine` 在全项目中零引用
- `POST /api/v1/factor/single` 返回与重构前相同的数据结构
- `POST /api/v1/factor/orthogonal` 可正常调用（P2 允许返回 placeholder）
- ruff 检查通过

---

#### T02: 前端数据层重构（类型 + composable 拆分 + store 适配）

**任务名称**：前端数据层重构  
**优先级**：P0  
**依赖**：T01  
**源文件**：

| 操作 | 文件 |
|------|------|
| 新增 | `src/views/quant-analysis/factor/composables/useSingleFactor.ts` — 单因子状态+操作+图表逻辑 |
| 新增 | `src/views/quant-analysis/factor/composables/useMultiFactor.ts` — 多因子状态+操作+图表逻辑 |
| 新增 | `src/views/quant-analysis/factor/composables/useOrthogonal.ts` — 正交化状态+操作 |
| 修改 | `src/views/quant-analysis/factor/composables/useFactorState.ts` — 仅保留页面级共享状态（activeModule, showFactorLibrary, strategyBackfeed 等）；删除迁移到子 composable 的内容 |
| 修改 | `src/views/quant-analysis/factor/composables/useFactorActions.ts` — 拆分后改为薄转发 |
| 修改 | `src/views/quant-analysis/factor/composables/useFactorCharts.ts` — 拆分后清空或删除 |
| 修改 | `src/views/quant-analysis/factor/composables/useFactorComputed.ts` — 拆分后清空或删除 |
| 修改 | `src/views/quant-analysis/factor/composables/index.ts` — 重写导出 |
| 保留 | `src/views/quant-analysis/factor/composables/useFactorFormatters.ts` — 不变 |
| 保留 | `src/views/quant-analysis/factor/composables/useStrategyScoring.ts` — 不变 |

**验收标准**：
- 3 个新 composable 编译通过，无 TS 报错
- `useSingleFactor` 包含原 `SingleFactorResearch` + `FactorAnalysisCharts` 的全部数据和操作
- `useMultiFactor` 包含原 `AlphalensAnalysis` + `PortfolioAnalysis` + `FactorCorrelation` 的全部数据和操作
- 旧的 `useFactorState` 不再导出已迁移的 ref/computed

---

#### T03: 核心组件重构（3 个新面板组件 + 主页面重写）

**任务名称**：核心组件重构  
**优先级**：P0  
**依赖**：T02  
**源文件**：

| 操作 | 文件 |
|------|------|
| 新增 | `src/views/quant-analysis/factor/components/SingleFactorPanel.vue` — 合并原 SingleFactorResearch + FactorAnalysisCharts |
| 新增 | `src/views/quant-analysis/factor/components/MultiFactorPanel.vue` — 合并原 AlphalensAnalysis + PortfolioAnalysis + FactorCorrelation |
| 新增 | `src/views/quant-analysis/factor/components/OrthogonalPanel.vue` — 因子正交化面板 (P2) |
| 修改 | `src/views/quant-analysis/factor/index.vue` — 5Tab → 3Tab；策略反哺条精简为单行；删除旧组件引用 |
| 删除 | `src/views/quant-analysis/factor/components/SingleFactorResearch.vue` |
| 删除 | `src/views/quant-analysis/factor/components/FactorAnalysisCharts.vue` |
| 删除 | `src/views/quant-analysis/factor/components/AlphalensAnalysis.vue` |
| 删除 | `src/views/quant-analysis/factor/components/PortfolioAnalysis.vue` |
| 删除 | `src/components/quant-analysis/FactorCorrelation.vue` |

**验收标准**：
- 页面渲染 3 个 Tab：单因子分析 / 多因子分析 / 因子正交化
- 单因子分析 Tab 包含：参数面板 + KPI 概览条 + 6 图表 Tab + 统计表格
- 多因子分析 Tab 包含：参数面板 + Tear Sheet + 相关性热力图 + 组合分析
- 因子正交化 Tab 渲染占位骨架（P2）
- 策略反哺条精简为单行
- ECharts init 前检查 DOM 尺寸 + ResizeObserver
- flex 布局链完整
- 无 .ts 动态 import element-plus

---

#### T04: 样式 + 交互优化 + 边界场景

**任务名称**：样式与交互优化  
**优先级**：P1  
**依赖**：T03  
**源文件**：

| 操作 | 文件 |
|------|------|
| 修改 | `src/views/quant-analysis/factor/factor-common.scss` — 新增 KPI 概览条样式、正交化面板样式；移除旧策略反哺条 3 卡片样式 |
| 修改 | `src/views/quant-analysis/factor/components/SingleFactorPanel.vue` — KPI 精简行样式优化；图表空态提示；加载态骨架屏 |
| 修改 | `src/views/quant-analysis/factor/components/MultiFactorPanel.vue` — 相关性热力图样式；Tear Sheet 子 Tab 样式 |
| 修改 | `src/views/quant-analysis/factor/components/OrthogonalPanel.vue` — 骨架屏 + 占位样式 |
| 修改 | `src/views/quant-analysis/factor/index.vue` — 精简策略反哺条样式；暗色模式适配 |

**验收标准**：
- KPI 概览条单行展示 IC均值/ICIR/胜率/数据量，高度 ≤ 56px
- 图表空态提示友好（无数据时显示空态图标+文案）
- 暗色模式切换无样式错乱
- 响应式布局在 1280px / 768px 断点正常
- 所有交互按钮有 loading 态

---

#### T05: 集成测试 + 正交化模块实现（P2）

**任务名称**：集成测试 + 正交化完善  
**优先级**：P2  
**依赖**：T04  
**源文件**：

| 操作 | 文件 |
|------|------|
| 修改 | `backend/modules/factor_engine/analysis/orthogonal.py` — 实现完整 OLS 正交化 + Gram-Schmidt + VIF |
| 修改 | `backend/services/factor_service.py` — `run_orthogonal_analysis` 完整实现 |
| 修改 | `src/views/quant-analysis/factor/components/OrthogonalPanel.vue` — 替换占位为完整 UI |
| 修改 | `src/views/quant-analysis/factor/composables/useOrthogonal.ts` — 完整状态管理 |
| 新增 | `backend/tests/test_orthogonal.py` — 正交化单元测试 |
| 新增 | `backend/tests/test_factor_router_v2.py` — 路由集成测试 |
| 修改 | `backend/tests/test_factor_service.py` — service 层测试更新 |

**验收标准**：
- `POST /orthogonal` 返回完整正交化结果
- VIF > 10 时标记为冗余
- 增量 IC / ICIR 计算正确
- 残差收益 ECharts 图表正常渲染
- 所有后端测试通过

---

### 8. 共享知识

```
# API 协议
- 所有 API 响应格式: { data: T, error: null | string, message: string }
- DDD 路由前缀: /api/v1/<domain>，因子域 = /api/v1/factor
- HTTP 状态码: 200=成功, 422=参数错误, 500=服务端异常

# 前端工程规范
- 禁止 .ts 动态 import element-plus，一律静态导入
- Sass @use 子文件须自引依赖
- ECharts: init 前检查 DOM 尺寸 (>0) + ResizeObserver
- 布局 flex 链: .layout-content→.page-content→.art-full-height→.art-table-card→.art-table→.art-table__body-wrapper
  每层 flex-col + flex:1 + min-height:0
- authService: 必须直接 import { supabase } from '@/plugins/supabase'，禁止 barrel 间接导入

# 后端工程规范
- ruff: py310, line-length=120, 排除 library/ + alembic/versions/
- Service 层禁止直接 import router 层
- FactorEngine 为无状态纯函数集合（线程安全）
- AlphalensEngine 为有状态实例（quantiles/periods/max_loss），通过单例管理

# 数据流约定
- 单因子: symbol → factor_engine.get_kline_data + compute_factor → FactorAnalyzer.run → ECharts JSON
- 截面: symbols × factor → alphalens_engine.run_full_tear_sheet → JSON
- 正交化: target_factor + control_factors → OrthogonalAnalyzer.run → JSON
- 日期统一: ISO 8601 UTC (后端), 'YYYY-MM-DD' (前端展示)
```

### 9. 任务依赖图

```mermaid
graph TD
    T01[T01: 项目基础设施 & 后端引擎迁移<br/>P0]
    T02[T02: 前端数据层重构<br/>P0]
    T03[T03: 核心组件重构<br/>P0]
    T04[T04: 样式与交互优化<br/>P1]
    T05[T05: 集成测试 + 正交化完善<br/>P2]

    T01 --> T02
    T02 --> T03
    T03 --> T04
    T04 --> T05
```

> **注**：T01→T02→T03 是核心链路（P0），必须顺序执行。T04 可与 T03 部分并行（样式调整不阻塞功能开发）。T05 是 P2 低优先级，可后续迭代。
