# PRD: QuantDinger + Panda Quantflow 融合产品需求文档

**项目名称**: art-supabase-pro-quant-fusion
**编程语言**: Vue 3 + Pinia + Element Plus + Tailwind CSS (前端) / FastAPI + SQLite (后端)
**原始需求**: 将 QuantDinger 和 Panda Quantflow 两个开源项目的核心能力融合到当前 art-supabase-pro-master 项目中，补齐可视化工作流编排、自动化实验管道、实盘交易、信号通知、市场环境识别与策略评分等缺失能力，同时严格遵循现有技术栈和架构。

---

## 1. 产品目标

| # | 目标 | 说明 |
|---|------|------|
| G1 | **量化研究提效** | 通过可视化工作流编排 + 自动化实验管道，将策略研发从"手动逐一调参"升级为"拖拽编排+批量优化"，将策略迭代周期从天级缩短到小时级 |
| G2 | **策略生命周期闭环** | 打通策略研发→回测验证→市场环境适配→实盘执行→信号通知的完整链路，让用户在一个平台内完成从想法到交易的全程 |
| G3 | **渐进式能力叠加** | 不破坏现有 128 策略 + 双引擎回测 + 因子分析的能力，通过抽象层和适配器模式增量融合，确保每个 Phase 独立可交付、可回退 |

---

## 2. 用户故事

### US1: 可视化工作流编排（来源: Panda）
> As a 量化研究员, I want to 通过拖拽节点搭建因子计算工作流 so that 我不需要写代码就能组合数据处理→因子构建→因子分析的全流程

### US2: 自动化参数优化（来源: QD）
> As a 策略开发者, I want to 配置参数空间后一键启动网格/随机/DE/TPE 优化实验 so that 我能系统性地寻找最优参数组合而不是手动猜测

### US3: 市场环境识别与策略适配（来源: QD）
> As a 策略开发者, I want to 系统自动识别当前市场环境（趋势/震荡/高波动）并推荐适配策略族 so that 我的策略选择有数据依据而不是凭直觉

### US4: 策略多维评分与排名（来源: QD）
> As a 量化研究员, I want to 对回测结果进行多维度加权评分（收益/夏普/最大回撤/稳定性）并自动排名 so that 我能客观地比较不同策略变体的优劣

### US5: 交易所连接与实盘交易（来源: QD）
> As a 交易员, I want to 连接 Binance/Bitget 交易所账户并发送策略信号下单 so that 回测验证后的策略可以直接对接实盘而不需要手动操作

### US6: 信号通知推送（来源: QD）
> As a 交易员, I want to 在策略产生交易信号时通过 Webhook/Telegram/邮件收到通知 so that 我不会错过重要交易机会

### US7: 工作流复用与共享（来源: Panda）
> As a 量化研究员, I want to 保存和加载工作流模板 so that 我能复用常见的分析流程（如因子IC分析流水线）而不需要每次从零搭建

### US8: 实验进度实时追踪（来源: QD）
> As a 策略开发者, I want to 在实验运行过程中实时查看当前轮次/候选者/评分进度 so that 我能判断实验是否值得继续等待或提前终止

---

## 3. 需求池

### P0: Must Have（Phase 0-1 核心基座）

| ID | 需求 | 来源 | 前端/后端 | 说明 |
|----|------|------|-----------|------|
| P0-01 | BacktestRunner Protocol 抽象层 | 新增 | 后端 | 定义统一回测接口 Protocol，让现有 BacktraderEngine 和未来引擎都可通过适配器调用，不替换现有引擎 |
| P0-02 | MarketRegimeService 移植 | QD | 后端 | 市场环境识别纯算法（170行），检测趋势/震荡/高波动/过渡期，零外部依赖 |
| P0-03 | StrategyScoringService 移植 | QD | 后端 | 策略多维评分纯算法（80行），支持环境自适应权重，零外部依赖 |
| P0-04 | @work_node 装饰器 + BaseWorkNode + WorkNodeRegistry | Panda | 后端 | 插件节点系统核心（纯 Python），`@work_node` 注册 + `BaseWorkNode` ABC + 动态加载器 |
| P0-05 | Panda 内置插件节点移植（50个） | Panda | 后端 | 因子构建/因子分析/回测/ML模型等 50 个节点，改 import 路径后可直接运行 |
| P0-06 | EvolutionService + Optimizers 移植 | QD | 后端 | 策略参数变异（网格/随机）+ DE/TPE 优化器，纯 stdlib 实现 |
| P0-07 | ExperimentRunner 非AI版移植 | QD | 后端 | Pipeline + StructuredTune 模式，编排: 环境识别→批量回测→评分→进化→排名 |
| P0-08 | 工作流定义 SQLite 存储层 | Panda→适配 | 后端 | 替换 MongoDB 为 SQLite，定义 workflow/workflow_run/workflow_node 数据表 |

### P1: Should Have（Phase 2 适配集成）

| ID | 需求 | 来源 | 前端/后端 | 说明 |
|----|------|------|-----------|------|
| P1-01 | Experiment Pipeline 适配 BacktraderEngine | QD→适配 | 后端 | ExperimentRunner 通过 BacktestRunner Protocol 调用现有回测引擎 |
| P1-02 | 工作流执行引擎（SQLite版） | Panda→适配 | 后端 | 拓扑排序执行节点、输入输出传递、异步后台运行、运行状态追踪 |
| P1-03 | SignalNotifier Webhook 推送层 | QD | 后端 | 飞书/钉钉/企微/Slack/通用 Webhook 自动适配，含签名验证逻辑 |
| P1-04 | SignalNotifier Email + Telegram 通道 | QD | 后端 | SMTP 邮件通知 + Telegram Bot API 通知 |
| P1-05 | 交易所连接器 Factory + BaseRestClient | QD | 后端 | Binance(合约+现货) + Bitget(合约+现货) 连接器 + Factory 模式 |
| P1-06 | 统一交易执行器 execution.py 适配 | QD→适配 | 后端 | 信号→订单转换 + 多交易所下单，需桥接到 Supabase JWT 认证 |
| P1-07 | API 密钥加密存储 | QD→适配 | 后端 | 交易所 API Key/Secret 加密存储到 unified.db，关联 Supabase user_id |
| P1-08 | 通知偏好管理 + 策略通知配置 | QD→适配 | 后端/前端 | 用户配置通知渠道与目标，策略绑定通知配置 |
| P1-09 | 市场环境识别前端面板 | QD | 前端 | 选择标的+时间周期→展示当前环境（趋势/震荡/高波动）+推荐策略族 |
| P1-10 | 策略评分排名前端面板 | QD | 前端 | 实验结果排名表 + 多维评分雷达图 + 环境适配度指标 |
| P1-11 | 实验管道前端 — 参数空间配置 | QD | 前端 | 参数选择+范围设定+优化方法选择+评估预算配置 |
| P1-12 | 实验管道前端 — 运行进度与结果 | QD | 前端 | SSE 实时进度流 + 轮次结果 + OOS 验证展示 |

### P2: Nice to Have（Phase 3 前端融合 + 后续增强）

| ID | 需求 | 来源 | 前端/后端 | 说明 |
|----|------|------|-----------|------|
| P2-01 | 工作流可视化编辑器 | Panda→重写 | 前端 | 基于 @vue-flow/core 的节点图编辑器，拖拽连线+节点配置面板+Monaco代码节点 |
| P2-02 | 工作流运行日志实时查看 | Panda | 前端 | 工作流运行时节点日志流式输出 + 状态标记 |
| P2-03 | 实盘交易页面 | QD | 前端 | 交易所连接管理 + 持仓/订单/成交查看 + 手动下单 |
| P2-04 | 信号通知中心前端 | QD | 前端 | 通知记录列表 + 通知偏好设置 + 测试发送 |
| P2-05 | AI Pipeline LLM 版本 | QD | 后端 | ExperimentRunner.run_ai_pipeline()，需要 LLMService 集成 |
| P2-06 | 更多交易所连接器 | QD | 后端 | OKX/Bybit/Gate/KuCoin/Coinbase/Kraken 等 9 个连接器 |
| P2-07 | 用户自定义插件节点管理 | Panda | 前端/后端 | 用户上传/编辑自定义 Python 节点代码，动态加载执行 |
| P2-08 | 工作流模板市场 | Panda | 前端/后端 | 预置工作流模板（因子IC分析、多因子合成等）+ 用户分享 |

---

## 4. UI 设计稿

### 4.1 融合后量化分析菜单结构

```
quant-analysis/
├── strategy/                    # [现有] 策略编辑器
├── backtest-hub/                # [现有] 回测中心
├── factor/                      # [现有] 因子分析
│
├── experiment/                  # [新增] 实验管道
│   ├── index.vue                #   实验列表 + 创建入口
│   ├── components/
│   │   ├── ExperimentConfig.vue       # 参数空间配置面板
│   │   ├── RegimeIndicator.vue        # 市场环境指示器
│   │   ├── ScoringRankTable.vue       # 评分排名表
│   │   ├── ScoringRadarChart.vue      # 多维评分雷达图
│   │   ├── OOSValidationPanel.vue     # 样本外验证面板
│   │   └── ExperimentProgress.vue     # SSE 实时进度条
│   └── composables/
│       ├── useExperimentExecution.ts
│       └── useExperimentProgress.ts
│
├── workflow/                    # [新增] 工作流编排
│   ├── index.vue                #   工作流列表
│   ├── editor.vue               #   工作流可视化编辑器（@vue-flow/core）
│   ├── components/
│   │   ├── FlowCanvas.vue             # Vue Flow 画布
│   │   ├── NodePalette.vue            # 节点面板（按分组：数据源/因子/策略/回测/ML）
│   │   ├── NodeConfigPanel.vue        # 节点配置侧栏（Pydantic Schema → 表单）
│   │   ├── CodeNodeEditor.vue         # Monaco 代码节点编辑器
│   │   └── RunStatusOverlay.vue       # 运行状态覆盖层
│   └── composables/
│       ├── useWorkflowEditor.ts
│       ├── useWorkflowExecution.ts
│       └── useNodeRegistry.ts
│
├── live-trading/                # [新增] 实盘交易
│   ├── index.vue                #   交易所账户管理
│   ├── positions.vue            #   持仓管理
│   ├── orders.vue               #   订单管理
│   └── components/
│       ├── ExchangeConnectDialog.vue  # 交易所连接弹窗
│       ├── PositionTable.vue          # 持仓表格
│       ├── OrderTable.vue             # 订单表格
│       └── SignalExecutionPanel.vue   # 信号执行面板
│
├── notification/                # [新增] 通知中心
│   ├── index.vue                #   通知记录列表
│   └── preferences.vue          #   通知偏好设置
│       └── components/
│           ├── ChannelConfig.vue      # 渠道配置（Webhook/Email/Telegram）
│           ├── StrategyNotifyBind.vue # 策略通知绑定
│           └── TestSendButton.vue     # 测试发送按钮
│
└── market-regime/               # [新增] 市场环境
    └── index.vue                #   环境识别面板
        └── components/
            ├── RegimeSelector.vue      # 标的+周期选择
            ├── RegimeDashboard.vue     # 环境仪表盘（当前状态+推荐策略）
            └── RegimeTimeline.vue      # 历史环境分段时间线
```

### 4.2 核心页面交互描述

#### 4.2.1 实验管道页面 (experiment/)
- **入口**: 从策略编辑器或回测中心发起，或独立创建实验
- **配置流程**: 选择基础策略 → 自动识别市场环境 → 配置参数空间（每个参数选min/max/step或离散值列表）→ 选择优化方法（网格/随机/DE/TPE）→ 设定评估预算（max_evals）→ 启动
- **运行时**: SSE 推送进度，显示当前轮次/候选者编号/正在回测的参数覆盖，评分结果实时入表
- **结果**: 排名表（可排序/筛选）+ 雷达图 + OOS 样本外验证对比 + 最优参数一键应用到策略

#### 4.2.2 工作流编辑器页面 (workflow/editor.vue)
- **画布**: 基于 @vue-flow/core，左侧节点面板（按 Panda 原始分组：数据源/因子构建/因子分析/ML/回测等），中间画布拖拽连线，右侧属性配置
- **节点配置**: 后端 Pydantic input_model JSON Schema 自动渲染为 Element Plus 表单，支持日期选择器、下拉框等 ui_control 控件
- **运行**: 点击运行按钮 → 后端异步执行 → 节点状态实时标记（等待/运行中/完成/失败）→ 输出端口数据可点击查看
- **保存**: 工作流 JSON 定义存储到 SQLite，支持版本历史

#### 4.2.3 实盘交易页面 (live-trading/)
- **交易所连接**: 弹窗输入 Exchange/API Key/Secret/Passphrase，连接测试按钮验证，支持 Testnet/Demo 模式
- **信号执行**: 从策略信号→自动下单，显示信号类型→方向→数量→确认→执行结果
- **持仓/订单**: 表格展示，按交易所/标的筛选

#### 4.2.4 市场环境识别页面 (market-regime/)
- **输入**: 标的符号 + 时间周期 + K线数据源
- **输出**: 当前环境标签（Bull Trend/Bear Trend/Range Compression/High Volatility/Transition）+ 置信度 + 6维特征值 + 推荐策略族列表 + 历史环境分段图

---

## 5. 后端路由规划

所有新增路由统一前缀 `/api/v1/`，与现有 quant 路由并列：

```
backend/routers/quant/
├── [现有] strategy_router.py
├── [现有] backtrader_router.py
├── [现有] factor_router.py
├── [现有] comparison_router.py
├── [现有] paper_trade_router.py
├── [现有] strategy_version_router.py
│
├── [新增] regime_router.py          # 市场环境识别
├── [新增] scoring_router.py         # 策略评分
├── [新增] experiment_router.py      # 实验管道
├── [新增] workflow_router.py        # 工作流 CRUD + 运行
├── [新增] node_registry_router.py   # 插件节点发现
├── [新增] exchange_router.py        # 交易所连接+下单
├── [新增] notification_router.py    # 通知配置+推送
```

---

## 6. 数据库表设计概要（SQLite / unified.db）

### 新增表

| 表名 | 用途 | 核心字段 |
|------|------|---------|
| `quant_workflow` | 工作流定义 | id, user_id, name, graph_json, created_at, updated_at |
| `quant_workflow_run` | 工作流运行记录 | id, workflow_id, user_id, status, started_at, finished_at, error_msg |
| `quant_workflow_node_output` | 节点输出缓存 | id, run_id, node_id, output_json |
| `quant_experiment` | 实验定义 | id, user_id, strategy_id, config_json, status, created_at |
| `quant_experiment_result` | 实验结果 | id, experiment_id, variant_name, overrides_json, score_json, rank |
| `quant_exchange_account` | 交易所账户 | id, user_id, exchange_id, api_key_encrypted, secret_encrypted, passphrase_encrypted, config_json |
| `quant_notification_config` | 通知配置 | id, user_id, channels_json, targets_json |
| `quant_strategy_notification` | 策略通知绑定 | id, strategy_id, notification_config_id |
| `quant_signal_log` | 信号日志 | id, user_id, strategy_id, signal_type, symbol, exchange_id, order_result_json, notified_channels_json, created_at |

> 注：加密字段使用 AES-256-GCM 或 Fernet 对称加密，密钥从环境变量读取。

---

## 7. 依赖关系图

```
Phase 0 (基座)
  P0-01 BacktestRunner Protocol
  ↓
Phase 1 (纯算法移植)
  P0-02 MarketRegimeService ─────┐
  P0-03 StrategyScoringService ──┤
  P0-04~05 Plugin Node System ───┤── 无互相依赖，可并行
  P0-06 Evolution + Optimizers ──┤
  P0-07 ExperimentRunner 非AI版 ─┤
  P0-08 Workflow SQLite 存储层 ──┘
  ↓
Phase 2 (适配集成)
  P1-01 Experiment→BacktestEngine (依赖 P0-01 + P0-07)
  P1-02 Workflow 执行引擎 (依赖 P0-04~05 + P0-08)
  P1-03~04 SignalNotifier (依赖 Supabase Auth 桥接)
  P1-05~07 交易所连接器 (依赖 P1-07 API 密钥存储)
  P1-08 通知偏好管理 (依赖 P1-03~04)
  P1-09~12 实验管道前端 (依赖 P1-01 + P0-02~03)
  ↓
Phase 3 (前端融合)
  P2-01 工作流可视化 (依赖 P1-02 + @vue-flow/core)
  P2-03 实盘交易页面 (依赖 P1-05~07)
  P2-04 通知中心前端 (依赖 P1-08)
```

---

## 8. 待确认问题

| # | 问题 | 影响范围 | 建议默认 |
|---|------|---------|---------|
| Q1 | **Panda 50 个插件节点是否全部移植？** 部分 ML 节点（LSTM/GRU/XGBoost/LightGBM/SVM）依赖 pandas/numpy/sklearn/torch 等重型库，是否先移植因子+回测类节点，ML 类后续？ | Phase 1 后端 | 先移植因子构建/因子分析/回测/代码节点等约 20 个无重依赖节点，ML 类标记为 P2 |
| Q2 | **Panda 工作流节点间的数据传递方式？** Panda 原生用 MongoDB BSON 传递 DataFrame，改用 SQLite 后需要选择：序列化为 JSON / Parquet 文件 / 临时 Pickle。DataFrame 如何在节点间流转？ | Phase 1-2 后端 | 建议：小数据用 JSON，大数据用 Parquet 文件路径传递 |
| Q3 | **交易所 API 密钥的加密方式？** 需要确认是否使用当前的加密基础设施（如有），还是新建 AES-256-GCM 方案。密钥管理（环境变量 vs KMS）如何处理？ | Phase 2 后端 | 默认环境变量存储主密钥，Fernet 加密各条记录 |
| Q4 | **Supabase JWT 与 QD 用户体系桥接策略？** QD 使用自建 `qd_users` 表的 `user_id`(int)，当前项目使用 Supabase Auth 的 UUID。交易所交易记录、通知配置等需要关联用户。如何统一？ | Phase 0-2 全局 | 统一使用 Supabase UUID 作为 user_id，QD 代码中的 int user_id 改为 str UUID |
| Q5 | **@vue-flow/core 版本选择？** @vue-flow/core 有 v1.x 稳定版和 v2.x（Vue 3.4+），当前项目 Vue 版本是否兼容？是否需要锁定版本？ | Phase 3 前端 | 需确认当前 Vue 版本，建议用 @vue-flow/core@1.x 稳定版 |
| Q6 | **实验管道的 K 线数据来源？** MarketRegimeService 和 ExperimentRunner 都需要 K 线数据。当前项目有 market_data 模块，QD 有 data_sources 模块。是复用当前项目的数据源，还是也移植 QD 的？ | Phase 1-2 后端 | 复用当前项目 market_data 模块，QD 的 data_sources 仅作参考不移植 |
| Q7 | **工作流执行是否需要支持定时调度？** Panda 有 panda_schedule 模块（crontab），当前项目是否需要工作流定时执行能力？ | Phase 2 后端 | 首期仅支持手动触发，定时调度列为 P2 |
| Q8 | **LLM 集成的优先级和时间表？** AI Pipeline 需要 LLMService。当前项目是否有 LLM 集成计划？这直接影响 P2-05 的排期。 | Phase 4 | 暂不集成 LLM，AI Pipeline 标记为 Phase 4 可选，非 AI 版先行 |

---

## 9. 非功能性需求

| 维度 | 要求 |
|------|------|
| **性能** | 工作流单节点执行延迟 < 2s；实验管道批量回测 50 个变体 < 5min（取决于回测时间窗口） |
| **安全** | 交易所 API Key 必须加密存储，日志中不得出现明文密钥；所有新增路由需 Supabase JWT 鉴权 |
| **兼容** | 现有 128 策略 + 双引擎回测 + 因子分析功能不受影响；新增路由不修改现有路由代码 |
| **可观测** | 实验管道进度 SSE 推送；工作流执行日志节点级追踪；交易所操作全量记录到 signal_log |
| **可扩展** | 插件节点支持用户自定义扩展（Phase 2+）；交易所连接器 Factory 模式支持新增交易所 |

---

## 10. 里程碑摘要

| Phase | 名称 | 工期 | 交付物 |
|-------|------|------|--------|
| Phase 0 | 基础设施准备 | 3天 | BacktestRunner Protocol + 数据库表 + Supabase UUID 桥接 |
| Phase 1 | 纯算法移植 | 5-7天 | MarketRegime + Scoring + PluginNodes + Evolution + Optimizers + ExperimentRunner(非AI) + Workflow SQLite |
| Phase 2 | 适配层集成 | 10-15天 | Pipeline适配 + Workflow执行引擎 + SignalNotifier + 交易所(Binance+Bitget) + 前端面板 |
| Phase 3 | 前端融合 | 15-20天 | Vue Flow 工作流编辑器 + 实盘交易页面 + 通知中心前端 |
| Phase 4 | LLM 增强 | 5天（可选） | AI Pipeline + 指标 IDE |

**总工期**: 33-42天（Phase 0-3），Phase 4 可选追加 5天
