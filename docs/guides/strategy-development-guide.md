# 策略开发与组合设计文档

> **状态**：规划中 · 待后期开发 **日期**：2026-06-03 **范围**：量化分析 / 策略研究模块

---

## 一、现状梳理

### 1.1 策略来源

| 来源 | 位置 | 数量 | 加载方式 |
| --- | --- | --- | --- |
| 前端预定义策略 | `src/strategies/*.ts` | 13 | `defaultResearchStrategies` 直接导入 |
| 后端引擎策略库 | `backend/backtrader_engine/strategies/library/` | 119 | `useEngineLibrary` 动态加载 |

### 1.2 核心类型

```typescript
// src/strategies/types.ts — ResearchStrategy 关键字段
interface ResearchStrategy {
  id: string
  name: string
  category: string           // trend | mean_revert | momentum | ...
  assetType: string           // stock | futures | options
  version: number
  params: StrategyParameterField[]  // 结构化参数
  code: string               // backtrader Python 代码
  tags: string[]
  status: 'draft' | 'testing' | 'live' | 'archived'
  factorResearchLinks: StrategyResearchLink[]  // 因子关联
  versionHistory: StrategyVersion[]
  advancedConfig?: { ... }
}
```

### 1.3 策略开发流程（已实现）

```
从零开发           引擎库载入            因子组合
(src/strategies)   (library/)          (factor面板)
      │                 │                  │
      ▼                 ▼                  ▼
写TS定义params+code  选择策略+调参     正交化→加权
      │                 │                  │
      │           复制为"我的策略"          │
      │                 │                  │
      └────────┬────────┘                  │
               ▼                           │
        CodeEditorPanel                    │
        StrategyParamsBuilder              │
               │                           │
               ▼                           │
          保存草稿→版本化                   │
               │                           │
               ▼◄──────────────────────────┘
          进入回测验证
```

---

## 二、策略开发详细路径

### 2.1 路径A：前端预定义策略

在 `src/strategies/` 中新建文件，参考 `ma-crossover.ts`：

```typescript
import type { ResearchStrategy } from './types'

export const myStrategy: ResearchStrategy = {
  id: 'my-strategy', // 唯一ID
  name: '我的策略',
  category: 'trend', // 分类标签
  assetType: 'stock',
  version: 1,
  params: [
    // 结构化参数 → StrategyParamsBuilder 渲染
    {
      key: 'fast_period',
      label: '快线周期',
      type: 'number',
      defaultValue: 5,
      min: 2,
      max: 60,
      step: 1
    }
  ],
  code: `class MyStrategy(BaseStrategy): ...`, // backtrader Python 代码
  tags: ['自定义'],
  status: 'draft',
  factorResearchLinks: [] // 关联因子研究
}
```

然后在 `src/strategies/index.ts` 的 `defaultResearchStrategies` 数组中追加。

**适用**：完全自主开发的策略，需要版本管理和参数化编辑。

### 2.2 路径B：后端引擎策略库

每个引擎策略由 `config.yaml` + Python 代码组成：

```yaml
# backend/backtrader_engine/strategies/library/002_dual_ma/config.yaml
strategy:
  name: 'dual_ma'
  description: '双均线交叉策略'
  params:
    - key: 'fast_period'
      type: 'int'
      default: 5
    - key: 'slow_period'
      type: 'int'
      default: 20
  data:
    requires: ['close']
    frequency: 'daily'
  backtest:
    initial_cash: 100000
    commission: 0.001
```

前端操作流程（StrategyLibraryDrawer）：

1. **浏览** — 搜索/分类/来源筛选
2. **预览** — 查看参数和描述
3. **载入编辑器** — 代码进入 Monaco，参数进入 StrategyParamsBuilder
4. **复制为我的策略** — `duplicateEngineStrategy()` 转为用户草稿
5. **直接回测** — `goBacktestWithEngine()` 一键跳转

**适用**：基于已有策略快速调参或小幅修改。

### 2.3 路径C：因子研究→策略

通过因子分析路径间接构建多因子策略：

1. **单因子分析**（Stage 1）→ 筛选有效因子
2. **截面分析/正交化**（Stage 2）→ 去相关，得到正交因子集
3. **因子组合**（Stage 3）→ `FactorCompositionPanel` 加权合成综合信号
4. **导出到回测** → 综合信号进入回测验证

**适用**：多因子选股/择时策略，这是目前最成熟的"组合"路径。

---

## 三、策略组合：待开发

> **当前项目没有显式的"策略组合"机制**（无 StrategyComposer / PortfolioBuilder）。以下为规划方案，待排期开发。

### 3.1 组合方式概览

| 方案              | 实现思路                           | 复杂度 | 适用场景                 |
| ----------------- | ---------------------------------- | ------ | ------------------------ |
| **A. 代码层组合** | 同一策略类内组合多个指标/信号      | 低     | 快速原型，灵活但不可视化 |
| **B. 信号投票**   | 多策略各出信号，多数同意才执行     | 中     | 需要共识确认的趋势判断   |
| **C. 资金分配**   | 每个策略分配固定比例资金，独立运行 | 高     | 多策略并行跑的Portfolio  |
| **D. 层级组合**   | 因子→信号→策略→组合策略            | 高     | 机构级多因子+多策略体系  |
| **E. 元策略**     | 一个策略调度其他策略的启停         | 很高   | 自适应策略切换           |

### 3.2 推荐实现顺序

```
Phase 1（低成本高价值）
├── 代码层组合：在策略代码中手动组合（已有能力，无需新开发）
└── factorResearchLinks 增强：从"标注关联"升级为"运行时依赖声明"

Phase 2（中成本）
├── 信号投票组合器：StrategySignalVoter 组件
│   ├── 选择多个策略
│   ├── 配置投票权重/阈值
│   └── 生成组合信号 → 回测
└── 组合策略类型：ResearchStrategy 新增 runtimeType: 'composite'

Phase 3（高成本）
├── 资金分配组合器：PortfolioAllocator 组件
│   ├── 策略→资金比例
│   ├── 并行回测引擎
│   └── 组合净值曲线
└── 元策略调度器
```

### 3.3 Phase 1 详细设计：代码层组合模板

为引擎策略库新增组合策略模板，用户基于模板修改：

```python
# backend/backtrader_engine/strategies/library/composite_signal_vote/template.py
class CompositeSignalVoteStrategy(BaseStrategy):
    """信号投票组合策略 — 多个子策略投票，超过阈值则执行"""

    params = (
        ('vote_threshold', 0.6),   # 投票通过阈值（0~1）
        ('strategies', []),          # 子策略配置列表
    )

    def __init__(self):
        self.sub_indicators = {}
        for strat_conf in self.p.strategies:
            name = strat_conf['name']
            # 根据配置初始化各子策略的指标
            self.sub_indicators[name] = self._init_indicator(strat_conf)

    def next(self):
        buy_votes = sum(
            1 for ind in self.sub_indicators.values()
            if ind.should_buy()
        )
        sell_votes = sum(
            1 for ind in self.sub_indicators.values()
            if ind.should_sell()
        )
        total = len(self.sub_indicators)

        if buy_votes / total >= self.p.vote_threshold and not self.position:
            self.buy()
        elif sell_votes / total >= self.p.vote_threshold and self.position:
            self.sell()
```

### 3.4 Phase 2 详细设计：前端组合器

**新增组件**：`StrategyComposer.vue`

```
┌─────────────────────────────────────────────┐
│  策略组合器                                   │
├─────────────────────────────────────────────┤
│  ┌─────────┐  ┌─────────┐  ┌─────────┐     │
│  │ 策略A   │  │ 策略B   │  │ 策略C   │  +  │
│  │ MA交叉  │  │ RSI超买  │  │ 布林带  │     │
│  │ w=0.4   │  │ w=0.3   │  │ w=0.3   │     │
│  └─────────┘  └─────────┘  └─────────┘     │
│                                             │
│  组合方式: ○ 信号投票  ○ 资金分配  ○ 层级  │
│  投票阈值: [0.6] ────────○────────  │
│                                             │
│  [生成组合策略]  [直接回测]                  │
└─────────────────────────────────────────────┘
```

**数据模型扩展**：

```typescript
// types.ts 扩展
interface CompositeStrategy extends ResearchStrategy {
  runtimeType: 'composite'
  composition: {
    mode: 'signal_vote' | 'capital_alloc' | 'hierarchical'
    children: StrategyChild[]
    config: {
      voteThreshold?: number // 信号投票阈值
      capitalRatios?: Record<string, number> // 资金分配比例
    }
  }
}

interface StrategyChild {
  strategyId: string
  weight: number // 投票权重 / 资金比例
  paramsOverride?: Record<string, any> // 参数覆盖
}
```

### 3.5 factorResearchLinks 增强

当前 `factorResearchLinks` 仅为标注关联（factorId + note），建议升级为运行时依赖声明：

```typescript
interface StrategyResearchLink {
  factorId: string
  factorName: string
  note?: string
  createdAt: string
  // 🔜 新增
  dependency?: 'reference' | 'required' // reference=仅标注, required=运行时依赖
  signalWeight?: number // 该因子的信号权重（0~1）
}
```

- `reference`：仅标注关联（当前行为）
- `required`：运行时依赖，因子计算失败时策略降级或跳过

---

## 四、后端引擎策略库索引

| 目录                  | 策略名      | 分类     |
| --------------------- | ----------- | -------- |
| `library/001_*`       | ...         | 趋势跟踪 |
| `library/002_dual_ma` | 双均线交叉  | 趋势     |
| `library/003_*`       | ...         | 均值回归 |
| ...                   | （共119个） | ...      |

> 完整索引可由 `useEngineLibrary.loadEngineStrategies()` 动态获取。

---

## 五、关键文件索引

| 文件 | 职责 |
| --- | --- |
| `src/strategies/types.ts` | ResearchStrategy 等核心类型定义 |
| `src/strategies/index.ts` | 13个预定义策略导出 |
| `src/strategies/ma-crossover.ts` | 典型策略定义示例 |
| `src/views/quant-analysis/strategy/index.vue` | 策略研究主页面 |
| `src/views/quant-analysis/strategy/composables/useEngineLibrary.ts` | 引擎策略库加载与操作 |
| `src/views/quant-analysis/strategy/composables/useStrategyCrud.ts` | 策略 CRUD |
| `src/views/quant-analysis/strategy/components/StrategyLibraryDrawer.vue` | 统一策略库抽屉 |
| `src/views/quant-analysis/strategy/components/StrategyParamsBuilder.vue` | 结构化参数编辑器 |
| `src/views/quant-analysis/strategy/components/CodeEditorPanel.vue` | Monaco 代码编辑器 |
| `backend/backtrader_engine/strategies/base.py` | BaseStrategy 基类 |
| `backend/backtrader_engine/strategies/library/` | 119个引擎策略目录 |
| `src/views/quant-analysis/factor/components/FactorCompositionPanel.vue` | 因子组合面板 |

---

## 六、开发优先级建议

| 优先级 | 任务                                            | 预估工时 | 依赖                   |
| ------ | ----------------------------------------------- | -------- | ---------------------- |
| P0     | 代码层组合模板（引擎库新增 composite 模板策略） | 2d       | 无                     |
| P1     | factorResearchLinks 依赖类型增强                | 1d       | 无                     |
| P1     | StrategyComposer.vue 信号投票组合器             | 5d       | CompositeStrategy 类型 |
| P2     | 组合策略回测引擎支持                            | 3d       | 后端回测框架扩展       |
| P2     | 资金分配组合器                                  | 5d       | P1                     |
| P3     | 元策略调度器                                    | 8d       | P2                     |

---

> 本文档为规划性质，具体实现待排期。开发时请同步更新本文档。
