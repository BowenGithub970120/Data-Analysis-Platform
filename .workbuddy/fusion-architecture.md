# 融合产品系统架构设计 + 任务分解

**项目**: art-supabase-pro-quant-fusion  
**版本**: v1.0  
**日期**: 2026-07  
**作者**: 架构师（Bob）

---

## 1. 实现方案 + 框架选型

### 1.1 核心技术挑战

| # | 挑战 | 解决方案 |
|---|------|---------|
| C1 | 现有 BacktraderEngine 与 QD 实验管道的回测接口差异 | 定义 `BacktestRunner` Protocol 抽象层，BacktraderAdapter 实现适配 |
| C2 | Panda 工作流从 MongoDB 迁移到 SQLite | 替换 `panda_flow` 存储层，用 SQLAlchemy ORM 定义 workflow 表，节点间大数据用 Parquet 文件路径传递 |
| C3 | QD 的 `int user_id` 与 Supabase `UUID user_id` 桥接 | 所有融合模块统一使用 `str` 类型 user_id，存 Supabase UUID |
| C4 | Panda 插件节点 `@work_node` 装饰器与 `BaseWorkNode` 的依赖隔离 | 移植核心框架到 `backend/modules/workflow_engine/`，改 import 路径，去掉 `UserLogger` 依赖 |
| C5 | 交易所 API 密钥安全存储 | Fernet 对称加密，主密钥从环境变量 `QUANT_FERNET_KEY` 读取 |
| C6 | 工作流执行引擎的异步运行 + 状态追踪 | FastAPI BackgroundTasks + SQLite 状态更新 + SSE 推送 |
| C7 | 实验管道 SSE 实时进度推送 | 复用现有 `backend/utils/sse.py` 的 SSEStreamManager + format_sse_event |

### 1.2 框架和库选型

| 层次 | 选型 | 理由 |
|------|------|------|
| 后端 Web 框架 | FastAPI（现有） | 已在 8002 端口运行，保持一致 |
| ORM | SQLAlchemy（现有） | 现有 `backend/db/engine.py` Base，直接扩展 |
| 数据处理 | pandas + numpy（现有） | QD regime/scoring 已依赖，无需新增 |
| 加密 | cryptography[Fernet] | 轻量对称加密，符合 Q3 决策 |
| 工作流画布 | @vue-flow/core@1.x | 符合 Q5 决策，Vue 3 兼容 |
| HTTP 客户端 | requests（现有） | 交易所连接器复用 QD 方案 |
| Parquet 读写 | pyarrow | 节点间大数据传递，符合 Q2 决策 |

### 1.3 后端新增模块分层设计

```
backend/
├── routers/quant/              # 路由层：薄路由，仅做请求验证和响应格式化
│   ├── regime_router.py        # 市场环境识别
│   ├── scoring_router.py       # 策略评分
│   ├── experiment_router.py    # 实验管道
│   ├── workflow_router.py      # 工作流 CRUD + 运行
│   ├── node_registry_router.py # 插件节点发现
│   ├── exchange_router.py      # 交易所连接 + 下单
│   └── notification_router.py  # 通知配置 + 推送
│
├── modules/                    # 业务模块层（纯算法 + 领域服务）
│   ├── experiment/              # 实验管道模块
│   │   ├── runner.py           # ExperimentRunner 编排器
│   │   ├── regime.py           # MarketRegimeService（移植自 QD）
│   │   ├── scoring.py          # StrategyScoringService（移植自 QD）
│   │   ├── evolution.py        # StrategyEvolutionService（移植自 QD）
│   │   └── optimizers.py       # DE/TPE 优化器（移植自 QD）
│   │
│   ├── workflow_engine/        # 工作流引擎模块
│   │   ├── base_node.py        # BaseWorkNode（移植自 Panda，去 UserLogger）
│   │   ├── work_node_registry.py # @work_node 装饰器 + ALL_WORK_NODES
│   │   ├── ui_control.py       # @ui 装饰器（Pydantic Schema 扩展）
│   │   ├── node_loader.py      # 动态节点加载器
│   │   ├── executor.py         # WorkflowExecutor（拓扑排序 + 异步执行）
│   │   └── data_passthrough.py # 节点间数据传递（JSON/Parquet 路径）
│   │
│   ├── work_nodes/             # 内置工作流节点（移植自 Panda internal/）
│   │   ├── code_node.py        # Python 代码输入节点
│   │   ├── formula_node.py     # 公式节点
│   │   ├── factor_build_node.py # 因子构建节点
│   │   ├── factor_analysis_node.py # 因子分析节点
│   │   ├── factor_ic_node.py   # 因子 IC 计算节点
│   │   ├── factor_correlation_node.py # 因子相关性节点
│   │   ├── factor_weight_node.py # 因子权重节点
│   │   ├── feature_engineering_node.py # 特征工程节点
│   │   ├── backtest_node.py    # 回测节点（桥接 BacktestRunner）
│   │   ├── read_csv_node.py    # CSV 读取节点
│   │   ├── save_csv_node.py    # CSV 保存节点
│   │   ├── merge_nodes.py      # 合并节点
│   │   ├── pca_node.py         # PCA 降维节点
│   │   ├── spearman_node.py    # Spearman 因子节点
│   │   ├── multi_factor_node.py # 多因子合并节点
│   │   ├── factor_chart_nodes.py # 因子图表节点
│   │   └── ...                 # 其他约 20 个无重依赖节点
│   │
│   ├── live_trading/           # 实盘交易模块
│   │   ├── base_client.py     # BaseRestClient ABC（移植自 QD）
│   │   ├── factory.py         # create_client 工厂函数
│   │   ├── binance.py         # Binance 合约
│   │   ├── binance_spot.py    # Binance 现货
│   │   ├── bitget.py          # Bitget 合约
│   │   ├── bitget_spot.py     # Bitget 现货
│   │   ├── execution.py       # 信号→订单 转换 + 执行
│   │   └── credential_crypto.py # Fernet 加密/解密
│   │
│   └── signal_notifier/       # 信号通知模块
│       ├── notifier.py        # SignalNotifier（移植自 QD）
│       ├── webhook_adapters.py # Webhook 方言适配（飞书/钉钉/企微/Slack）
│       ├── telegram_sender.py # Telegram Bot 发送
│       └── email_sender.py    # SMTP 邮件发送
│
├── db/models/                  # ORM 模型层（扩展）
│   ├── workflow.py             # 新增: Workflow + WorkflowRun + WorkflowNodeOutput
│   ├── experiment.py           # 新增: Experiment + ExperimentResult
│   ├── exchange.py             # 新增: ExchangeAccount
│   ├── notification.py        # 新增: NotificationConfig + StrategyNotification + SignalLog
│   └── backtest_runner.py     # 新增: BacktestRunner Protocol（接口定义，非 ORM）
│
└── services/                   # 服务层（薄服务，桥接路由和模块）
    ├── experiment_service.py   # 实验管道服务
    ├── workflow_service.py     # 工作流服务
    ├── regime_service.py       # 市场环境服务
    ├── scoring_service.py      # 策略评分服务
    ├── exchange_service.py     # 交易所服务
    └── notification_service.py # 通知服务
```

### 1.4 前端新增页面组件层次

```
src/views/quant-analysis/
├── experiment/                 # 实验管道
│   ├── index.vue               # 实验列表 + 创建入口
│   ├── components/
│   │   ├── ExperimentConfig.vue
│   │   ├── RegimeIndicator.vue
│   │   ├── ScoringRankTable.vue
│   │   ├── ScoringRadarChart.vue
│   │   ├── OOSValidationPanel.vue
│   │   └── ExperimentProgress.vue
│   └── composables/
│       ├── useExperimentExecution.ts
│       └── useExperimentProgress.ts
│
├── workflow/                   # 工作流编排
│   ├── index.vue               # 工作流列表
│   ├── editor.vue              # Vue Flow 可视化编辑器
│   ├── components/
│   │   ├── FlowCanvas.vue
│   │   ├── NodePalette.vue
│   │   ├── NodeConfigPanel.vue
│   │   ├── CodeNodeEditor.vue
│   │   └── RunStatusOverlay.vue
│   └── composables/
│       ├── useWorkflowEditor.ts
│       ├── useWorkflowExecution.ts
│       └── useNodeRegistry.ts
│
├── live-trading/               # 实盘交易
│   ├── index.vue
│   ├── positions.vue
│   ├── orders.vue
│   └── components/
│       ├── ExchangeConnectDialog.vue
│       ├── PositionTable.vue
│       ├── OrderTable.vue
│       └── SignalExecutionPanel.vue
│
├── notification/               # 通知中心
│   ├── index.vue
│   ├── preferences.vue
│   └── components/
│       ├── ChannelConfig.vue
│       ├── StrategyNotifyBind.vue
│       └── TestSendButton.vue
│
└── market-regime/              # 市场环境
    └── index.vue
        └── components/
            ├── RegimeSelector.vue
            ├── RegimeDashboard.vue
            └── RegimeTimeline.vue
```

---

## 2. 文件列表及相对路径

### 2.1 后端新增文件

| 文件路径 | 核心职责 |
|---------|---------|
| `backend/db/models/workflow.py` | 工作流 ORM 模型（Workflow, WorkflowRun, WorkflowNodeOutput） |
| `backend/db/models/experiment.py` | 实验 ORM 模型（Experiment, ExperimentResult） |
| `backend/db/models/exchange.py` | 交易所账户 ORM 模型（ExchangeAccount） |
| `backend/db/models/notification.py` | 通知 ORM 模型（NotificationConfig, StrategyNotification, SignalLog） |
| `backend/modules/experiment/runner.py` | ExperimentRunner 实验编排器（移植自 QD，适配 BacktestRunner） |
| `backend/modules/experiment/regime.py` | MarketRegimeService 市场环境识别（移植自 QD） |
| `backend/modules/experiment/scoring.py` | StrategyScoringService 策略多维评分（移植自 QD） |
| `backend/modules/experiment/evolution.py` | StrategyEvolutionService 参数变异（移植自 QD） |
| `backend/modules/experiment/optimizers.py` | DE/TPE 优化器（移植自 QD） |
| `backend/modules/experiment/__init__.py` | 模块入口 |
| `backend/modules/workflow_engine/base_node.py` | BaseWorkNode ABC（移植自 Panda，去 UserLogger） |
| `backend/modules/workflow_engine/work_node_registry.py` | @work_node 装饰器 + ALL_WORK_NODES 注册表 |
| `backend/modules/workflow_engine/ui_control.py` | @ui 装饰器（Pydantic Schema 扩展） |
| `backend/modules/workflow_engine/node_loader.py` | 动态节点加载器 |
| `backend/modules/workflow_engine/executor.py` | WorkflowExecutor 拓扑排序 + 异步执行 |
| `backend/modules/workflow_engine/data_passthrough.py` | 节点间数据传递（JSON/Parquet 路径） |
| `backend/modules/workflow_engine/__init__.py` | 模块入口 |
| `backend/modules/work_nodes/code_node.py` | Python 代码输入节点 |
| `backend/modules/work_nodes/formula_node.py` | 公式节点 |
| `backend/modules/work_nodes/factor_build_node.py` | 因子构建节点 |
| `backend/modules/work_nodes/factor_analysis_node.py` | 因子分析节点 |
| `backend/modules/work_nodes/factor_ic_node.py` | 因子 IC 计算节点 |
| `backend/modules/work_nodes/factor_correlation_node.py` | 因子相关性节点 |
| `backend/modules/work_nodes/factor_weight_node.py` | 因子权重节点 |
| `backend/modules/work_nodes/feature_engineering_node.py` | 特征工程节点 |
| `backend/modules/work_nodes/backtest_node.py` | 回测节点（桥接 BacktestRunner） |
| `backend/modules/work_nodes/read_csv_node.py` | CSV 读取节点 |
| `backend/modules/work_nodes/save_csv_node.py` | CSV 保存节点 |
| `backend/modules/work_nodes/merge_nodes.py` | 合并列表节点 |
| `backend/modules/work_nodes/pca_node.py` | PCA 降维节点 |
| `backend/modules/work_nodes/spearman_node.py` | Spearman 因子节点 |
| `backend/modules/work_nodes/multi_factor_node.py` | 多因子合并节点 |
| `backend/modules/work_nodes/factor_chart_nodes.py` | 因子图表节点 |
| `backend/modules/work_nodes/common_models.py` | 节点共享 Pydantic 模型 |
| `backend/modules/work_nodes/__init__.py` | 模块入口，自动注册节点 |
| `backend/modules/live_trading/base_client.py` | BaseRestClient ABC（移植自 QD） |
| `backend/modules/live_trading/factory.py` | create_client 工厂（Binance + Bitget） |
| `backend/modules/live_trading/binance.py` | Binance 合约客户端 |
| `backend/modules/live_trading/binance_spot.py` | Binance 现货客户端 |
| `backend/modules/live_trading/bitget.py` | Bitget 合约客户端 |
| `backend/modules/live_trading/bitget_spot.py` | Bitget 现货客户端 |
| `backend/modules/live_trading/execution.py` | 信号→订单转换 + 多交易所下单 |
| `backend/modules/live_trading/credential_crypto.py` | Fernet 加密/解密工具 |
| `backend/modules/live_trading/__init__.py` | 模块入口 |
| `backend/modules/signal_notifier/notifier.py` | SignalNotifier 通知分发器（移植自 QD） |
| `backend/modules/signal_notifier/webhook_adapters.py` | Webhook 方言适配 |
| `backend/modules/signal_notifier/telegram_sender.py` | Telegram Bot 发送 |
| `backend/modules/signal_notifier/email_sender.py` | SMTP 邮件发送 |
| `backend/modules/signal_notifier/__init__.py` | 模块入口 |
| `backend/routers/quant/regime_router.py` | 市场环境识别路由 |
| `backend/routers/quant/scoring_router.py` | 策略评分路由 |
| `backend/routers/quant/experiment_router.py` | 实验管道路由 |
| `backend/routers/quant/workflow_router.py` | 工作流 CRUD + 运行路由 |
| `backend/routers/quant/node_registry_router.py` | 插件节点发现路由 |
| `backend/routers/quant/exchange_router.py` | 交易所连接 + 下单路由 |
| `backend/routers/quant/notification_router.py` | 通知配置 + 推送路由 |
| `backend/services/experiment_service.py` | 实验管道服务层 |
| `backend/services/workflow_service.py` | 工作流服务层 |
| `backend/services/regime_service.py` | 市场环境服务层 |
| `backend/services/scoring_service.py` | 策略评分服务层 |
| `backend/services/exchange_service.py` | 交易所服务层 |
| `backend/services/notification_service.py` | 通知服务层 |

### 2.2 前端新增文件

| 文件路径 | 核心职责 |
|---------|---------|
| `src/views/quant-analysis/experiment/index.vue` | 实验列表 + 创建入口 |
| `src/views/quant-analysis/experiment/components/ExperimentConfig.vue` | 参数空间配置面板 |
| `src/views/quant-analysis/experiment/components/RegimeIndicator.vue` | 市场环境指示器 |
| `src/views/quant-analysis/experiment/components/ScoringRankTable.vue` | 评分排名表 |
| `src/views/quant-analysis/experiment/components/ScoringRadarChart.vue` | 多维评分雷达图 |
| `src/views/quant-analysis/experiment/components/OOSValidationPanel.vue` | 样本外验证面板 |
| `src/views/quant-analysis/experiment/components/ExperimentProgress.vue` | SSE 实时进度条 |
| `src/views/quant-analysis/experiment/composables/useExperimentExecution.ts` | 实验执行逻辑 |
| `src/views/quant-analysis/experiment/composables/useExperimentProgress.ts` | SSE 进度订阅 |
| `src/views/quant-analysis/workflow/index.vue` | 工作流列表 |
| `src/views/quant-analysis/workflow/editor.vue` | Vue Flow 可视化编辑器 |
| `src/views/quant-analysis/workflow/components/FlowCanvas.vue` | Vue Flow 画布 |
| `src/views/quant-analysis/workflow/components/NodePalette.vue` | 节点面板 |
| `src/views/quant-analysis/workflow/components/NodeConfigPanel.vue` | 节点配置侧栏 |
| `src/views/quant-analysis/workflow/components/CodeNodeEditor.vue` | Monaco 代码节点编辑器 |
| `src/views/quant-analysis/workflow/components/RunStatusOverlay.vue` | 运行状态覆盖层 |
| `src/views/quant-analysis/workflow/composables/useWorkflowEditor.ts` | 工作流编辑器逻辑 |
| `src/views/quant-analysis/workflow/composables/useWorkflowExecution.ts` | 工作流执行逻辑 |
| `src/views/quant-analysis/workflow/composables/useNodeRegistry.ts` | 节点注册表逻辑 |
| `src/views/quant-analysis/live-trading/index.vue` | 交易所账户管理 |
| `src/views/quant-analysis/live-trading/positions.vue` | 持仓管理 |
| `src/views/quant-analysis/live-trading/orders.vue` | 订单管理 |
| `src/views/quant-analysis/live-trading/components/ExchangeConnectDialog.vue` | 交易所连接弹窗 |
| `src/views/quant-analysis/live-trading/components/PositionTable.vue` | 持仓表格 |
| `src/views/quant-analysis/live-trading/components/OrderTable.vue` | 订单表格 |
| `src/views/quant-analysis/live-trading/components/SignalExecutionPanel.vue` | 信号执行面板 |
| `src/views/quant-analysis/notification/index.vue` | 通知记录列表 |
| `src/views/quant-analysis/notification/preferences.vue` | 通知偏好设置 |
| `src/views/quant-analysis/notification/components/ChannelConfig.vue` | 渠道配置 |
| `src/views/quant-analysis/notification/components/StrategyNotifyBind.vue` | 策略通知绑定 |
| `src/views/quant-analysis/notification/components/TestSendButton.vue` | 测试发送按钮 |
| `src/views/quant-analysis/market-regime/index.vue` | 环境识别面板 |
| `src/views/quant-analysis/market-regime/components/RegimeSelector.vue` | 标的+周期选择 |
| `src/views/quant-analysis/market-regime/components/RegimeDashboard.vue` | 环境仪表盘 |
| `src/views/quant-analysis/market-regime/components/RegimeTimeline.vue` | 历史环境分段时间线 |
| `src/stores/quant/experiment.ts` | 实验管道 Pinia Store |
| `src/stores/quant/workflow.ts` | 工作流 Pinia Store |
| `src/stores/quant/exchange.ts` | 交易所 Pinia Store |
| `src/stores/quant/notification.ts` | 通知 Pinia Store |
| `src/stores/quant/regime.ts` | 市场环境 Pinia Store |
| `src/api/quant/experiment.ts` | 实验管道 API |
| `src/api/quant/workflow.ts` | 工作流 API |
| `src/api/quant/exchange.ts` | 交易所 API |
| `src/api/quant/notification.ts` | 通知 API |
| `src/api/quant/regime.ts` | 市场环境 API |
| `src/api/quant/node_registry.ts` | 节点发现 API |

---

## 3. 数据结构和接口（类图）

```mermaid
classDiagram
    %% ====== BacktestRunner Protocol ======
    class BacktestRunner {
        <<Protocol>>
        +run_strategy_snapshot(snapshot: dict, start_date: datetime, end_date: datetime) dict
    }

    class BacktraderAdapter {
        -backtrader_engine: BacktraderEngine
        +run_strategy_snapshot(snapshot, start_date, end_date) dict
    }

    BacktestRunner <|.. BacktraderAdapter : implements

    %% ====== 实验管道核心 ======
    class MarketRegimeService {
        +REGIME_PROFILES: dict
        +detect(df: DataFrame, symbol: str, market: str, timeframe: str) dict
        -_normalize_frame(df) DataFrame
        -_extract_features(df) dict
        -_classify(features) tuple
        -_build_segments(df, max_segments) list
    }

    class StrategyScoringService {
        +DEFAULT_WEIGHTS: dict
        +REGIME_WEIGHTS: dict
        -_custom_weights: dict~str,float~|None
        +score_result(result: dict, regime: dict|None) dict
        +rank_results(items: list) list
        +resolve_weights(regime: dict|None) dict
        -_estimate_regime_fit(regime, components) float
    }

    class StrategyEvolutionService {
        +build_variants(base_snapshot, parameter_space, max_variants, method) list
        -_grid_variants(base_snapshot, normalized_space, max_variants) list
        -_random_variants(base_snapshot, normalized_space, max_variants) list
    }

    class DifferentialEvolutionOptimizer {
        +ask(batch_size: int|None) list~dict~
        +tell(results: list) None
        +best() dict|None
    }

    class TPEOptimizer {
        +ask(batch_size: int|None) list~dict~
        +tell(results: list) None
        +best() dict|None
    }

    class ExperimentRunner {
        -backtest_service: BacktestRunner
        -regime_service: MarketRegimeService
        -scoring_service: StrategyScoringService
        -evolution_service: StrategyEvolutionService
        +run_pipeline(user_id, payload) dict
        +run_structured_tune(user_id, payload) dict
        +detect_regime(base: dict) dict
        -_build_candidates(base_snapshot, variants, parameter_space, evolution) list
        -_compute_oos_window(start_date, end_date) dict|None
        -_evaluate_oos(ranked, oos_start, oos_end, regime) list
    }

    ExperimentRunner --> MarketRegimeService : uses
    ExperimentRunner --> StrategyScoringService : uses
    ExperimentRunner --> StrategyEvolutionService : uses
    ExperimentRunner --> BacktestRunner : uses via Protocol

    %% ====== 工作流引擎核心 ======
    class BaseWorkNode {
        <<ABC>>
        +__work_node_name__: str
        +__work_node_display_name__: str
        +__work_node_group__: str
        +__work_node_type__: str
        +logger: LoggerWrapper
        +input_model() Type~BaseModel~|None
        +output_model() Type~BaseModel~|None
        +run(input: BaseModel) BaseModel|None
        +log_info(message, **kwargs)
        +log_error(message, **kwargs)
    }

    class WorkNodeRegistry {
        +ALL_WORK_NODES: dict~str, Type~BaseWorkNode~~
        +work_node(name, group, order, type, box_color) Callable
    }

    class UIControl {
        +ui(**kwargs) Callable
    }

    class NodeLoader {
        +load_all_nodes() None
        +load_all_nodes_from_folder(folder_path) None
    }

    class WorkflowExecutor {
        +execute(workflow: Workflow, user_id: str) WorkflowRun
        -_topological_sort(nodes: list) list
        -_run_node(node: BaseWorkNode, input_data: dict) dict
        -_pass_data_between_nodes(output: dict, input_spec: dict) dict
    }

    class DataPassthrough {
        +SMALL_DATA_THRESHOLD: int
        +serialize_output(data: Any) dict
        +deserialize_input(payload: dict) Any
        -_to_parquet_file(df: DataFrame, run_id: str, node_id: str) str
        -_from_parquet_file(path: str) DataFrame
    }

    WorkflowExecutor --> BaseWorkNode : executes
    WorkflowExecutor --> DataPassthrough : uses
    WorkflowExecutor --> NodeLoader : loads nodes
    WorkNodeRegistry --> BaseWorkNode : registers

    %% ====== 实盘交易核心 ======
    class BaseRestClient {
        <<ABC>>
        +api_key: str
        +secret_key: str
        +base_url: str
        +place_order(symbol, side, quantity, order_type, price) dict
        +get_positions(symbol) list
        +get_balance() dict
        +cancel_order(symbol, order_id) dict
        +test_connection() bool
    }

    class BinanceFuturesClient {
        +place_order(symbol, side, quantity, order_type, price) dict
        +get_positions(symbol) list
    }

    class BinanceSpotClient {
        +place_order(symbol, side, quantity, order_type, price) dict
        +get_balance() dict
    }

    class BitgetMixClient {
        +place_order(symbol, side, quantity, order_type, price) dict
        +get_positions(symbol) list
    }

    class BitgetSpotClient {
        +place_order(symbol, side, quantity, order_type, price) dict
        +get_balance() dict
    }

    class ExchangeFactory {
        +create_client(exchange_config: dict, market_type: str) BaseRestClient
    }

    class CredentialCrypto {
        +encrypt(data: str) bytes
        +decrypt(token: bytes) str
    }

    class TradingExecutor {
        +execute_signal(signal: dict, exchange_client: BaseRestClient) dict
        -_signal_to_order(signal: dict) dict
    }

    BaseRestClient <|-- BinanceFuturesClient
    BaseRestClient <|-- BinanceSpotClient
    BaseRestClient <|-- BitgetMixClient
    BaseRestClient <|-- BitgetSpotClient
    ExchangeFactory --> BaseRestClient : creates
    TradingExecutor --> BaseRestClient : uses
    TradingExecutor --> CredentialCrypto : decrypts keys

    %% ====== 信号通知核心 ======
    class SignalNotifier {
        +notify_signal(strategy_id, strategy_name, symbol, signal_type, notification_config) dict
        -_notify_webhook(url, payload, headers_override, token_override) tuple
        -_notify_telegram(chat_id, text, token_override, parse_mode) tuple
        -_notify_email(to_email, subject, body_text, body_html) tuple
    }

    class WebhookAdapters {
        +detect_dialect(url: str) str
        +adapt_payload(dialect: str, payload: dict) dict
        +feishu_sign(secret: str, timestamp: str) str
        +dingtalk_signed_url(url: str, secret: str) str
        +check_vendor_response(dialect, status_code, text) tuple
    }

    SignalNotifier --> WebhookAdapters : uses

    %% ====== ORM 模型 ======
    class WorkflowORM {
        +id: str
        +user_id: str
        +name: str
        +graph_json: str
        +created_at: str
        +updated_at: str
    }

    class WorkflowRunORM {
        +id: str
        +workflow_id: str
        +user_id: str
        +status: str
        +started_at: str
        +finished_at: str
        +error_msg: str
    }

    class WorkflowNodeOutputORM {
        +id: str
        +run_id: str
        +node_id: str
        +output_json: str
    }

    class ExperimentORM {
        +id: str
        +user_id: str
        +strategy_id: str
        +config_json: str
        +status: str
        +created_at: str
    }

    class ExperimentResultORM {
        +id: str
        +experiment_id: str
        +variant_name: str
        +overrides_json: str
        +score_json: str
        +rank: int
    }

    class ExchangeAccountORM {
        +id: str
        +user_id: str
        +exchange_id: str
        +api_key_encrypted: bytes
        +secret_encrypted: bytes
        +passphrase_encrypted: bytes
        +config_json: str
    }

    class NotificationConfigORM {
        +id: str
        +user_id: str
        +channels_json: str
        +targets_json: str
    }

    class StrategyNotificationORM {
        +id: str
        +strategy_id: str
        +notification_config_id: str
    }

    class SignalLogORM {
        +id: str
        +user_id: str
        +strategy_id: str
        +signal_type: str
        +symbol: str
        +exchange_id: str
        +order_result_json: str
        +notified_channels_json: str
        +created_at: str
    }

    WorkflowORM "1" --> "*" WorkflowRunORM : has
    WorkflowRunORM "1" --> "*" WorkflowNodeOutputORM : has
    ExperimentORM "1" --> "*" ExperimentResultORM : has
```

---

## 4. 程序调用流程（时序图）

### 4.1 实验管道执行流程

```mermaid
sequenceDiagram
    participant Client as 前端
    participant Router as experiment_router
    participant Service as experiment_service
    participant Runner as ExperimentRunner
    participant Regime as MarketRegimeService
    participant Scoring as StrategyScoringService
    participant Evolution as StrategyEvolutionService
    participant BT as BacktestRunner(Protocol)
    participant DB as SQLite(unified.db)

    Client->>Router: POST /api/v1/experiment/run
    Router->>Service: run_experiment(user_id, payload)
    Service->>DB: INSERT quant_experiment (status=running)
    Service->>Runner: run_structured_tune(user_id, payload)
    
    Runner->>Regime: detect(kline_df, symbol, market, timeframe)
    Regime-->>Runner: {regime, label, confidence, features, strategyFamilies}
    
    Runner->>Evolution: build_variants(base_snapshot, parameter_space, method)
    Evolution-->>Runner: candidates[]
    
    loop 每个候选者
        Runner->>BT: run_strategy_snapshot(candidate.snapshot, start_date, end_date)
        BT-->>Runner: backtest_result
        Runner->>Scoring: score_result(backtest_result, regime)
        Scoring-->>Runner: {overallScore, grade, components}
    end
    
    Runner->>Scoring: rank_results(scored_candidates)
    Scoring-->>Runner: ranked_candidates
    
    Runner->>Runner: _evaluate_oos(top_k, oos_start, oos_end)
    
    Runner-->>Service: experiment_result
    Service->>DB: INSERT quant_experiment_result (per candidate)
    Service->>DB: UPDATE quant_experiment SET status=completed
    Service-->>Router: {regime, rankedStrategies, bestStrategyOutput, oosValidation}
    Router-->>Client: {code: 0, data: experiment_result}
```

### 4.2 工作流执行流程

```mermaid
sequenceDiagram
    participant Client as 前端
    participant Router as workflow_router
    participant Service as workflow_service
    participant Executor as WorkflowExecutor
    participant Loader as NodeLoader
    participant DataPass as DataPassthrough
    participant Node as BaseWorkNode(具体实现)
    participant DB as SQLite(unified.db)

    Client->>Router: POST /api/v1/workflow/{id}/run
    Router->>Service: run_workflow(workflow_id, user_id)
    Service->>DB: SELECT quant_workflow WHERE id=workflow_id
    Service->>DB: INSERT quant_workflow_run (status=running)
    Service->>Executor: execute(workflow, user_id)
    
    Executor->>Executor: _topological_sort(nodes)
    
    loop 按拓扑序执行节点
        Executor->>Loader: 获取 node_class from ALL_WORK_NODES
        Executor->>DataPass: deserialize_input(上游输出)
        DataPass-->>Executor: input_data
        
        Executor->>Node: run(input_data)
        Note over Node: 节点执行逻辑
        Node-->>Executor: output_data
        
        Executor->>DataPass: serialize_output(output_data)
        DataPass-->>Executor: {type: "json"/"parquet_path", data: ...}
        
        Executor->>DB: INSERT quant_workflow_node_output
    end
    
    Executor->>DB: UPDATE quant_workflow_run SET status=completed
    Executor-->>Service: workflow_run_result
    Service-->>Router: {code: 0, data: run_result}
    Router-->>Client: {status, node_outputs, error_msg}
```

### 4.3 交易所信号执行流程

```mermaid
sequenceDiagram
    participant Strategy as 策略引擎
    participant Service as exchange_service
    participant Crypto as CredentialCrypto
    participant Factory as ExchangeFactory
    participant Client as BaseRestClient
    participant Executor as TradingExecutor
    participant Notifier as SignalNotifier
    participant DB as SQLite(unified.db)

    Strategy->>Service: execute_signal(strategy_id, signal_type, symbol, direction)
    Service->>DB: SELECT quant_exchange_account WHERE user_id=...
    Service->>Crypto: decrypt(api_key_encrypted)
    Crypto-->>Service: api_key_plain
    Service->>Crypto: decrypt(secret_encrypted)
    Crypto-->>Service: secret_plain
    
    Service->>Factory: create_client(exchange_config, market_type)
    Factory-->>Service: client(BinanceFuturesClient)
    
    Service->>Executor: execute_signal(signal, client)
    Executor->>Executor: _signal_to_order(signal)
    Executor->>Client: place_order(symbol, side, quantity, order_type, price)
    Client-->>Executor: order_result
    Executor-->>Service: {order_id, status, filled_price}
    
    Service->>DB: INSERT quant_signal_log
    Service->>Notifier: notify_signal(strategy_id, strategy_name, symbol, signal_type, notification_config)
    Notifier-->>Service: notification_results
    Service-->>Strategy: execution_result
```

### 4.4 通知推送流程

```mermaid
sequenceDiagram
    participant Caller as 调用方(策略/交易所)
    participant Notifier as SignalNotifier
    participant Webhook as WebhookAdapters
    participant Telegram as Telegram Bot API
    participant Email as SMTP Server
    participant DB as SQLite(unified.db)

    Caller->>Notifier: notify_signal(strategy_id, strategy_name, symbol, signal_type, notification_config)
    Notifier->>Notifier: _build_payload(...)
    
    loop 每个配置的 channel
        alt channel == "webhook"
            Notifier->>Webhook: detect_dialect(url)
            Webhook-->>Notifier: dialect(feishu/dingtalk/wecom/slack/generic)
            Notifier->>Webhook: adapt_payload(dialect, payload)
            Webhook-->>Notifier: adapted_payload
            Notifier->>Webhook: POST adapted_payload to url
            Webhook-->>Notifier: {ok, error}
        else channel == "telegram"
            Notifier->>Telegram: POST /bot{token}/sendMessage
            Telegram-->>Notifier: {ok, error}
        else channel == "email"
            Notifier->>Email: SMTP send_message
            Email-->>Notifier: {ok, error}
        else channel == "browser"
            Notifier->>DB: INSERT quant_signal_log
            DB-->>Notifier: {ok}
        end
    end
    
    Notifier-->>Caller: {webhook: {ok, error}, telegram: {ok, error}, ...}
```

---

## 5. 任务列表

### Phase 0: 基础设施准备（3天）

- [ ] **T0-01**: 项目基础设施 + 数据库表 + 路由注册骨架 (依赖: 无, 预计: 2天)
  - 新增 Python 依赖到 requirements.txt（cryptography, pyarrow）
  - 新增 ORM 模型：`backend/db/models/workflow.py`, `experiment.py`, `exchange.py`, `notification.py`
  - 数据库迁移脚本：创建 quant_workflow / quant_workflow_run / quant_workflow_node_output / quant_experiment / quant_experiment_result / quant_exchange_account / quant_notification_config / quant_strategy_notification / quant_signal_log 共 9 张表
  - 新增 7 个路由文件骨架：`regime_router.py`, `scoring_router.py`, `experiment_router.py`, `workflow_router.py`, `node_registry_router.py`, `exchange_router.py`, `notification_router.py`
  - 更新 `backend/core/router_registry.py` 注册新路由
  - 定义 `BacktestRunner` Protocol 在 `backend/db/models/backtest_runner.py`
  - 实现 `BacktraderAdapter` 适配器

- [ ] **T0-02**: Panda 插件节点核心框架移植 (依赖: T0-01, 预计: 1天)
  - 移植 `base_node.py`（BaseWorkNode，去掉 UserLogger 依赖，用 logging.getLogger 替代）
  - 移植 `work_node_registry.py`（@work_node 装饰器 + ALL_WORK_NODES）
  - 移植 `ui_control.py`（@ui 装饰器）
  - 移植 `node_loader.py`（动态加载器，改 import 路径）
  - 移植 `data_passthrough.py`（JSON/Parquet 数据传递）

### Phase 1: 纯算法移植（5天）

- [ ] **T1-01**: QD 实验管道核心算法移植 (依赖: T0-01, 预计: 2天)
  - 移植 `MarketRegimeService`（regime.py, ~170行，改 import 路径）
  - 移植 `StrategyScoringService`（scoring.py, ~80行，改 import 路径）
  - 移植 `StrategyEvolutionService`（evolution.py, 改 import 路径）
  - 移植 `DifferentialEvolutionOptimizer` + `TPEOptimizer`（optimizers.py, 纯 stdlib）
  - 移植 `ExperimentRunner` 非AI版（runner.py，适配 BacktestRunner Protocol）
  - 实现 `regime_service.py`, `scoring_service.py`, `experiment_service.py` 薄服务层

- [ ] **T1-02**: Panda 内置工作流节点移植 (依赖: T0-02, 预计: 2天)
  - 移植约 20 个无重依赖节点到 `backend/modules/work_nodes/`
  - 包含：code_node, formula_node, factor_build_node, factor_analysis_node, factor_ic_node, factor_correlation_node, factor_weight_node, feature_engineering_node, backtest_node, read_csv_node, save_csv_node, merge_nodes, pca_node, spearman_node, multi_factor_node, factor_chart_nodes, common_models
  - 改 import 路径（`panda_plugins.base` → `backend.modules.workflow_engine.base_node`）
  - 因子类节点需确认 `panda_factor` 依赖的可移植性（不可移植的标记 TODO）

- [ ] **T1-03**: 工作流执行引擎 + SQLite 存储 (依赖: T0-02, 预计: 1天)
  - 实现 `WorkflowExecutor`（拓扑排序 + 按序执行 + 状态更新）
  - 实现 `workflow_service.py`（CRUD + 运行触发）
  - 实验管道路由端点实现（regime/scoring/experiment 3 个 router）

### Phase 2: 适配层集成（8天）

- [ ] **T2-01**: 实验管道适配 + 前端面板 (依赖: T1-01, 预计: 3天)
  - ExperimentRunner 通过 BacktestRunner Protocol 调用 BacktraderAdapter
  - 实现 SSE 实时进度推送（复用 `backend/utils/sse.py`）
  - 前端实验管道页面：experiment/index.vue + 6 组件 + 2 composable + 1 store + 1 API
  - 前端市场环境页面：market-regime/index.vue + 3 组件 + 1 store + 1 API
  - 菜单注册（quant-analysis 下新增 experiment / market-regime 菜单项）

- [ ] **T2-02**: 工作流 API + 前端面板 + 节点发现 (依赖: T1-02 + T1-03, 预计: 3天)
  - 工作流路由端点实现（workflow_router + node_registry_router）
  - 前端工作流页面：workflow/index.vue + 5 组件 + 3 composable + 1 store + 1 API
  - 节点发现 API：`GET /api/v1/workflow/nodes` 返回 ALL_WORK_NODES 元数据
  - 前端节点面板：从 API 获取节点列表，按 group 分组展示
  - 工作流编辑器基础版（无 Vue Flow，先实现列表+配置面板）
  - 菜单注册（quant-analysis 下新增 workflow 菜单项）

- [ ] **T2-03**: 交易所连接器 + 通知推送 + 加密存储 (依赖: T0-01, 预计: 2天)
  - 移植 BaseRestClient ABC + Binance(合约+现货) + Bitget(合约+现货) 连接器
  - 实现 ExchangeFactory（仅 Binance + Bitget）
  - 实现 CredentialCrypto（Fernet 加密/解密）
  - 移植 SignalNotifier（Webhook/Telegram/Email 三通道）
  - 实现 exchange_service.py + notification_service.py
  - 实现 exchange_router.py + notification_router.py 端点

### Phase 3: 前端融合（8天）

- [ ] **T3-01**: Vue Flow 工作流可视化编辑器 (依赖: T2-02, 预计: 4天)
  - 安装 @vue-flow/core@1.x
  - 实现 FlowCanvas.vue（拖拽连线 + 节点渲染）
  - 实现 NodePalette.vue（节点面板，按分组展示）
  - 实现 NodeConfigPanel.vue（Pydantic JSON Schema → Element Plus 表单）
  - 实现 CodeNodeEditor.vue（Monaco Editor 集成）
  - 实现 RunStatusOverlay.vue（节点状态标记）
  - 实现 workflow/editor.vue（组装以上组件）

- [ ] **T3-02**: 实盘交易 + 通知中心前端页面 (依赖: T2-03, 预计: 4天)
  - 前端实盘交易页面：live-trading/index.vue + positions.vue + orders.vue + 4 组件 + 1 store + 1 API
  - 前端通知中心页面：notification/index.vue + preferences.vue + 3 组件 + 1 store + 1 API
  - 交易所连接弹窗（ExchangeConnectDialog：选择交易所 → 输入 API Key → 连接测试）
  - 通知偏好设置（ChannelConfig：Webhook/Email/Telegram 配置 + 测试发送）
  - 菜单注册（quant-analysis 下新增 live-trading / notification 菜单项）

---

## 6. 依赖包列表

### 6.1 Python 后端新增包

| 包名 | 版本约束 | 用途 |
|------|---------|------|
| `cryptography` | >=43.0.0 | Fernet 对称加密（交易所密钥存储） |
| `pyarrow` | >=14.0.0 | Parquet 文件读写（工作流节点间大数据传递） |
| `requests` | 已有 | HTTP 客户端（交易所 API / Webhook / Telegram） |

> **注意**: MarketRegimeService 和 StrategyScoringService 仅依赖 pandas/numpy（项目已有），无需新增。

### 6.2 Node 前端新增包

| 包名 | 版本约束 | 用途 |
|------|---------|------|
| `@vue-flow/core` | ^1.x | 工作流可视化编辑器画布 |
| `@vue-flow/background` | ^1.x | Vue Flow 背景网格 |
| `@vue-flow/controls` | ^1.x | Vue Flow 画布控制（缩放/居中） |
| `@vue-flow/minimap` | ^1.x | Vue Flow 小地图 |
| `echarts` | 已有 | 评分雷达图 + 环境分段时间线 |
| `monaco-editor` | >=0.45.0 | 代码节点编辑器 |

> **注意**: Element Plus / Tailwind CSS / Pinia / Vue Router 均已有，无需新增。

---

## 7. 共享知识（跨文件约定）

### 7.1 命名规范

```
后端模块:     snake_case（experiment_service.py, MarketRegimeService）
后端路由:     snake_case_router.py（regime_router.py, workflow_router.py）
ORM 模型:     PascalCase + ORM 后缀（WorkflowORM, ExperimentORM）
Pydantic:     PascalCase + Input/Output/Config 后缀
前端组件:     PascalCase.vue（FlowCanvas.vue, NodeConfigPanel.vue）
前端 composable: useCamelCase.ts（useWorkflowEditor.ts）
前端 store:   camelCase.ts（experiment.ts, workflow.ts）
数据库表:    quant_ 前缀 + snake_case（quant_workflow, quant_experiment）
API 路径:    /api/v1/{domain}（/api/v1/experiment, /api/v1/workflow）
```

### 7.2 API 响应格式

所有新增路由统一使用现有项目的 `res.data || []` 格式：

```python
# 成功
{"code": 0, "data": {...}, "message": "ok"}

# 失败
{"code": 1, "data": null, "message": "具体错误信息"}

# 列表
{"code": 0, "data": [...], "message": "ok"}
```

### 7.3 认证桥接

- 所有新增路由通过 Supabase JWT 中间件验证
- `user_id` 统一使用 Supabase Auth UUID（`str` 类型）
- QD 原始代码中的 `int user_id` 全部改为 `str user_id`
- 从 JWT token 中提取 user_id：`request.state.user_id`

### 7.4 错误处理模式

```python
from backend.core.exceptions import BizError

# 业务异常
raise BizError("实验配置无效：parameterSpace 不能为空")

# 路由层统一捕获
@router.post("/experiment/run")
async def run_experiment(...):
    try:
        result = await experiment_service.run(...)
        return {"code": 0, "data": result}
    except BizError as e:
        return {"code": 1, "data": None, "message": str(e)}
```

### 7.5 加密约定

```python
# 环境变量主密钥
QUANT_FERNET_KEY = os.environ["QUANT_FERNET_KEY"]  # Fernet key, 44字符 base64

# 加密存储
encrypted = fernet.encrypt(json.dumps(config).encode())
# 解密读取
config = json.loads(fernet.decrypt(encrypted).decode())
```

### 7.6 工作流节点间数据传递

```python
# 小数据（< 100KB）：直接 JSON
{"type": "json", "data": {"close": [1.0, 2.0], "dates": ["2025-01-01"]}}

# 大数据（>= 100KB）：Parquet 文件路径
{"type": "parquet", "path": "/tmp/workflow_runs/{run_id}/{node_id}_output.parquet"}
```

### 7.7 SSE 事件格式

```python
from backend.utils.sse import format_sse_event, create_sse_stream_response

# 实验进度事件
format_sse_event({"event": "candidate_backtest", "round": 1, "index": 3, "total": 10})
format_sse_event({"event": "round_done", "round": 1, "bestScore": 78.5})
format_sse_event({"event": "experiment_complete", "data": final_result})
```

### 7.8 日期时间约定

- 所有日期存储为 ISO 8601 字符串（`2025-01-15T08:30:00Z`）
- 前端传入日期格式：`YYYY-MM-DD`
- 实验管道 OOS 分割：70/30，最少 30 天总数据，最少 7 天 OOS

---

## 8. 待明确事项

| # | 问题 | 影响范围 | 建议 |
|---|------|---------|------|
| U1 | Panda 因子类节点依赖 `panda_factor` 库，该库是否可直接 `pip install`？还是需要手动移植？ | T1-02 节点移植 | 先标记依赖，不可安装的节点跳过 |
| U2 | Panda 回测节点依赖 `panda_backtest` 库，是否可用现有 BacktraderEngine 替代？ | T1-02 backtest_node | 实现新的 BacktestNode 桥接 BacktestRunner Protocol |
| U3 | 前端菜单注册方式（路由配置文件位置） | T2-01/02/03 前端 | 需确认现有路由配置结构 |
| U4 | Monaco Editor 集成方式（动态加载 vs 静态打包） | T3-01 代码编辑器 | 建议动态加载，避免包体积膨胀 |
| U5 | 工作流节点输出的 Parquet 文件清理策略 | T1-03 执行引擎 | 建议工作流运行完成后保留 24h，定时清理 |
| U6 | 交易所 WebSocket 实时推送是否首期支持 | T2-03 实盘交易 | 首期仅 REST API 轮询，WebSocket 列为 P2 |

---

## 9. 任务依赖图

```mermaid
graph TD
    T0_01[T0-01: 基础设施+DB表+路由骨架]
    T0_02[T0-02: Panda插件核心框架移植]
    
    T1_01[T1-01: QD实验管道算法移植]
    T1_02[T1-02: Panda内置节点移植]
    T1_03[T1-03: 工作流执行引擎+存储]
    
    T2_01[T2-01: 实验管道适配+前端面板]
    T2_02[T2-02: 工作流API+前端+节点发现]
    T2_03[T2-03: 交易所+通知+加密]
    
    T3_01[T3-01: Vue Flow工作流编辑器]
    T3_02[T3-02: 实盘交易+通知中心前端]
    
    T0_01 --> T0_02
    T0_01 --> T1_01
    T0_02 --> T1_02
    T0_02 --> T1_03
    T1_01 --> T2_01
    T1_02 --> T2_02
    T1_03 --> T2_02
    T0_01 --> T2_03
    T2_02 --> T3_01
    T2_03 --> T3_02
```
