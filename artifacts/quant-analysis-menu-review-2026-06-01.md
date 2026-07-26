# 量化分析菜单 — 产品设计评审报告

> 评审人：产品通（产品管理专家）  
> 评审日期：2026-06-01  
> 评审范围：`/quant-analysis` 菜单模块（前端 + 后端）  
> 评审方法：基于代码事实的逐项审查，非主观评价  

---

## 一、模块独立性评估

### 1.1 结论：完全独立 ✅

| 维度 | 状态 | 证据 |
|------|------|------|
| 前端路由 | 独立模块 | `src/router/modules/quant-analysis.ts`，自身路由文件，9 个子路由 |
| 前端视图 | 自包含 | `src/views/quant-analysis/` 下 9 页面、80+ 组件、40+ composable |
| 前端 API 层 | 独立目录 | `src/api/quant/` 下 15 个 API 客户端，不与其他模块 API 混用 |
| Pinia Store | 独立命名空间 | `quant-strategy` / `quant-backtest` / `quant-factor` 等 9 个专用 store |
| 样式体系 | 独立 SCSS | `quant-common.scss` + 各子页面 30+ 个 SCSS 分片 |
| 后端路由 | 双轨独立 | Legacy: `backend/routers/quant/` 下 13 个路由器；DDD: `backend/src/apps/backtest|strategies|trading|scheduler` |
| 数据库表 | 独立表前缀 | `quant_strategy_positions` / `quant_backtest_comparisons` 等，不与业务表混用 |
| 跨模块引用 | **零依赖** | 搜索 `src/views/{非quant目录}` 中无任何 `quant-analysis` 组件引用 |

**亮点**：量化分析模块在前端和后端都实现了严格自包含，删除该模块不会影响其他业务板块。这对独立迭代、团队拆分、功能开关都极为有利。

### 1.2 唯一耦合点（可接受）

- **量化API客户端** 通过 `src/api/quant/quant-analysis.ts` 使用独立基础路径 `/api/python/easyxt`，直接代理到后端端口 8002。其他量化 API 客户端（strategy.ts, backtrader.ts 等）使用 `/api/v1/*`。两套 API 路径体系在 `quant-analysis.ts` 内部通过 `authFetch` 桥接。
- **EasyXT 运行时依赖**：后端 `backend/easyxt_core/` 目录承载 WorldQuant 算子、QMT/QMT 检测等，属于量化专属依赖。

---

## 二、菜单设计评审

### 2.1 菜单结构总览

```
量化分析 (order: 6, 图标: ri-bar-chart-box-line)
├── 1. 策略研究     (ri-code-box-line)
├── 2. 策略回测     (ri-flask-line)
├── 3. 因子研究     (ri-flashlight-line)
├── 4. 模拟交易     (ri-exchange-dollar-line)
├── 5. 告警与通知   (ri-alarm-warning-line)
├── 6. 实验管道     (ri-test-tube-line)
├── 7. 工作流编辑器 (ri-flow-chart)
├── 8. 实盘交易     (ri-stock-line)
└── 9. 市场环境     (ri-pulse-line)
```

### 2.2 优点

| 编号 | 要点 | 事实依据 |
|------|------|----------|
| M1 | **菜单收敛做得好** | 注释明确说明模板中心、绩效Tear Sheet、网关管理、通知配置已并入主动作区，避免了菜单膨胀 |
| M2 | **排序合理** | 从策略研究 → 回测 → 因子 → 模拟交易，遵循量化研究自然工作流 |
| M3 | **图标语义明确** | 每个子菜单使用 Remix Icon 的具体图标，与功能语义匹配 |
| M4 | **统一布局模式** | 全部子页面使用 `pageWrapperClass: 'is-full-width'` 全宽布局，与业务模块（弹性布局）形成一致的差异化 |

### 2.3 问题

| 编号 | 问题 | 严重度 | 事实依据 | 建议 |
|------|------|--------|----------|------|
| P1 | **9 个子菜单过多** | 中 | 侧边栏量化分析展开后占据大量垂直空间，认知负荷高。对比：系统管理仅 4 项，业务分析 5 项 | 拆分为两个一级菜单：**量化研究** (策略/回测/因子/实验/市场环境) + **量化交易** (模拟交易/实盘交易/告警通知/工作流) |
| P2 | **i18n 中存在无效 key** | 低 | `zh.json:298` 定义了 `quantAnalysis.dashboard: "量化工具"`，但路由中无对应路径 | 清理无效 locale key |
| P3 | **工作流编辑器位置尴尬** | 中 | 工作流是连接策略→回测→因子的编排层，放在第 7 位（实验管道之后）不符合认知层次。用户期望工作流在策略回测之后 | 调整到第 3 位（或至少第 4 位），紧跟策略回测 |

---

## 三、页面完成度评审

### 3.1 各页面状态汇总

| 页面 | 成熟度 | 组件数 | Composable | 独立 SCSS | 证据 |
|------|--------|--------|------------|-----------|------|
| 策略研究 | ⭐⭐⭐⭐⭐ 生产就绪 | 10+ | 8 | 7 | 完整的 CRUD + 版本管理 + Monaco 编辑器 + 策略库 |
| 策略回测 | ⭐⭐⭐⭐⭐ 生产就绪 | 8 | 6 | 5 | 完整回测引擎 + 批量 + 优化 + 导出 |
| 因子研究 | ⭐⭐⭐⭐ 完善 | 4 | 6 | 1 | Alphalens 集成、多因子、相关性分析 |
| 模拟交易 | ⭐⭐⭐⭐ 完善 | - | 2 | 7 | 完整账户/订单/持仓管理 |
| 告警与通知 | ⭐⭐⭐⭐ 完善 | - | 4 | 8 | 多渠道通知 + 规则引擎 |
| 实验管道 | ⭐⭐⭐ Beta | - | 3 | - | 标记 "Beta，部分功能仍在开发中" |
| 工作流编辑器 | ⭐⭐⭐ Beta | - | 多 | - | 标记 "Beta，部分节点仍在开发中"，存在 `.bak` 文件 |
| 实盘交易 | ⭐⭐⭐ Beta | - | - | - | 标记 "Beta，实盘交易存在风险" |
| 市场环境 | ⭐⭐⭐⭐ 完善 | - | 3 | - | HMM + 监督学习，功能完整 |

### 3.2 Beta 功能管理问题（核心问题）

**事实**：9 个子页面中 3 个标注为 Beta（实验管道、工作流编辑器、实盘交易）。这带来以下问题：

| 问题 | 严重度 | 说明 |
|------|--------|------|
| **无 Beta 毕业标准** | 高 | 代码中未找到任何 Beta 功能的退出条件、时间表或完成标准。用户无法知道这些功能何时稳定 |
| **工作流 .bak 文件** | 中 | `src/views/quant-analysis/workflow/index.vue.bak` 存在，暗示曾有大改动或有未完成的迁移 |
| **Beta 描述模糊** | 中 | "部分功能仍在开发中" / "部分节点仍在开发中" 过于笼统，用户不知道哪些路径可用 |
| **实验管道与工作流功能重叠** | 高 | 两个 Beta 功能都在做策略编排和批量运行：实验管道的 AI Pipeline 和工作流编辑器拖拽编排解决相似问题 |

### 3.3 死代码 / 冗余

| 位置 | 问题 | 建议 |
|------|------|------|
| `strategy/index.vue:214` | `canAccessStrategyResearch = computed(() => true)` 硬编码为 true，但模板中有 `AccessStateBlock` 组件 | 移除死代码或接入真实权限判断 |
| `notification/index.vue` | 通知配置页面仍存在，但路由注释声称已并入告警与通知 | 确认是否已完全迁移，若已迁移则删除 |
| `gateway/index.vue` | 网关管理页面仍存在，但路由注释声称已并入实盘交易 | 同上 |

---

## 四、UX 设计评审

### 4.1 优点

| 编号 | 要点 | 证据 |
|------|------|------|
| U1 | **统一的 Hero 区域模式** | 所有页面使用 `PageHeader.vue` 或自定义 Hero，保持 `glass-card` + eyebrow + title + description 统一结构 |
| U2 | **暗黑主题覆盖完整** | `quant-common.scss` 和 `PageHeader.vue` 均有 `.theme-dark` 样式覆盖 |
| U3 | **模拟交易 Mock 警示** | `paper-trade/index.vue:4` 使用黄色横幅明确标注 "模拟交易 [MOCK] 环境" |
| U4 | **页面间导航** | 模拟交易提供"去实盘交易""策略回测"跳转按钮，形成自然的用户流转路径 |
| U5 | **响应式支持** | `PageHeader.vue` 和多个页面包含 `@media` 断点适配 |

### 4.2 问题

| 编号 | 问题 | 严重度 | 事实依据 |
|------|------|--------|----------|
| U1 | **实盘交易默认 Crypto 倾向** | 高 | 下单表单 placeholder 为 `BTC/USDT`，与项目整体股票/A股定位不符 |
| U2 | **模拟交易 banner 样式不统一** | 低 | `pt-mock-banner` 使用独立样式而非全局设计系统中的提示组件 |
| U3 | **实验管道 placeholder 图表** | 低 | `experiment/index.vue:225` 使用 `.exp-detail-chart-placeholder` 类名，暗示图表区尚未实现 |
| U4 | **工作流编辑器节点面板过长** | 低 | 多组可折叠节点（数据源/因子/策略/回测/通知），初始展开时左侧面板可能溢出 |

---

## 五、数据流与架构评审

### 5.1 Store 设计

```
quant-strategy.ts     — 策略 CRUD + 版本状态
quant-backtest.ts     — 回测运行状态与结果
quant-factor.ts       — 因子研究状态
quant-shared.ts       — 跨页面共享参数
quant-datasource.ts   — 数据源管理
quant-workflow.ts     — 工作流状态
quant-experiment.ts   — 实验管道状态
quant-exchange.ts     — 交易所连接状态
quant-event-bus.ts    — 跨组件事件总线
```

**评语**：Store 拆分粒度合理，每个领域独立管理。`quant-shared` 作为共享层是好的设计模式。`quant-event-bus` 用于跨组件通信，与 Pinia 形成互补。

### 5.2 API 层双轨问题

**事实**：量化 API 客户端存在两套路径体系：

| 路径体系 | 用途 | 代理目标 |
|-----------|------|----------|
| `/api/v1/*` | 策略/回测/因子/模拟交易/监控/工作流 | FastAPI (端口 8002) |
| `/api/python/easyxt/*` | EasyXT 行情/因子/风险/交易 | FastAPI (端口 8002, 路径转换) |

**问题**：`/api/python/easyxt` 路径前缀使用了「技术路径」命名（`python` 暴露实现细节），不符合 RESTful 命名惯例。建议统一为 `/api/v1/quant-data/*` 或 `/api/v1/easyxt/*`。

---

## 六、安全与权限评审

| 维度 | 状态 | 证据 |
|------|------|------|
| RBAC 路由级 | ✅ 完善 | 所有 9 个子路由均设置 `roles: ['R_SUPER', 'R_ADMIN']` |
| RBAC API 级 | ✅ 完善 | 后端所有量化路由使用 `Depends(get_current_user)` |
| 组件级权限 | ⚠️ 虚设 | `strategy/index.vue` 中 `canAccessStrategyResearch = computed(() => true)` 硬编码 |
| 实盘交易风险提示 | ✅ 有 | `live-trading/index.vue:8` 明确警告 "实盘交易存在风险，请谨慎使用" + Beta 标签 |

---

## 七、技术债清单

| 编号 | 项目 | 类型 | 严重度 | 位置 |
|------|------|------|--------|------|
| TD1 | `.bak` 文件残留 | 代码清理 | 低 | `workflow/index.vue.bak` |
| TD2 | 死代码 `canAccessStrategyResearch` | 冗余逻辑 | 低 | `strategy/index.vue:214` |
| TD3 | 未使用的 locale key `quantAnalysis.dashboard` | 配置清理 | 低 | `zh.json:298` |
| TD4 | 通知/网关页面未删除但声称已合并 | 不一致 | 中 | `notification/index.vue`, `gateway/index.vue` |
| TD5 | `/api/python/easyxt` 路径泄露技术栈 | 命名 | 低 | `src/api/quant/quant-analysis.ts:14` |

---

## 八、综合评价

### 8.1 评分卡

| 评审维度 | 评分 (1-10) | 说明 |
|----------|-------------|------|
| 模块独立性 | 9.5/10 | 近乎完美的自包含，零跨模块引用 |
| 菜单设计 | 7/10 | 收敛意识好，但 9 项过多，工作流位置不当 |
| 功能完整度 | 7.5/10 | 核心链路完整，Beta 功能拖累整体 |
| UX 一致性 | 8/10 | Hero 模式统一，暗黑主题完善，细节有打磨空间 |
| 代码质量 | 8/10 | Composable 拆分好，Store 设计合理，存在少量死代码 |
| 安全性 | 8.5/10 | RBAC 全面覆盖，实盘交易风险提示到位 |
| 可维护性 | 7/10 | 独立性强是优势，但 Beta 管理混乱降低可维护性 |

**综合评分：8.0/10**

### 8.2 一句话总结

> 量化分析模块是一个设计良好、高度自包含的产品模块。核心链路（策略→回测→因子→交易）功能完整、UX 统一。主要问题集中在 Beta 功能管理混乱（3/9 页面为 Beta 且无毕业标准）、菜单项过多（9 项）、以及少量技术债清理。

---

## 九、改进建议（优先级排序）

### P0 — 建议立即处理

| 序号 | 建议 | 理由 |
|------|------|------|
| 1 | **为 3 个 Beta 功能制定毕业计划** | 当前 Beta 状态模糊，用户和开发方都无法判断功能成熟度。建议每个 Beta 功能定义：完成标准（DoD）、剩余待开发项清单、预计毕业版本 |
| 2 | **实验管道 vs 工作流编辑器功能去重** | 两个 Beta 功能存在明显定位重叠。建议明确分工：工作流编辑器 = 可视化策略编排，实验管道 = A/B 批量对比实验（实验管道使用工作流编辑器产出的工作流） |

### P1 — 建议下个迭代处理

| 序号 | 建议 | 理由 |
|------|------|------|
| 3 | **拆分量化分析菜单** | 拆为"量化研究"+"量化交易"两个一级菜单，降低单个菜单的信息密度 |
| 4 | **调整工作流编辑器菜单位置** | 移至第 3 位，紧跟策略回测之后，符合"策略→编排→回测"的认知流 |
| 5 | **清理死代码** | 删除 `.bak` 文件、合并后未清理的通知/网关页面、硬编码的 `canAccessStrategyResearch` |

### P2 — 建议列入 backlog

| 序号 | 建议 | 理由 |
|------|------|------|
| 6 | **统一下单表单 placeholder** | 实盘交易 placeholder 改为 A 股风格 (`000001.SZ`) 而非 `BTC/USDT` |
| 7 | **统一 API 路径命名** | `/api/python/easyxt` → `/api/v1/quant-data` 或其他语义化路径 |
| 8 | **清理无效 locale key** | 删除 `quantAnalysis.dashboard` 等未使用配置 |
| 9 | **添加实验管道图表实现** | 当前为 placeholder 占位，应接入实际图表库 |

---

## 附录 A：模块规模统计

| 指标 | 数量 |
|------|------|
| 前端子页面 | 9 |
| 前端组件 | 80+ |
| 前端 Composable | 40+ |
| 前端 SCSS 文件 | 33 |
| 前端 API 客户端 | 15 |
| Pinia Store | 9 |
| 后端 Legacy 路由器 | 13 |
| 后端 DDD App | 4 |
| 后端 Service 文件 | 12+ |
| 数据库专用表 | 9+ |
| 代码行数估算 | ~15,000+ (前后端合计) |

## 附录 B：数据源与依赖

量化分析模块的数据源覆盖：
- `akshare` — A 股数据
- `xtquant` / QMT — 券商量化终端
- `tushare` — 金融数据接口
- `xqshare` — 雪球数据
- `csv` — 本地文件导入
- EasyXT — 自研量化因子引擎 (50+ 因子类型)
