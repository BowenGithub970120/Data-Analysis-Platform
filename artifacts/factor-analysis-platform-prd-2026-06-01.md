# 因子分析平台 PRD v1.0

> **版本**：v1.0 · **日期**：2026-06-01 · **状态**：待评审  
> **产品线**：量化研究 → 因子研究（`/quant-analysis/factor`）  
> **负责人**：许清楚（PM）

---

## 一、背景与问题诊断

### 1.1 现状痛点

通过代码审计，当前 `/quant-analysis/factor` 模块存在以下结构性问题：

| 问题 | 具体表现 | 影响 |
|------|---------|------|
| **Tab 语义重叠** | "单因子研究" 与 "Tear Sheet" 实质相同，只是数据来源不同 | 用户困惑，重复学习成本 |
| **模块割裂** | 5 个 Tab（单因子/相关性/组合/TearSheet/因子分析图）互相独立，数据不流通 | 无法形成完整研究流水线 |
| **EasyXT 强耦合** | `easyxt_core/factor_analysis.py` 仍有 EasyXT 私有调用痕迹 | 数据源切换困难，因子能力受限 |
| **分析维度缺失** | 无衰减分析、无交易成本评估、无正交化检验 | 因子有效性判断不完整 |
| **多因子能力弱** | 相关性只有热力图，组合分析缺风险归因，无正交化 | 无法支持多因子模型构建 |

### 1.2 目标

重新设计因子研究模块，以 **Alphalens + 自有引擎 + pyfolio** 为三层计算底座，构建完整的因子研究流水线，覆盖从单因子有效性验证到多因子模型组合的全链路分析需求。

**不复用 EasyXT 做因子分析计算**，EasyXT 仅作为数据获取通道（通过 DataAPI 降级链）。

---

## 二、目标用户 & 使用场景

### 2.1 用户画像

| 角色 | 特征 | 核心需求 |
|------|------|---------|
| **量化研究员** | 熟悉 Alphalens/因子投资框架，需要高效验证因子 | 快速运行全量 Tear Sheet，批量因子筛选 |
| **策略开发者** | 有编程基础，需要将因子研究结果接入回测 | 因子→策略的无缝衔接，因子值导出 |
| **风控分析师** | 关注因子风险特征和组合层面的暴露 | 因子相关性、正交化检验、组合风险归因 |

### 2.2 使用场景

1. **Alpha 挖矿**：从因子库中批量筛选 IC > 0.02 的有效因子
2. **因子深度验证**：对候选因子做完整七维评估（收益/预测/分组/稳定/交易成本/风险/衰减）
3. **多因子建模**：选出 N 个低相关性因子，正交化后合成组合因子，评估增量信息
4. **策略反哺**：因子分析结论直接推送到策略研究，辅助参数调优

---

## 三、产品架构设计

### 3.1 信息架构（重构后）

```
因子研究 /quant-analysis/factor
├── [全局] 资产类型切换（股票 / 期货 / 期权）
├── [全局] 数据源选择（auto/xtquant/akshare/tushare/csv）
│
├── Tab 1: 单因子分析                      ← 对应需求大纲 "单因子分析"
│   ├── 参数面板（因子/标的/周期/截面数/分组数/前向期）
│   ├── 概览卡片栏（IC均值/ICIR/胜率/最大分组超额）
│   └── 分析子Tab
│       ├── 收益能力   IC序列 + 累积IC + 分组年化收益
│       ├── 预测能力   IC分布直方图 + t检验 + p值热力图
│       ├── 分组收益   Quantile收益柱状图 + 多期分组收益表
│       ├── 稳定性     滚动IC + IC自相关 + 年度IC热力图
│       ├── 交易成本   因子换手率 + 成本调整后收益 + 净IC
│       ├── 风险特征   因子市值/Beta/行业暴露 + 尾部风险
│       └── 衰减特性   多lag IC衰减曲线 + 半衰期估算
│
├── Tab 2: 多因子对比                      ← 对应需求大纲 "多因子对比"
│   ├── 因子选择面板（最多8个）
│   ├── 指标对比表（IC/ICIR/换手/年化/最大回撤...）
│   ├── 相关性矩阵热力图
│   └── 累积IC收益对比折线图
│
├── Tab 3: 因子组合分析                    ← 对应需求大纲 "因子组合分析"
│   ├── 组合配置面板（合成方法：等权/IC-IR加权/自定义权重）
│   ├── 组合收益曲线 + vs 基准
│   ├── 组合风险分解（Brinson归因 / 因子暴露贡献）
│   └── 权重优化（最大化ICIR / 最小化相关性）
│
└── Tab 4: 因子正交化分析                  ← 对应需求大纲 "因子正交化分析"
    ├── 配置面板（基础因子 + 控制因子列表）
    ├── 残差收益（正交化后IC vs 原始IC）
    ├── 增量信息（R²提升量 + 信息系数增量）
    └── 冗余性检验（VIF / 条件数 / 共线性热力图）
```

> **注**：原 "Tear Sheet" Tab 合并进单因子分析（作为"分析子Tab"整体）；原 "因子分析图" Tab 折叠进各子Tab；移除重叠入口，保留因子库抽屉和批量IC检测弹窗。

### 3.2 计算引擎分层

```
前端请求
    ↓
factor_router.py（薄路由，参数校验）
    ↓
factor_service.py（业务编排）
    ↓
┌─────────────────────────────────────────────────┐
│          三层计算引擎                             │
│                                                  │
│  Alphalens          自有 factor_engine           │
│  ├─ tear_sheet      ├─ ic_analyzer               │
│  ├─ returns         ├─ ic_decay                  │
│  ├─ information     ├─ ic_autocorr               │
│  └─ turnover        ├─ group_backtest             │
│                     ├─ neutralize/outlier         │
│  pyfolio（可选）    └─ formula_engine（Alpha101）  │
│  └─ factor_exposure                              │
└─────────────────────────────────────────────────┘
    ↓
DataAPI.fetch_ohlcv()（数据获取，5源降级链）
```

---

## 四、功能详细说明

### 4.1 Tab 1：单因子分析

#### 4.1.1 参数面板（左栏）

| 参数 | 控件 | 说明 |
|------|------|------|
| 主标的 | Input + 查询按钮 | 触发截面自动构建 |
| 因子选择 | Select（含因子库入口） | 来自 `/api/v1/factor/catalog` |
| K线周期 | Select | 日/周/月 |
| 历史K线数 | Slider（60~1000） | 决定样本量 |
| 截面标的数 | Slider（10~100） | 自动构建截面时的对标数量 |
| 分组数(Quantiles) | Select（3/5/10） | 分位数 |
| 前向收益期 | Checkbox（1/5/10/20/60d） | 多期同时计算 |

#### 4.1.2 七维分析子Tab

**① 收益能力**
- 指标：IC均值、ICIR、IC胜率、分组年化收益（Q1~Q5）、多空组合年化超额
- 图表：IC序列折线图 + 累积IC面积图 + Quantile Bar Chart
- 数据来源：Alphalens `information.mean_information_coefficient` + `performance.factor_returns`

**② 预测能力**
- 指标：IC t统计量、p值、Spearman ρ
- 图表：IC分布直方图（含正态拟合曲线）+ 多期p值热力图（factor × period）
- 数据来源：Alphalens `information.factor_information_coefficient`

**③ 分组收益**
- 指标：各分位组年化收益、年化波动率、夏普比率、最大回撤
- 图表：分组年化收益柱状图（含误差棒）+ 多期分组收益热力图
- 数据来源：Alphalens `performance.factor_returns` + `tears.create_returns_tear_sheet`

**④ 稳定性**
- 指标：滚动IC（60日）、IC自相关（lag 1-5）、年度IC均值
- 图表：滚动IC带状图（均值±1σ）+ IC ACF柱状图 + 年度IC热力图
- 数据来源：自有 `ic_analyzer.py` + `ic_autocorr.py`

**⑤ 交易成本**
- 指标：因子换手率、成本调整后年化超额（按bp估算）、净IC
- 图表：换手率序列折线图 + 成本敏感性曲线（净超额 vs 单边bp）
- 数据来源：Alphalens `performance.factor_rank_autocorrelation` + 自有换手率计算

**⑥ 风险特征**
- 指标：市值因子相关性、Beta暴露、行业分布比例
- 图表：因子与市值/Beta散点图 + 行业暴露分布图 + Tail Risk统计表
- 数据来源：自有 `neutralize.py` 回归系数

**⑦ 衰减特性**
- 指标：lag 1~20 IC序列、半衰期（拟合指数衰减）
- 图表：IC衰减曲线（含置信带）+ 半衰期估算结果卡片
- 数据来源：自有 `ic_decay.py`

#### 4.1.3 概览KPI卡片

顶部固定显示 4 个核心指标（运行完成后展示）：

```
IC均值   ICIR    IC胜率   最大分组超额
0.038    1.24    61.2%    +8.7% p.a.
```

---

### 4.2 Tab 2：多因子对比

#### 4.2.1 因子选择面板
- 最多选 8 个因子，来自因子库或手动输入公式
- 公共参数：标的池、时间范围、K线周期、分组数

#### 4.2.2 指标对比表（P0）

| 因子名 | IC均值 | ICIR | IC胜率 | 换手率 | 年化超额 | 最大回撤 | 综合评分 |
|--------|--------|------|--------|--------|---------|---------|---------|

- 表头可排序，点击因子名高亮对应折线
- 综合评分 = 0.4×ICIR + 0.3×IC胜率 + 0.2×年化超额 + 0.1×(1-换手率) （可配置权重）

#### 4.2.3 相关性矩阵热力图（P0）
- Spearman / Pearson 切换
- 数值标注 + 颜色渐变（-1蓝 → 0白 → 1红）
- 点击格子可下钻查看两因子的散点图

#### 4.2.4 收益对比图（P0）
- 多因子累积IC折线图（时间轴对齐）
- 支持日/周/月滚动IC切换
- 图例可勾选显隐

---

### 4.3 Tab 3：因子组合分析

#### 4.3.1 组合配置
- 因子列表（从 Tab 2 继承或单独选择）
- 合成方法：等权 / IC-IR加权 / 自定义权重（拖动滑块）
- 再平衡频率：每日 / 每周 / 每月

#### 4.3.2 组合收益（P0）
- 组合累积收益曲线 vs 全A基准
- 指标卡：年化收益、夏普、最大回撤、Calmar
- 分组超额收益柱状图（Q1~Q5 组合）

#### 4.3.3 组合风险（P1）
- 风险分解饼图：市值/Beta/行业/残差
- 各因子的风险贡献热力图（日期×因子）
- 最大回撤详情（回撤段列表 + 水下曲线）

#### 4.3.4 权重优化（P1）
- 优化目标：最大化 ICIR / 最大化夏普 / 最小化相关性
- 约束条件：权重 ≥ 0，权重之和 = 1，单个因子 ≤ 40%
- 输出：优化权重 + 预期ICIR + 置信区间
- 计算方法：scipy.optimize.minimize（二次规划）

---

### 4.4 Tab 4：因子正交化分析

#### 4.4.1 配置面板
- 目标因子：选择要分析的主因子
- 控制因子：选择要剔除的公共因子（市值、Beta、行业哑变量等）
- 正交化方法：OLS 残差 / Gram-Schmidt / 风格因子中性化

#### 4.4.2 残差收益（P0）
- 正交化前后 IC 序列对比折线图
- 净信息比（正交化后ICIR / 原始ICIR）
- 残差因子的 Tear Sheet 简报（IC均值/胜率）

#### 4.4.3 增量信息（P0）
- 逐步回归：每加入一个控制因子，R² 变化柱状图
- 信息系数增量（∆ICIR）表格
- 判断：正交化是否有实质提升（∆ICIR > 0.05 视为有效）

#### 4.4.4 冗余性检验（P1）
- VIF（方差膨胀因子）计算：VIF > 5 标红警告
- 条件数（Condition Number）显示
- 因子对共线性热力图（Pearson |r| > 0.6 高亮）

---

## 五、交互设计规范

### 5.1 分析流程（主路径）

```
选标的 + 选因子 → 点"运行分析" 
→ Loading Skeleton（2-8s）
→ KPI卡片显示 → 子Tab逐步渲染（懒加载）
→ 支持导出 PDF / 保存到因子库收藏
```

### 5.2 状态设计

| 状态 | 表现 |
|------|------|
| 初始状态 | 提示"请选择因子和标的，点击运行" |
| 加载中 | Skeleton Placeholder + 进度提示文案 |
| 部分失败 | 失败的子Tab显示 ErrorPlaceholder，其他正常展示 |
| 无数据 | EmptyState 图示 + 原因说明（如"该因子在此标的池无有效截面"） |

### 5.3 因子库交互
- 抽屉展开：从右侧滑入，不遮挡主内容
- 收藏因子带 ⭐ 标记，Badge 显示收藏数
- 因子卡片：名称 + 类型标签 + 最近IC均值预览

### 5.4 批量IC检测（保留弹窗，优化交互）
- 新增：从因子库一键批量发送到检测队列
- 新增：检测结果可直接"加入多因子对比"

---

## 六、后端 API 规划

### 6.1 新增端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/v1/factor/single/comprehensive` | POST | 单因子七维完整分析（返回7个维度的结构化数据） |
| `/api/v1/factor/single/dimension` | POST | 单维度按需计算（dimension 参数指定） |
| `/api/v1/factor/compare` | POST | 多因子指标对比表（批量计算IC/ICIR等） |
| `/api/v1/factor/portfolio/returns` | POST | 组合收益分析 |
| `/api/v1/factor/portfolio/optimize` | POST | 权重优化（scipy二次规划） |
| `/api/v1/factor/orthogonal/decompose` | POST | 正交化分解（OLS残差/G-S） |
| `/api/v1/factor/orthogonal/redundancy` | POST | 冗余性检验（VIF/条件数） |

### 6.2 需保留端点（含修改）

| 端点 | 变更 |
|------|------|
| `POST /api/v1/factor/single` | 保留，但 response 结构扩展（增加 dimension 字段） |
| `POST /api/v1/factor/tear-sheet` | 保留，作为截面数据预处理入口 |
| `POST /api/v1/factor/multi-factor` | 保留，作为组合分析底层 |
| `POST /api/v1/factor/correlation` | 保留，多因子对比调用 |
| `GET  /api/v1/factor/catalog` | 保留 |
| `GET  /api/v1/factor/status` | 保留 |

### 6.3 需废弃端点

| 端点 | 原因 |
|------|------|
| `POST /api/v1/factor/analyze`（统一入口） | 语义模糊，新版各Tab直调具体端点 |
| `POST /api/v1/factor/export/pdf` | 迁移到前端直接渲染（jsPDF），减少服务器压力 |

### 6.4 核心数据结构

```python
# 单因子七维分析响应
class ComprehensiveFactorResult(BaseModel):
    factor_name: str
    symbol: str
    sample_size: int
    cross_section_size: int
    
    # 各维度结果（可按需懒加载）
    returns: ReturnsDimension | None
    predictability: PredictabilityDimension | None  
    quantile_returns: QuantileReturnsDimension | None
    stability: StabilityDimension | None
    turnover_cost: TurnoverCostDimension | None
    risk_profile: RiskProfileDimension | None
    decay: DecayDimension | None
    
    # 综合评分（0-100）
    composite_score: float
    score_breakdown: dict[str, float]
```

---

## 七、需求优先级

### P0（必须 · 本次交付）

- [ ] Tab 重构：4个Tab替换原5个Tab
- [ ] 单因子分析：收益能力 + 预测能力 + 分组收益 3个维度
- [ ] 多因子对比：指标对比表 + 相关性矩阵 + 收益对比图
- [ ] 后端新增 `/single/comprehensive` 和 `/compare` 端点
- [ ] 移除 EasyXT 直调逻辑，全走 `DataAPI.fetch_ohlcv()`

### P1（应该 · 下一迭代）

- [ ] 单因子分析：稳定性 + 交易成本 + 风险特征 3个维度
- [ ] 因子组合分析：组合收益 + 风险分解
- [ ] 因子正交化分析：残差收益 + 增量信息
- [ ] PDF导出迁移至前端（jsPDF/html2canvas）

### P2（可以 · 后续规划）

- [ ] 单因子分析：衰减特性维度
- [ ] 因子组合：权重优化（scipy二次规划）
- [ ] 因子正交化：冗余性检验（VIF/条件数）
- [ ] 批量IC检测 → 多因子对比 一键流转
- [ ] 因子评分配置化（权重可调）

---

## 八、技术约束 & 实现说明

### 8.1 引擎使用规则

| 计算任务 | 使用引擎 | 理由 |
|---------|---------|------|
| IC/ICIR/分组收益/换手率 | **Alphalens** | 标准实现，经过生产验证 |
| IC自相关/IC衰减/半衰期 | **自有 `ic_decay.py` + `ic_autocorr.py`** | 已有实现，精细化控制 |
| 因子预处理（去极值/中性化/标准化） | **自有 `preprocess/`** | 完整流水线，可定制 |
| 权重优化 | **scipy.optimize** | 标准库，稳定 |
| 因子暴露归因 | **pyfolio `factor_exposure.py`** | 已集成 |
| **数据获取** | **`DataAPI.fetch_ohlcv()`** | 统一降级链，禁止 EasyXT 直调 |

### 8.2 前端技术约束

- 延续 Vue 3 + Element Plus + ECharts
- 子Tab懒渲染：`v-if` 而非 `v-show`（避免同时挂载7个ECharts实例）
- 大型结果（>500KB）分页请求，避免单次传输过大
- 复用 `quant-common.scss` CSS变量

### 8.3 性能目标

| 场景 | 目标响应时间 |
|------|------------|
| 单因子单维度计算 | < 3s |
| 单因子七维完整分析 | < 15s（流式返回，先返回核心维度） |
| 多因子对比（8因子） | < 20s |
| 正交化分析 | < 10s |

---

## 九、待确认问题

| # | 问题 | 影响 | 建议 |
|---|------|------|------|
| 1 | 衰减分析的 lag 范围：默认 1-20 是否足够？期货/期权是否需要不同默认值？ | 低 | 按 1-20 实现，留参数可配 |
| 2 | 七维分析是否需要"综合评分"卡片？评分权重如何定义？ | 中 | P1 加入，权重先固定后可配 |
| 3 | 正交化方法是否需要支持 Gram-Schmidt？还是 OLS 残差已足够？ | 低 | P0 仅 OLS，P2 加 G-S |
| 4 | 多因子对比的截面数据：是否允许不同因子使用不同的时间范围？ | 高 | **建议强制对齐时间范围**，否则结果不可比 |
| 5 | 原有"策略反哺条"（桥接回策略研究）是否保留？ | 低 | 保留，位置移至页面底部 |

---

## 十、版本规划

| 版本 | 目标 | 包含功能 |
|------|------|---------|
| **v2.0（本次）** | 结构重建 + P0 | Tab重构 + 单因子3维 + 多因子对比 |
| **v2.1** | 完整七维 + 组合 | 单因子剩余4维 + 组合分析基础版 |
| **v2.2** | 正交化 + 优化 | 正交化全链路 + 权重优化 + PDF导出 |
| **v3.0（远期）** | 在线因子工厂 | 公式编辑器 + 因子仓库 + 批量回测集成 |

---

## 附录 A：竞品参考

| 产品 | 亮点 | 本平台借鉴点 |
|------|------|------------|
| **WorldQuant BRAIN** | 因子Sharpe/Turnover/Fitness多维打分 | 综合评分卡片 |
| **聚宽研究平台** | 因子分析 + 因子库 + 一键回测联动 | 因子库→策略反哺流程 |
| **优矿** | 因子自相关热力图（日历样式年度IC） | 年度IC热力图 |
| **米筐RiceQuant** | Alphalens集成 + 多因子IC对比 | 多因子对比Tab设计 |

---

## 附录 B：删除/整合内容说明

| 原有模块 | 处置方案 |
|---------|---------|
| `AlphalensAnalysis.vue`（原 "Tear Sheet" Tab） | 内容整合进 "单因子分析" Tab，组件移入 `components/single/` 子目录 |
| `FactorAnalysisCharts.vue`（原 "因子分析" Tab） | 图表分散到对应维度子Tab（IC图→收益能力，分组图→分组收益） |
| `PortfolioAnalysis.vue` | 重构为 Tab 3 "因子组合分析"，扩充风险分解和权重优化 |
| `SingleFactorResearch.vue` | 重构为 Tab 1 容器，原内容迁入 `dimensions/` 子组件 |
| `FactorCorrelation.vue` | 整合进 Tab 2 "多因子对比" → 相关性子Tab |
| `easyxt_core/factor_analysis.py` 的因子计算逻辑 | 迁移到 `modules/factor_engine/`，仅保留数据获取部分 |
