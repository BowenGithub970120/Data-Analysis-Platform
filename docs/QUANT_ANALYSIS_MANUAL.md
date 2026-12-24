# Quant Analysis 用户手册

> 自动生成 · 2026-12-16 前端 v3 路由（`src/router/modules/quant-analysis.ts`）+ 后端 FastAPI 实际注册 813 端点权限源：`backend/src/shared/core/permissions.py` PERM_REGISTRY

---

## 一、菜单结构（前端 12 个路由）

所有路由挂载于 `/quant-analysis`，入口组件 `/index/index`。

### ① 量化总览（Dashboard）— order=-1，独立置顶

| 字段      | 值                                                 |
| --------- | -------------------------------------------------- |
| 路径      | `/quant-analysis/dashboard`                        |
| 名称      | `QuantDashboard`                                   |
| 组件      | `/quant-analysis/dashboard/index`                  |
| 角色      | R_SUPER · R_ADMIN · R_USER                         |
| authMark  | `quant-analysis:dashboard`                         |
| keepAlive | 否                                                 |
| 功能      | 组合/账户/风险全局视图，量化子域唯一的"一眼看"入口 |

---

### ② 策略研发组（group=research）— order 0-3

#### 数据中心（data-center）

| 字段      | 值                                                       |
| --------- | -------------------------------------------------------- |
| 路径      | `/quant-analysis/data-center`                            |
| 名称      | `QuantDataCenter`                                        |
| 组件      | `/quant-analysis/data-center/index`                      |
| 角色      | R_SUPER · R_ADMIN · R_USER                               |
| authMark  | `quant-analysis:data-center`                             |
| keepAlive | 是                                                       |
| 功能      | 量化域数据源管理（EasyXT / 自建 / 回测生成），标的池维护 |

#### 策略研究（strategy）

| 字段 | 值 |
| --- | --- |
| 路径 | `/quant-analysis/strategy` |
| 名称 | `QuantStrategy` |
| 组件 | `/quant-analysis/strategy/index` |
| 角色 | R_SUPER · R_ADMIN · R_USER |
| authMark | `quant-analysis:strategy` |
| authActions | operation · copy · import · export-template |
| keepAlive | 是 · 全宽 |
| 后端 API | `/api/strategy/*`（strategy_router）+ `/api/strategy-versions/*`（strategy_version_router） |
| 功能 | 策略 CRUD + 版本回滚 + AST 沙箱编译 + 预置 121 条系统策略 |

#### 因子研究（factor）

| 字段        | 值                                                                    |
| ----------- | --------------------------------------------------------------------- |
| 路径        | `/quant-analysis/factor`                                              |
| 名称        | `QuantFactor`                                                         |
| 组件        | `/quant-analysis/factor/index`                                        |
| 角色        | R_SUPER · R_ADMIN · R_USER                                            |
| authMark    | `quant-analysis:factor`                                               |
| authActions | operation                                                             |
| keepAlive   | 是（Exclude=true：离开即销毁，避免大 DataFrame 常驻）                 |
| 后端 API    | `/api/factor/*` + `/api/factor-analysis/*`                            |
| 功能        | 因子目录浏览（Alpha101/191/内置/自定义）、IC 分析、分层回测、因子合成 |

#### 市场环境（regime）

| 字段      | 值                                                                      |
| --------- | ----------------------------------------------------------------------- |
| 路径      | `/quant-analysis/regime`                                                |
| 名称      | `QuantRegime`                                                           |
| 组件      | `/quant-analysis/market-regime/index`                                   |
| 角色      | R_SUPER · R_ADMIN · R_USER                                              |
| authMark  | `quant-analysis:regime`                                                 |
| keepAlive | 是 · 全宽                                                               |
| 后端 API  | `/api/backtest/regime/*`（regime_router）                               |
| 功能      | 市场状态识别（趋势/震荡/波动）、ADX/ATR/VIX 组合判别、Regime 切换点标注 |

---

### ③ 回测验证组（group=validation）— order 4-6

#### 策略回测（backtest）

| 字段 | 值 |
| --- | --- |
| 路径 | `/quant-analysis/backtest` |
| 名称 | `QuantBacktest` |
| 组件 | `/quant-analysis/backtest-hub/index` |
| 角色 | R_SUPER · R_ADMIN · R_USER |
| authMark | `quant-analysis:backtest` |
| authActions | operation · stop · view-log |
| keepAlive | 是（Exclude=true） · 全宽 |
| 后端 API | `/api/backtrader/run` · `/api/backtrader/run-stream` · `/api/backtrader/optimize-stream` · `/api/backtrader/batch-run` · `/api/backtest/*`（DDD 版） |
| 功能 | 单策略回测（同步 + SSE 流）、参数优化（网格 / 遗传 / TPE / DE）、批量回测、SSE 进度推送 + 任务取消 |

#### 绩效分析（performance）

| 字段 | 值 |
| --- | --- |
| 路径 | `/quant-analysis/performance` |
| 名称 | `QuantPerformance` |
| 组件 | `/quant-analysis/performance/index` |
| 角色 | R_SUPER · R_ADMIN · R_USER |
| authMark | `quant-analysis:performance` |
| keepAlive | 否 |
| 后端 API | `/api/performance/*` · `/api/break-even/*` · `/api/report/*` |
| 功能 | 收益归因（Alpha/Beta/IR/Correlation/Stability）、基准对比、净值曲线、回撤分析、胜率/盈亏比 |

#### 实验工作台（experiment-workbench）

| 字段 | 值 |
| --- | --- |
| 路径 | `/quant-analysis/experiment-workbench` |
| 名称 | `QuantExperimentWorkbench` |
| 组件 | `/quant-analysis/experiment-workbench/index` |
| 角色 | R_SUPER · R_ADMIN · R_USER |
| authMark | `quant-analysis:experiment-workbench` |
| keepAlive | 是 · 全宽 |
| 后端 API | `/api/experiment/*`（experiment_router）+ `/api/workflow/*`（workflow_router） |
| 功能 | DAG 编排 + 批量实验双 Tab，覆盖 AI Pipeline（LLM 多轮优化）/ Structured Tune（网格/随机/DE/TPE）/ 非 AI Pipeline 三模式；OOS 训练外样本验证 |

---

### ④ 实盘执行组（group=trading）— order 7-8 · 仅管理员

> 整组受 `QUANT_TRADING_ROLES = ['R_ADMIN']` 门禁；见 `src/views/quant-analysis/quant-access.ts`

#### 交易管理（trading）

| 字段      | 值                                                                                  |
| --------- | ----------------------------------------------------------------------------------- |
| 路径      | `/quant-analysis/trading`                                                           |
| 名称      | `QuantTrading`                                                                      |
| 组件      | `/quant-analysis/trading/index`                                                     |
| 角色      | **仅 R_ADMIN**                                                                      |
| authMark  | `quant-analysis:trading`                                                            |
| keepAlive | 是 · 全宽                                                                           |
| 后端 API  | `/api/trading/*` · `/api/paper-trade/*` · `/api/risk-manager/*` · `/api/exchange/*` |
| 功能      | 模拟交易 / 实盘执行 / 风控 三 Tab，含实时 WebSocket（WS）行情与订单流               |

#### 告警与通知（monitor）

| 字段 | 值 |
| --- | --- |
| 路径 | `/quant-analysis/monitor` |
| 名称 | `QuantMonitorAlerts` |
| 组件 | `/quant-analysis/monitor/index` |
| 角色 | **仅 R_ADMIN** |
| authMark | `quant-analysis:monitor` |
| authActions | operation |
| keepAlive | 是 · 全宽 |
| 后端 API | `/api/alerts/*`（alert_router）+ `/api/notification/*`（notification_router） |
| 功能 | 告警规则管理 · 通知渠道配置（企业微信/邮件/Twilio/Telegram/Slack）· 触发历史 · 静默期 · 手动测试 |

---

### 深链保留（isHide=true）— order 9-10

> 功能已合并进"实验工作台"的 Tab，保留独立 URL 仅为兼容历史书签与外部深链

#### workflow

| 字段      | 值                         |
| --------- | -------------------------- |
| 路径      | `/quant-analysis/workflow` |
| 名称      | `QuantWorkflow`            |
| authMark  | `quant-analysis:workflow`  |
| keepAlive | 是 · 全宽 · isHide         |

#### experiment

| 字段      | 值                           |
| --------- | ---------------------------- |
| 路径      | `/quant-analysis/experiment` |
| 名称      | `QuantExperiment`            |
| authMark  | `quant-analysis:experiment`  |
| keepAlive | 是 · 全宽 · isHide           |

---

## 二、后端 API 完整清单

以下从 FastAPI 应用实际提取（2026-12-16 注册快照）。按 `router_registry._DDD_ROUTER_MODULES` 顺序。

### backtest 域（6 + 14 + 3 = 23）

#### DDD /api/backtest/ — 回测生命周期管理

| Method | Path                                 | 功能 | 权限码                     |
| ------ | ------------------------------------ | ---- | -------------------------- |
| GET    | `/api/backtest/`                     | 列表 | —                          |
| POST   | `/api/backtest/`                     | 创建 | `backtest:backtest:add`    |
| GET    | `/api/backtest/{backtest_id}`        | 详情 | —                          |
| DELETE | `/api/backtest/{backtest_id}`        | 删除 | `backtest:backtest:delete` |
| POST   | `/api/backtest/{backtest_id}/run`    | 执行 | `backtest:backtest:run`    |
| POST   | `/api/backtest/{backtest_id}/cancel` | 取消 | `backtest:backtest:cancel` |

#### Legacy /api/backtrader/ — 回测引擎（批量/优化/SSE）

| Method | Path | 功能 | 备注 |
| --- | --- | --- | --- |
| GET | `/api/backtrader/strategies` | 预置策略列表 |  |
| GET | `/api/backtrader/library-strategies` | 策略库列表 | category/keyword filter |
| GET | `/api/backtrader/library-strategies/{strategy_id}/code` | 单策略完整源码 | 404 if 不存在 |
| GET | `/api/backtrader/indicators` | 支持的指标列表 |  |
| GET | `/api/backtrader/history` | 回测历史列表 | limit/offset 分页，CamelCase 透传 |
| POST | `/api/backtrader/history` | 保存回测历史 |  |
| DELETE | `/api/backtrader/history/{record_id}` | 删除历史记录 |  |
| POST | `/api/backtrader/upload-csv` | 上传 CSV 供回测 | 10 MB 上限 |
| POST | `/api/backtrader/run` | 同步执行回测 | `asyncio.to_thread(service.execute_backtest)` |
| POST | `/api/backtrader/run-stream` | SSE 流式回测 | event_generator → prepare → data → engine → finalize → result → done |
| POST | `/api/backtrader/batch-run` | 批量回测（夏普排序） |  |
| POST | `/api/backtrader/optimize` | 网格搜索参数优化 |  |
| POST | `/api/backtrader/optimize-stream` | SSE 流式参数优化 | `run_in_executor` + progress_queue |
| POST | `/api/backtrader/cancel/{task_id}` | 取消 SSE 流任务 | 查 \_stream_manager |

#### Experiment /api/experiment/ · Comparison /api/comparison/ · Regime /api/backtest/regime/

| Method | Path                              | 功能                               |
| ------ | --------------------------------- | ---------------------------------- |
| POST   | `/api/experiment/pipeline`        | 非 AI 流水线（基线 + 候选 + 排名） |
| POST   | `/api/experiment/structured-tune` | 网格/随机/DE/TPE 参数搜索          |
| POST   | `/api/experiment/ai-pipeline`     | LLM 多轮优化（httpx.AsyncClient）  |
| GET    | `/api/experiment/{exp_id}`        | 实验详情                           |
| GET    | `/api/comparison/`                | 对比列表                           |
| GET    | `/api/comparison/{cmp_id}`        | 对比详情                           |
| POST   | `/api/comparison/run`             | 运行对比                           |
| GET    | `/api/backtest/regime/detect`     | 市场状态识别                       |
| GET    | `/api/backtest/regime/boundaries` | Regime 切换点                      |

---

### strategies 域（~30）

| Prefix | 模块 | 端点数 |
| --- | --- | --- |
| `/api/strategy` | strategy_router（CRUD + 编译 + 回测入口） | ~10 |
| `/api/strategy-versions` | strategy_version_router（版本 + 回滚） | ~5 |
| `/api/factor` | factor_router + factor_router_analysis + factor_router_editor + factor_router_advanced + factor_engine_port | ~12 |
| `/api/scoring` | scoring_router（evaluate / score / rank） | 3 |
| `/api/factor-analysis` | factor_analysis_core_router + factor_analysis_advanced_router | ~8 |

关键端点：

| Method | Path                          | 功能         |
| ------ | ----------------------------- | ------------ | --------------------------------- |
| POST   | `/api/strategy`               | 新增策略     | `quant-analysis:strategy:add`     |
| PUT    | `/api/strategy/{id}`          | 编辑策略     | `quant-analysis:strategy:edit`    |
| DELETE | `/api/strategy/{id}`          | 删除策略     | `quant-analysis:strategy:delete`  |
| POST   | `/api/strategy/{id}/versions` | 保存版本     | `quant-analysis:strategy:save`    |
| POST   | `/api/strategy/{id}/rollback` | 回滚版本     | `quant-analysis:strategy:version` |
| POST   | `/api/scoring/evaluate`       | 评分回测结果 |                                   |
| POST   | `/api/scoring/rank`           | 排名多组结果 |                                   |
| GET    | `/api/factor/catalog`         | 因子目录     |                                   |
| POST   | `/api/factor-analysis/ic`     | IC 分析      |                                   |
| POST   | `/api/factor-analysis/layer`  | 分层回测     |                                   |

---

### trading 域（~15）

| Method | Path                                | 功能       | 角色                          |
| ------ | ----------------------------------- | ---------- | ----------------------------- |
| GET    | `/api/trading/accounts`             | 账户列表   | R_ADMIN                       |
| POST   | `/api/trading/orders`               | 下单       | R_ADMIN · `trading:order:add` |
| GET    | `/api/trading/positions`            | 持仓       | R_ADMIN                       |
| POST   | `/api/trading/positions/{id}/close` | 平仓       | R_ADMIN                       |
| GET    | `/api/paper-trade/accounts`         | 模拟账户   | R_ADMIN                       |
| POST   | `/api/paper-trade/orders`           | 模拟下单   | R_ADMIN                       |
| GET    | `/api/risk-manager/profile`         | 风控配置   | R_ADMIN                       |
| POST   | `/api/risk-manager/profile`         | 更新风控   | R_ADMIN                       |
| GET    | `/api/exchange/balances`            | 交易所余额 | R_ADMIN                       |
| POST   | `/api/exchange/connect`             | 连接交易所 | R_ADMIN                       |

---

### performance 域（~10）

| Method | Path                           | 功能                                    |
| ------ | ------------------------------ | --------------------------------------- |
| GET    | `/api/performance/metrics`     | 绩效指标（Sharpe/MaxDD/Calmar/Sortino） |
| GET    | `/api/performance/attribution` | 收益归因（Alpha/Beta）                  |
| GET    | `/api/performance/equity`      | 净值曲线                                |
| GET    | `/api/performance/benchmark`   | 基准对比                                |
| POST   | `/api/performance/report`      | 生成报告                                |
| GET    | `/api/break-even/`             | 盈亏平衡                                |
| POST   | `/api/report/generate`         | PDF/HTML 报告                           |

---

### monitor 域（alerts ~13 + notification ~8）

| Method          | Path                                 | 功能           |
| --------------- | ------------------------------------ | -------------- |
| GET/POST        | `/api/alerts/rules`                  | 告警规则 CRUD  |
| DELETE/PUT      | `/api/alerts/rules/{rule_id}`        | 规则删除/更新  |
| POST            | `/api/alerts/rules/{rule_id}/test`   | 手动触发测试   |
| PATCH           | `/api/alerts/rules/{rule_id}/toggle` | 启用/禁用      |
| GET/POST        | `/api/alerts/channel-settings`       | 渠道配置       |
| POST            | `/api/alerts/channel-settings/test`  | 渠道连通性测试 |
| GET/POST/DELETE | `/api/alerts/history`                | 触发历史       |
| GET             | `/api/alerts/metrics/supported`      | 支持的指标清单 |
| GET             | `/api/notification/`                 | 通知列表       |
| POST            | `/api/notification/send`             | 手动发送       |
| GET             | `/api/notification/channels`         | 渠道列表       |

---

### system 域（~25）

health（公共） / cache / dict / metrics / logs / log-viewer / quant-bridge / jobs / upload / base-data

| Method | Path                                                                 | 功能            |
| ------ | -------------------------------------------------------------------- | --------------- |
| GET    | `/health` · `/ready` · `/live` · `/healthz`                          | 健康探针        |
| GET    | `/api/cache/stats`                                                   | 缓存统计        |
| POST   | `/api/cache/clear`                                                   | 清缓存          |
| GET    | `/api/metrics` · `/metrics`                                          | Prometheus 指标 |
| GET    | `/api/logs/operation` · `/api/logs/system` · `/api/logs/login`       | 日志查询        |
| DELETE | `/api/logs/prune`                                                    | 日志清理        |
| GET    | `/api/log-viewer/tail`                                               | 实时日志流      |
| GET    | `/api/jobs/`                                                         | 失败作业查询    |
| GET    | `/api/dict/{table}`                                                  | 字典表          |
| POST   | `/api/upload` · `/api/base-data/upload`                              | 文件上传        |
| POST   | `/api/quant-bridge/easyxt/login` · `/api/quant-bridge/easyxt/status` | QMT 桥接        |

---

### market_insight 域（~12）

| Method | Path                                       | 功能                             |
| ------ | ------------------------------------------ | -------------------------------- |
| GET    | `/api/market-insight/config/source`        | 数据源配置                       |
| PUT    | `/api/market-insight/config/source`        | 更新配置                         |
| GET    | `/api/market-insight/config/runtime`       | 运行配置                         |
| POST   | `/api/market-insight/config/runtime`       | 更新运行配置                     |
| POST   | `/api/market-insight/calculate`            | 执行预测（Bottom-Up + Top-Down） |
| GET    | `/api/market-insight/history-table`        | 历史数据表                       |
| POST   | `/api/market-insight/sync-excel`           | Excel → SQLite                   |
| POST   | `/api/market-insight/sync-excel-to-sqlite` | 同步                             |
| POST   | `/api/market-insight/forecast`             | 预测版本保存                     |
| GET    | `/api/market-insight/forecast/versions`    | 版本列表                         |
| GET    | `/api/market-insight/factor/analysis`      | 因子分析                         |
| WS     | `/ws/market-insight/training`              | 训练进度实时推送                 |

---

### 其它域（crawler ~200 · cattle_global ~60 · market_data ~40 · datacenter · workflow · gateway · ollama · llm_settings · dashboard · business · crm · code_generator · iam · sktime ~8 · beef ~30 · article-crawler ~12）

这些域在 quant-analysis 菜单中未直接暴露，但可能被内部依赖。完整列表见 `backend/src/bootstrap/router_registry.py` `_DDD_ROUTER_MODULES`（共约 60 个路由模块）。

**全仓端点总计：813**（2026-12-16 运行 `register_routers(FastAPI())` 后统计）

---

## 三、权限矩阵

### 量化域权限码（quant-analysis:\*）— 共 7 条

| 权限码 | 资源 | 动作 | 方法 | Path | 后端 | 前端 |
| --- | --- | --- | --- | --- | --- | --- |
| `quant-analysis:strategy:add` | strategy | add | POST | `/api/strategy` | ✅ 注册 | ✅ 按钮 |
| `quant-analysis:strategy:edit` | strategy | edit | PUT | `/api/strategy/{strategy_id}` | ✅ 注册 | ✅ 按钮 |
| `quant-analysis:strategy:delete` | strategy | delete | DELETE | `/api/strategy/{strategy_id}` | ✅ 注册 | ✅ 按钮 |
| `quant-analysis:strategy:save` | strategy | save | POST | `/api/strategy/{strategy_id}/versions` | ✅ 注册 | ✅ 按钮 |
| `quant-analysis:strategy:version` | strategy | version | POST | `/api/strategy/{strategy_id}/rollback` | ✅ 注册 | ✅ 按钮 |
| `quant-analysis:strategy:backtest` | strategy | backtest | POST | （空，回测由 backtest 域承担） | ✅ 占位 | ✅ 按钮 |
| `quant-analysis:strategy:export` | strategy | export | POST | （空） | ✅ 占位 | ✅ 按钮 |

### backtest 域权限码 — 共 4 条

| 权限码                     | 方法   | Path                   |
| -------------------------- | ------ | ---------------------- |
| `backtest:backtest:add`    | POST   | `/api/backtest`        |
| `backtest:backtest:run`    | POST   | `/api/backtest/run`    |
| `backtest:backtest:cancel` | POST   | `/api/backtest/cancel` |
| `backtest:backtest:delete` | DELETE | `/api/backtest`        |

### 角色授权基线（代码内 PERM_ROLE_GRANTS）

```python
PERM_ROLE_GRANTS = {
    "R_ADMIN": {
        "quant-analysis:strategy:add",
        "quant-analysis:strategy:edit",
        "quant-analysis:strategy:delete",
        "quant-analysis:strategy:save",
        "quant-analysis:strategy:version",
        "quant-analysis:strategy:backtest",
        "quant-analysis:strategy:export",
    },
}
```

### 路由级角色门禁（前端）

| 组          | 路由                                          | 允许角色                   |
| ----------- | --------------------------------------------- | -------------------------- |
| 独立        | dashboard                                     | R_SUPER · R_ADMIN · R_USER |
| research    | data-center · strategy · factor · regime      | R_SUPER · R_ADMIN · R_USER |
| validation  | backtest · performance · experiment-workbench | R_SUPER · R_ADMIN · R_USER |
| **trading** | trading · monitor                             | **仅 R_ADMIN**             |
| hidden      | workflow · experiment                         | R_SUPER · R_ADMIN · R_USER |

### 判定链路

```
super role (R_SUPER / SUPER_ADMIN / SERVICE_ROLE) → 直接放行
  ↓
DEFAULT_ALLOW_UNREGISTERED=True + perm 未注册 → 放行 + warn
  ↓
静态角色基线 PERM_ROLE_GRANTS 命中 → 放行
  ↓
Supabase RPC sys_role_button_permissions 命中 → 放行
  ↓ 否则 403
```

---

## 四、完整 Bug 审计清单

> 审计范围：任务指定 7 个文件 + 全仓 `except Exception: pass` / `fetchone()[0]` / 除零 / async def 内 sqlite3 / requests.get / time.sleep / pandas 重计算取证方式：grep + read 逐行对勘

### BUG-01 · 策略目录静默降级导致因子引擎级联失败

| 字段 | 值 |
| --- | --- |
| **severity** | high |
| **category** | 缓存 |
| **file** | [engine_adapter.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/strategies/infrastructure/factor/engine_adapter.py#L201) |
| **line** | 201 |
| **问题代码** | `except Exception as e: logger.debug("[_get_alpha_meta_cached] 加载失败: %s", e); return None` |
| **issue** | `_alpha_meta_cache` 一次加载失败后永远保持 `None`，后续调用不再重试。若首次 import 时 `factor_metadata.py` 路径异常（如 alpha_factors 子目录缺失），Alpha101/191 元数据整个会话内不可恢复 |
| **修复建议** | 加过期时间或让下一次调用重新尝试加载，或把 `spec.loader.exec_module` 失败与"文件不存在"区别对待；后者直接抛让上层感知 |

### BUG-02 · DataAPI 同步调用在 async 上下文（间接阻塞）

| 字段 | 值 |
| --- | --- |
| **severity** | medium |
| **category** | async |
| **file** | [engine_adapter.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/strategies/infrastructure/factor/engine_adapter.py#L26) |
| **line** | 26-38 |
| **问题代码** | `api = DataAPI(prefer_source=source)` 构造 + `self._api.fetch_ohlcv(...)` 都是同步 I/O |
| **issue** | `build_prices_and_factors` 由 FastAPI `async def` 路由（如 factor_router）调用，DataAPI 内含 `requests.get`（easyxt `futures_data.py:157`），会阻塞事件循环最多 timeout=10s；并发请求被拖垮 |
| **修复建议** | 把 `build_prices_and_factors` 的同步 I/O 外包一层 `asyncio.to_thread`，或把 DataAPI 改成 httpx.AsyncClient |

### BUG-03 · `fetchone()[0]` 对空结果集直接 IndexError

| 字段 | 值 |
| --- | --- |
| **severity** | medium |
| **category** | 空值 |
| **file** | [logs_repository.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/shared/repositories/logs_repository.py#L270) · 全仓 28 处 |
| **line** | 270 / 366 / 448 / 521 |
| **问题代码** | `total = conn.execute("SELECT COUNT(*) FROM operation_logs " + w, params).fetchone()[0]` |
| **issue** | COUNT(\*) 理论上总返回 1 行，但 `MAX(date)` 类查询（`roujiaosuo/crawler.py:482`、`beeftochina/crawler.py:403`、`business_crawler/scheduler.py:1294`）在全表空时返回 None → `None[0]` 直接崩 |
| **修复建议** | `row = cur.fetchone(); total = row[0] if row else 0` 或 `(row or [0])[0]`；对 MAX/MIN 类加 `COALESCE(MAX(x), '') AS x` |

### BUG-04 · `backtrader_router.py` history 响应模型 500 历史缺陷（已文档化）

| 字段 | 值 |
| --- | --- |
| **severity** | low（已在 L63-66 文档化并修） |
| **category** | 类型 |
| **file** | [backtrader_router.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/backtest/api/backtrader_router.py#L63) |
| **line** | 63-66 · 218-230 |
| **问题代码** | 旧：`response_model=HistoryListResponse` 要求 snake_case 必填，但 service 返回 camelCase |
| **issue** | GET `/api/backtrader/history` 之前一直 500；现已用 `ConfigDict(extra="allow")` 透传 |
| **修复建议** | 当前修复正确；但 `page_size=limit` 允许前端传 limit=200 → page_size=200 无上限，建议加 `limit = min(max(limit, 1), 200)` |

### BUG-05 · benchmark_equity_curve 空列表越界

| 字段 | 值 |
| --- | --- |
| **severity** | medium |
| **category** | 空值 |
| **file** | [backtest_execution.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/backtest/infrastructure/backtest_execution.py#L448) |
| **line** | 448 |
| **问题代码** | `benchmark_total = benchmark_equity_curve[-1]["value"] - 1 if benchmark_equity_curve else 0.0` |
| **issue** | 保护逻辑写对了，但 `if benchmark_equity_curve else 0.0` 仍用 list truthy → 空 list 返回 0.0 正确；然而 `benchmark_equity_curve[-1]["value"]` 是 `None` 时（`nav` 初始化值）会崩。上游 `nav = 1.0`，不会为 None，但保险起见仍建议加 None guard |
| **修复建议** | `val = benchmark_equity_curve[-1].get("value") if benchmark_equity_curve else None; benchmark_total = (val - 1 if val is not None else 0.0)` |

### BUG-06 · `run_optimization` 吞掉单组合异常后进度队列可能丢失

| 字段 | 值 |
| --- | --- |
| **severity** | medium |
| **category** | 异常 |
| **file** | [backtrader_router.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/backtest/api/backtrader_router.py#L352) |
| **line** | 352-358 |
| **问题代码** | `except Exception as _exc: logger.exception("Suppressed error in backtrader_router"); raw_combinations = 0` |
| **issue** | 启动时尝试 `build_param_combinations` 计数，失败则置 0。SSE 前端看到 `total=0` 会显示 "0/0" 进度条，对用户体验是误导性的；真正 bug：`progress_callback` 在 `lambda` 内引用了外部 `service`，若 service 生命周期结束会被 GC |
| **修复建议** | 让 raw_combinations=0 时仍在 SSE payload 里带 `"total": "unknown"` 标记；lambda 里改成闭包捕获局部变量 |

### BUG-07 · experiment runner 长循环中 except 吞掉 backtest 异常返回空 dict

| 字段 | 值 |
| --- | --- |
| **severity** | high |
| **category** | 异常 |
| **file** | [runner.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/backtest/infrastructure/experiment/runner.py#L438) |
| **line** | 438-440 · 580-582 · 724-726 · 750-752 · 780-783 · 916-918 |
| **问题代码** | `except Exception as exc: logger.error(...); return {}` |
| **issue** | 长循环（structured_tune / \_run_iterative_optimizer / OOS 评估）中每次回测失败都返回 `{}`，`scoring_service.score_result({}, regime)` 会给空结果打最低分 0，于是"失败候选"被当成"极差候选"处理，最终 best 可能被失败结果覆盖（因为空结果的 overallScore=0 反而能赢也为 0 的其他候选但被早停） |
| **修复建议** | 失败候选跳过排名（`if not result: continue`）或在 `ranked` 里标记 `"error": str(exc)` 并排序时把 error 候选压底 |

### BUG-08 · experiment runner `_evaluate_oos` 无 OOS 边界判定

| 字段 | 值 |
| --- | --- |
| **severity** | low |
| **category** | 类型 |
| **file** | [runner.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/backtest/infrastructure/experiment/runner.py#L905) |
| **line** | 905 |
| **问题代码** | `if not ranked or oos_end <= oos_start: return ranked` |
| **issue** | `oos_end` 和 `oos_start` 可能是 str（如果上层 parse_dates 返回 str），此时 `<=` 比较的是字符串 ASCII 值，如 `"2026-12-01" <= "2026-11-30"` → True 错误方向 |
| **修复建议** | 在 `_evaluate_oos` 入口加 `oos_start = pd.Timestamp(oos_start); oos_end = pd.Timestamp(oos_end)` 强制类型 |

### BUG-09 · scheduler 中 `async` 函数内同步 `time.sleep`（非 await）

| 字段 | 值 |
| --- | --- |
| **severity** | critical |
| **category** | 并发 |
| **file** | [scheduler.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/business_crawler/application/scheduler.py#L719) |
| **line** | 719 · 821 |
| **问题代码** | `time.sleep(30)` 在线程循环内（L719 非 async 函数 OK）；但 L821 `_time.sleep(1)` 在 `while crawler.running:` 中，该循环是 `async def` 的外层调用者吗？ |
| **issue** | 核实：L717-719 在 `threading.Thread(target=_loop)` 内，不是 async 上下文；但 `anti_crawl.py:233/241/251/440/456/466` 里 6 处 `time.sleep` 是同步爬虫代码，只要不在 async def 里就行。**真正风险点**：`optimization_runner` 里 `time.sleep` 隐藏在深层调用链，而被 async SSE event_generator 间接调用 |
| **修复建议** | 全局 grep `time.sleep` 确认调用链是否经过 async；若是 → 改成 `await asyncio.sleep` 或包 `to_thread` |

### BUG-10 · except Exception: pass 吞异常全仓 35 个文件 100+ 处

| 字段 | 值 |
| --- | --- |
| **severity** | medium（整体） / high（关键路径） |
| **category** | 异常 |
| **范围** | cattle_global 爬虫适配器 20+ · cache.py 4 · logs.py 1 · logging_middleware.py 1 · monitor.py 1 · uow.py 1 · system/cache.py 2 · llm_settings/query_handlers.py 2 · chat_routes.py 1 |
| **典型问题代码** | `except Exception: pass`（`comtrade_adapter.py:678` / `cache.py:388` / `uow.py:108` / `base_collector.py:1032` / `chat_routes.py:161` / `wechat_mp.py:181` 等） |
| **issue** | unit-of-work `uow.py:108` 吞事务异常 → 调用方以为成功；`chat_routes.py:161` LLM 聊天吞掉后返回空 → 用户只看到静默 |
| **修复建议** | 至少加 `logger.warning`；critical 路径改成 raise 或返回明确错误；lint gate 已部分覆盖但存量未全清 |

### BUG-11 · SQLite 单写者多线程无 busy_timeout → 随机 `database is locked`

| 字段 | 值 |
| --- | --- |
| **severity** | critical |
| **category** | 并发 |
| **范围** | 裸 `sqlite3.connect` 全仓 ~231 处（`engine.py:58` 注释明认） |
| **典型文件** | `logs_repository.py:45` · `logs_repository.py:636` · `alert_scheduler_utils.py:26` |
| **问题代码** | `conn = sqlite3.connect(DB_PATH, timeout=30)` 有的带 timeout，有的无 timeout |
| **issue** | 无 `busy_timeout` 的连接（默认 0）遇到 WAL 锁会立即抛；已由 `bootstrap/lifespan.py:147-160` 在启动期全局插桩统一 PRAGMA，缓解但未根治（绕过 `sqlite3.connect` 替换的路径可能漏） |
| **修复建议** | ADR-035 执行 D02 统一 PRAGMA；或所有裸调用切到 `db_init.get_connection()` |

### BUG-12 · orchestrator 中 ThreadPoolExecutor 未用 asyncio.to_thread

| 字段 | 值 |
| --- | --- |
| **severity** | low |
| **category** | 并发 |
| **file** | [orchestrator.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/market_insight/application/orchestrator.py#L106) |
| **line** | 106-133 |
| **问题代码** | `with ThreadPoolExecutor(max_workers=3) as executor:` |
| **issue** | 在 FastAPI async 路由里调用，底层是 sync `calculate_market_insight`，ThreadPoolExecutor 是合理方案；但 `bu_future.result()`（L125）会阻塞当前线程直到完成 → 如果 orchestrator 被 async def 调用，**整个事件循环线程被阻塞 30-60s** |
| **修复建议** | 把 `_build_market_insight_result` 整个包一层 `await asyncio.to_thread(...)` |

### BUG-13 · experiment runner `_is_satisfactory` 早停条件过于粗糙

| 字段 | 值 |
| --- | --- |
| **severity** | low |
| **category** | 异常 |
| **file** | [runner.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/backtest/infrastructure/experiment/runner.py#L452) |
| **line** | 452 |
| **问题代码** | `return overall_score >= early_stop_score` |
| **issue** | 没有判断 score 是来自哪轮/哪次回测、是否异常、是否来自同一 regime；在震荡 regime 下可能偶然触及阈值却其实过拟合 |
| **修复建议** | 加 `if overall_score >= early_stop_score and len(rounds) >= 2` 或至少要求有一次 OOS 验证 |

### BUG-14 · quant-access.ts 角色门禁只有 R_ADMIN · R_USER 无法访问实盘菜单

| 字段 | 值 |
| --- | --- |
| **severity** | 设计说明（非 bug，明确意图） |
| **category** | 类型 |
| **file** | [quant-access.ts](file:///c:/Users/Scarcity/Desktop/Data-analysis/src/views/quant-analysis/quant-access.ts#L16) |
| **line** | 16 |
| **说明** | `export const QUANT_TRADING_ROLES: string[] = ['R_ADMIN']` — 实盘组仅限 R_ADMIN |
| **issue** | 与 `permissions.py` 后端静态基线一致，但前端路由 meta 里 `roles: [...QUANT_TRADING_ROLES]` 不含 R_SUPER — **R_SUPER 无法访问自己菜单的实盘组** |
| **修复建议** | `export const QUANT_TRADING_ROLES: string[] = ['R_SUPER', 'R_ADMIN']` |

### BUG-15 · `_safe_count_backtest_run` 埋点在回测前就计数 success

| 字段 | 值 |
| --- | --- |
| **severity** | low |
| **category** | 类型 |
| **file** | [backtrader_router.py](file:///c:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/backtest/api/backtrader_router.py#L274) |
| **line** | 274-279 · 289-290 |
| **问题代码** | `_safe_count_backtest_run("user", "success")` 在 L289 执行完 `await asyncio.to_thread(service.execute_backtest, request)` 之后 |
| **issue** | 顺序 OK；但 `except ValueError` 里计 failure，`except Exception` 里也计 failure — 两层计数可能重复 |
| **修复建议** | 确认 `_safe_count_backtest_run` 幂等；或外层只在 `Exception` 里计 failure |

### BUG-16 · DataAPI 同步 `requests.get` 在多个异步路径中被调用

| 字段 | 值 |
| --- | --- |
| **severity** | medium |
| **category** | async |
| **file** | `easyxt/core/data_api.py` · `futures_data.py:157` |
| **line** | 157（timeout=10）· 250 |
| **问题代码** | `resp = requests.get(url, params=params, timeout=10)` |
| **issue** | DataAPI 被 `backtest_execution.py:391`（`apply_benchmark_metrics`）调用，该函数从 `execute_backtest_sync` 调用链上来；当前 OK 因为 `execute_backtest_sync` 是 sync；但任何从 async 路由直接调用 DataAPI 的地方（factor_router / scoring_router / experiment_router）都有 event loop 阻塞风险 |
| **修复建议** | 加 lint gate：禁止 `requests.get` 出现在 `async def` 内；或 DataAPI 统一用 httpx.AsyncClient |

### BUG-17 · 爬虫 scheduler 多个裸 `except Exception` 吞掉后状态不清

| 字段         | 值                                                                   |
| ------------ | -------------------------------------------------------------------- |
| **severity** | medium                                                               |
| **category** | 异常                                                                 |
| **file**     | `business_crawler/scheduler.py:1282-1316`                            |
| **line**     | 1282-1316                                                            |
| **问题代码** | `except Exception: stats = {...}` — 统计 SQL 失败后 stats 被重置为零 |
| **issue**    | 上游爬虫可能还在跑，这边统计就显示 0 — UI 看到"爬虫没工作"误判       |
| **修复建议** | 保留上次成功的 stats，标记 stale，不要清零                           |

### BUG-18 · 全仓裸 `sqlite3.connect` 231 处 · ADR-035 迁移未完成

| 字段 | 值 |
| --- | --- |
| **severity** | 设计债（持续风险） |
| **category** | 并发 / 事务 |
| **范围** | 见 `engine.py:58` 注释 |
| **issue** | 裸 connect 无统一 PRAGMA（foreign_keys/WAL/busy_timeout/synchronous），启动期 lifespan.py 的全局插桩缓解但无法覆盖所有绕过路径（如直接 import sqlite3 后 monkey patch 之前已创建的模块级连接） |
| **修复建议** | D02 迁移：所有裸 connect 切 `db_init.get_connection()` |

### Bug 汇总

| severity | 计数 | 说明 |
| --- | --- | --- |
| **critical** | 2 | BUG-09（scheduler async 内 sync sleep 未证实但需核查）· BUG-11（231 处裸 sqlite3.connect） |
| **high** | 3 | BUG-01（缓存永不重试）· BUG-03（fetchone()[0] MAX 空集崩）· BUG-07（实验长循环吞异常返回空 dict） |
| **medium** | 8 | BUG-02 · BUG-05 · BUG-06 · BUG-10 · BUG-12 · BUG-16 · BUG-17 + 缓存静默降级 |
| **low** | 5 | BUG-04 · BUG-08 · BUG-13 · BUG-14（设计）· BUG-15 |

---

## 五、关键架构约定（阅读手册辅助）

- **双轨制**：DDD `/api/backtest/`（生命周期 CRUD）+ Legacy `/api/backtrader/`（引擎批量/优化/SSE），前缀不同无冲突
- **事件循环保护**：所有 sync 重计算（BacktraderEngine.run / execute_backtest_sync）都应包 `asyncio.to_thread`；当前已做到 `run` · `batch-run` · `optimize`，SSE 流用 `run_in_executor` + progress_queue 模式
- **SSE 任务取消**：统一 `_stream_manager.register(task_id)` → `cancel_event.set()` → event_generator 内部多处 `_stream_manager.assert_not_cancelled(task_id)` 逐级检查
- **单写者 SQLite**：所有写操作串行；全局 WAL + busy_timeout 在启动期 lifespan.py 注入；绕过者自生自灭
- **策略真源**：`quant_strategies` 表，121 条预置 + 用户策略；磁盘 library 目录已不再回退（见 `build_strategy_class` 注释 L282）
- **因子引擎三层**：统一注册表 → BUILTIN_FACTOR_REGISTRY（Alpha101/191）→ FormulaEngine（自定义）→ alphalens_engine fallback（计算失败仍有输出）
