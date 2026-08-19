# ADR-009: 因子双引擎架构（factor_engine + Alphalens）

| 字段         | 值                                                                   |
| ------------ | -------------------------------------------------------------------- |
| **Status**   | Accepted                                                             |
| **Date**     | 2026-06-15                                                           |
| **Deciders** | GStack Team                                                          |
| **Tags**     | architecture, factor-analysis, dual-engine, alphalens, factor-engine |

## Context

GStack 量化分析平台需要同时支持两类因子相关能力：

| 能力域 | 描述 | 典型场景 |
| --- | --- | --- |
| **因子构建** | 自定义因子公式/类模式编写、因子表达式解析、因子批量生成 | 用户通过 Monaco 编辑器编写 `(CLOSE-REF(CLOSE,1))/REF(CLOSE,1)` 公式 |
| **因子分析** | 因子绩效评估、IC 分析、分层回测、IC 衰减、行业中性化 | 用户创建因子后评估其选股能力 |

项目早期（v1.0）的 EasyXT 因子分析模块将两类能力耦合在单一模块中（`easyxt_core/factor_analysis.py`），存在以下问题：

1. **职责混乱** — 因子计算和因子分析混在同一模块，修改计算逻辑可能影响分析结果
2. **依赖过重** — Alphalens（Quantopian 开源库）依赖 matplotlib，但 GStack 已迁移至 ECharts 渲染
3. **扩展困难** — 新增一种因子类型（如 Alpha191）需要同时修改计算和分析两部分的代码
4. **不可独立测试** — 因子计算单元测试需要 Alphalens 环境，形成虚假依赖
5. **旧模块已删除** — v2.0 清理中 EasyXT 因子分析已删除，但缺乏明确的架构替代方案文档

### 决策驱动因素

1. Alphalens 是行业标准，其 IC 分析、分层回测方法论被量化社区广泛接受，不可替代
2. 自定义因子（公式模式/类模式）需要独立的表达式引擎和算子库，与 Alphalens 内置因子体系不同
3. 两个引擎的数据格式天然不同：factor_engine 输出 `pd.Series`，Alphalens 消费 MultiIndex `pd.DataFrame`
4. 团队需要未来可替换任一引擎而不影响另一个（如将 Alphalens 替换为 pyfolio-reloaded）

### 考虑的方案

| 方案 | 优势 | 劣势 |
| --- | --- | --- |
| **单一 Alphalens 引擎** | 行业标准、文档丰富 | 无法支持自定义因子公式、无 AST 沙箱、扩展性差 |
| **单一自研引擎** | 完全可控、无外部依赖 | 重复造轮子、IC/分层回测方法论需自研验证、社区不认可 |
| **双引擎并存** | 各司其职、可独立演进 | 维护成本 ×2、数据格式转换开销、概念重复 |

## Decision

采用 **因子双引擎架构**：`factor_engine`（自研）负责因子构建，Alphalens（封装）负责因子绩效分析，通过 `factor_service.py` 协调层和 `UnifiedFactorRegistry` 统一入口。

### 1. 引擎职责边界

```
┌─────────────────────────────────────────────────────────┐
│                    factor_service.py                     │
│              （协调层：编排两引擎调用）                    │
├────────────────────────┬────────────────────────────────┤
│   factor_engine        │   AlphalensEngine               │
│   (backend/modules/    │   (backend/modules/             │
│    factor_engine/)     │    alphalens_engine.py)         │
├────────────────────────┼────────────────────────────────┤
│ 职责：                  │ 职责：                          │
│ • 因子公式解析          │ • 因子绩效分析（IC/IR）         │
│   (FormulaEngine)      │ • 分层回测 (group_backtest)     │
│ • AST 安全沙箱          │ • IC 衰减分析 (ic_decay)       │
│ • 因子生成器            │ • IC 自相关 (ic_autocorr)      │
│   (FactorGenerator)    │ • 行业中性化分析                │
│ • 86 算子库             │ • ECharts 图表序列化            │
│ • 预处理管线            │                                │
│   (极值/标准化/中性化)   │                                │
│ • 正交化分析            │                                │
│ • ORM 持久化模型        │                                │
│ • 因子目录管理           │                                │
├────────────────────────┼────────────────────────────────┤
│ 输入：pd.DataFrame      │ 输入：MultiIndex pd.DataFrame  │
│ (date/symbol/OHLCV)     │ (date × asset, factor values)  │
│ 输出：pd.Series         │ 输出：JSON (ECharts-ready)      │
└────────────────────────┴────────────────────────────────┘
```

### 2. factor_engine 内部结构

```
backend/modules/factor_engine/
├── __init__.py              # 公共 API 导出
├── operators/               # 86 算子库
│   ├── level0_core.py       # 核心算子（REF/MA/STD/SUM/...）
│   ├── level1_apply.py      # 应用算子（RANK/SCALE/WINSORIZE/...）
│   ├── level2_indicator.py  # 技术指标（RSI/MACD/BOLL/...）
│   └── registry.py          # 算子注册表 (FULL_REGISTRY)
├── generate/                # 因子生成框架
│   ├── formula_engine.py    # 公式引擎 (字符串→pd.Series)
│   ├── ast_sandbox.py       # AST 安全沙箱 (白名单+默认拒绝)
│   ├── factor_generator.py  # 因子生成器 (FactorBase/FactorGenerator)
│   └── custom/              # 自定义因子目录
├── analysis/                # 自研分析模块（因子层 - 非Alphalens）
│   ├── factor_analyzer.py   # FactorAnalyzer 一键分析入口
│   ├── ic_analyzer.py       # IC 序列计算 + 汇总统计
│   ├── group_backtest.py    # 分层收益计算
│   ├── ic_decay.py          # IC 衰减分析
│   ├── ic_autocorr.py       # IC 自相关分析
│   ├── orthogonal.py        # 正交化分析（P2 增量信息 + 冗余检验）
│   └── chart_serializer.py  # ECharts 图表序列化
├── preprocess/              # 预处理管线
│   ├── outlier.py           # 极值处理（MAD/百分位）
│   ├── standardize.py       # 标准化（Z-score/rank）
│   ├── neutralize.py        # 中性化（行业/市值）
│   └── pipeline.py          # PreprocessPipeline 组合器
└── models/                  # ORM 持久化
    ├── factor_definition.py   # 因子定义模型
    └── analysis_result.py     # 分析结果模型
```

### 3. 双引擎交互协议

两引擎通过 **MultiIndex DataFrame** 作为交换格式：

```python
# factor_engine 产出：单标的因子序列 → 拼接为截面
# factor_service.py 负责：
#   1. 批量获取 K 线 → DataAPI.fetch_ohlcv
#   2. 逐标的计算因子值 → factor_engine.compute_factor
#   3. 拼接为 MultiIndex DataFrame → AlphalensEngine 消费

# 数据流：
# pd.DataFrame (OHLCV)
#   → factor_engine.generate.FormulaEngine.eval()
#   → pd.Series (factor values per symbol)
#   → pd.concat([series1, series2, ...], keys=[symbol1, symbol2, ...])
#   → MultiIndex pd.DataFrame (date × asset)
#   → AlphalensEngine.prepare() / analyze_ic() / ...
#   → JSON (ECharts-ready)
```

协调入口在 `factor_service.py`：

| 协调函数 | 使用引擎 | 功能 |
| --- | --- | --- |
| `run_real_factor_series` | factor_engine + DataAPI | 批量拉K线 + 计算因子序列 |
| `run_single_tear_sheet` | factor_engine → AlphalensEngine | 单标的完整 Tear Sheet（含 IC/分层/多空） |
| `run_multi_factor_analysis` | AlphalensEngine | 多因子组合 IC/收益分析 |
| `run_correlation_analysis` | factor_engine | 因子截面相关性矩阵 |
| `run_orthogonal_analysis` | factor_engine.analysis.orthogonal | 因子正交化分析 |
| `run_tear_sheet` | AlphalensEngine | 多标的截面 Tear Sheet |

### 4. UnifiedFactorRegistry — 统一入口

`backend/factors/registry.py` 提供单一事实来源：

- **启动扫描**：自动发现 `backend/factors/{builtin,alpha101,alpha191,custom}/` 下的 `.py` 文件
- **按需加载**：不一次性导入所有因子类，通过 `importlib.util` 惰性加载
- **元数据缓存**：文件头注释 + 类属性提取，不执行代码即可获取因子目录
- **计算委托**：找到因子后调用 `compute()` 方法；公式模式委托 `FormulaEngine`
- **回退机制**：统一注册表 → factor_engine 内置 → Alphalens 内置 → DB 用户自定义

### 5. 废弃/迁移路线图

```
v1.0: EasyXT 因子分析（单模块，计算+分析耦合）
  └─ 已删除 ────────────────────────────────────────────┐
v2.0: 双引擎并存（当前状态，稳定）                         │
  ├─ factor_engine: 因子构建 + 自研分析                   │
  └─ AlphalensEngine: 行业标准绩效分析                    │
      └─ 未来可考虑统一的触发条件：                        │
          1. Alphalens 上游停止维护（最后 release 2021）   │
          2. factor_engine.analysis 功能追平 Alphalens    │
          3. 社区/团队不再依赖 Alphalens 标准输出格式       │
v3.0 (候选): 统一到 factor_engine.analysis
  └─ 删除 AlphalensEngine，analysis/ 子模块提供完整替代
```

## Consequences

### 正面

- **职责清晰** — 因子构建和因子分析物理隔离，独立测试、独立部署、独立演进
- **数据格式匹配** — factor_engine 专注 `pd.Series` 级别计算，Alphalens 消费其天然需要的 MultiIndex 格式
- **安全性** — AST 沙箱（`ast_sandbox.py`）提供白名单+默认拒绝策略，拦截 `import`/`exec`/属性遍历攻击，独立于 Alphalens
- **可替换性** — 任一引擎可独立替换：factor_engine 可升级算子库，Alphalens 可替换为 pyfolio-reloaded
- **社区认可** — Alphalens 输出格式被量化社区广泛认可，保留它降低了结果解释成本
- **统一入口** — `UnifiedFactorRegistry` + `factor_service.py` 屏蔽双引擎复杂性，调用方无需关心底层

### 负面

- **维护成本 ×2** — 两个引擎各有代码库、依赖、测试，团队需要同时理解两套体系
- **数据转换开销** — `pd.Series` → MultiIndex `pd.DataFrame` 的拼接操作涉及 `pd.concat`，大数据量时有内存开销
- **概念重叠** — `factor_engine.analysis.ic_analyzer` 与 Alphalens 内置 IC 分析功能重叠，可能产生不一致结果
- **依赖版本锁定** — Alphalens 最后更新于 2021 年，依赖 pandas 1.x，与 pandas 2.x 存在兼容风险

### 缓解措施

- **pandas 兼容层** — 所有 MultiIndex 操作封装在 `factor_service.py` 中，不暴露给调用方；若 pandas 版本升级导致 API 变化，仅在协调层修复
- **分析结果一致性** — 默认使用 Alphalens 输出作为"权威结果"，`factor_engine.analysis` 作为补充（正交化、相关性等 Alphalens 不覆盖的领域）
- **性能监控** — 对 `factor_service.py` 中的 `pd.concat` 操作添加耗时日志，数据量超阈值时触发告警
- **渐进统一** — 当 `factor_engine.analysis` 在 IC/分层回测上的结果与 Alphalens 偏差稳定在 1% 以内时，可启动统一评估

## Risks

| 风险 | 概率 | 影响 | 缓解 |
| --- | --- | --- | --- |
| Alphalens 与 pandas 2.x 不兼容 | 中 | 高 — 引擎不可用 | 锁定 pandas 版本；预留 pyfolio-reloaded 为备选 |
| MultiIndex 拼接性能瓶颈（>500 标的） | 中 | 中 — 分析超时 | 分批计算 + 异步任务；监控 `pd.concat` 耗时 |
| 双引擎分析结果不一致（如 IC 值差异 >5%） | 低 | 高 — 用户信任危机 | 默认以 Alphalens 为准；两引擎输出并排在 UI 标注来源 |
| 团队新人学习曲线陡峭 | 中 | 低 — 上手慢 | `factor_service.py` 作为唯一入口，新人无需直接操作任一引擎 |
| Alphalens 上游安全漏洞（供应链） | 低 | 中 — 需紧急修复 | Alphalens 为纯计算库无网络调用，攻击面有限；锁定版本 hash |
