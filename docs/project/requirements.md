# 需求文档（REQUIREMENTS）

**版本**：3.0.1  
**最后更新**：2026-11-11（V0.3 最小度量口径冻结）  
**状态**：生效中

---

## 一、项目概述

### 1.1 项目名称

数据分析平台（Data Analysis Platform）

### 1.2 项目定位

面向牛肉产业链的量化分析 + 行业数据一站式平台，覆盖市场数据采集、因子分析、策略回测、实盘交易、风险监控全链路。

### 1.3 项目成功标准

| # | 成功标准 | 量化指标 | 当前状态 |
| --- | --- | --- | --- |
| 1 | 核心业务零停机 | 可用率 ≥99.5% | 🟡 口径已定义 / **采集闭环已通**（外部分钟级探针 `health_probe.py` 落地）；窗口不足（自然月需 43200 分钟），`N/A` + `scope=insufficient_window` |
| 2 | 回测执行稳定 | 回测成功率 ≥95% | 🟡 口径已定义 / **采集闭环已通**（`collect_quant_metrics.py` 可从真实 `/metrics` 读 Counter 首末增量）；仅进程累计口径、不构成完整自然日周期，`N/A` |
| 3 | API 响应达标 | P95 ≤500ms（数据查询类） | 🟡 口径已定义 / **生产流量 P95 通道已打通**（V0.4 补记 Histogram，`http_request_duration_seconds_bucket` 非空，采集器可读真实流量 P95，方法为桶内插值近似）；但窗口为单次抓取、未达「连续 ≥1 天」，**不判达标**，数值以机器看板为准 |
| 4 | 安全零事故 | 无敏感数据泄露 | 🟢 已加固 |
| 5 | 代码可维护 | 技术债 <10 条 P0+P1 | 🟢 4条P0+P1遗留 |

> **V0.3 度量说明（2026-11-11）**：口径冻结见 `docs/project/quant-metrics-baseline.md`（v1.1），采集脚本 `backend/scripts/measure_quant_baseline.py`（只读、可复跑），机器看板由脚本生成（不手写指标值）。第 1~3 项**保留 🟡、不改为 🟢**：M-01 回测成功率与 M-03 月度可用率在单人本地开发环境物理上无合规样本，M-02 仅有本地探测锚点，编造达标值会制造新的不可信来源。解锁条件与责任方见口径文档 §三 / §四。北极星 M-04「可复现的端到端研究闭环数」当前真实读数 `0`（`backtest_history` 唯一 1 行按 `origin=backend in-process` 口径排除）。

> **V0.4 度量说明（2026-11-11，采集闭环批次）**：三项的**采集通道已从「口径已定义」推进到「闭环已通」**——① **M-02 的生产侧 Histogram 断层已修复**（此前中间件只记 Counter + Summary，`http_request_duration_seconds_bucket` 恒为空 → P95 在生产侧永远取不到分桶；`logging_middleware.py` 已补记 `HTTP_REQUEST_DURATION_SECONDS`；另 Python `prometheus_client` 的 `Summary` 不导出 quantile 标签，`{quantile="0.5"}` 查询路径在本实现下不可用，P95 只能由桶插值得到）；② 新增 `backend/scripts/collect_quant_metrics.py`（Prometheus 抓取 → 三指标读数，无样本 / 窗口不足一律 `N/A` + `reason` + `unlock_condition`，含 `--self-test` 合成自测）；③ 新增 `backend/scripts/health_probe.py`（进程外分钟级判活，M-03 唯一合法数据源，进程重启如实体现为分钟缺口、不补齐）。**阈值与口径零放宽，仍不把 🟡 改 🟢**：读数 ≠ 达标证据（M-01 缺完整自然日周期、M-02 缺连续 1 天窗口、M-03 缺 43200 分钟月度窗口）。

### 1.4 目标用户

| 用户角色   | 核心需求                           | 使用频率     |
| ---------- | ---------------------------------- | ------------ |
| 量化研究员 | 因子挖掘、策略回测、实盘交易       | 高频（每日） |
| 行业分析师 | 牛肉市场数据、进出口分析、行情洞察 | 中频（每周） |
| 系统管理员 | 用户管理、权限配置、系统监控       | 低频（按需） |

---

## 二、核心功能清单

### 模块 A：市场数据（Market Data）

| ID    | 功能                | 优先级 | 验收标准                             | 状态      |
| ----- | ------------------- | ------ | ------------------------------------ | --------- |
| MD-01 | 牛肉价格实时行情    | P0     | 展示最新价格 + 涨跌幅，延迟 ≤30s     | ✅ 已上线 |
| MD-02 | 历史价格查询        | P0     | 支持自定义时间范围，返回 ≤3s         | ✅ 已上线 |
| MD-03 | 进出口数据管理      | P0     | 月度数据导入 + 长宽表转换 + 字典过滤 | ✅ 已上线 |
| MD-04 | 期货行情展示        | P1     | 展示期货合约价格 + K线图             | ✅ 已上线 |
| MD-05 | 行情洞察（Insight） | P1     | 11 个模型自动预测 + 可视化           | ✅ 已上线 |
| MD-06 | Sktime 时序预测     | P1     | 14 个模型 + 批量对比 + 结果导出      | ✅ 已上线 |
| MD-07 | 牛肉行业文章管理    | P1     | 爬虫采集 + 翻译 + 分类 + 过滤        | ✅ 已上线 |

### 模块 B：量化分析（QuantDinger）

| ID    | 功能             | 优先级 | 验收标准                                 | 状态      |
| ----- | ---------------- | ------ | ---------------------------------------- | --------- |
| QT-01 | 因子引擎         | P0     | 86 算子 + 公式引擎 + AST 沙箱 + 批量计算 | ✅ 已上线 |
| QT-02 | 策略回测         | P0     | Backtrader 引擎 + 参数优化 + 结果可视化  | ✅ 已上线 |
| QT-03 | 工作流编排       | P0     | 可视化 DAG + 节点注册 + SSE 进度 + 终止  | ✅ 已上线 |
| QT-04 | AI 实验 Pipeline | P0     | 流式执行 + 模型选择 + 结果对比           | ✅ 已上线 |
| QT-05 | 交易所对接       | P1     | Fernet 加密密钥 + 模拟盘 + 实盘切换      | ✅ 已上线 |
| QT-06 | 评分/风控/制度   | P2     | 评分卡 + 风控规则 + 市场制度识别         | ✅ 已上线 |
| QT-07 | 通知推送         | P2     | 交易信号 + 异常告警推送                  | ✅ 已上线 |

### 模块 C：业务分析（Business Analysis）

| ID    | 功能     | 优先级 | 验收标准                       | 状态      |
| ----- | -------- | ------ | ------------------------------ | --------- |
| BA-01 | 盈亏分析 | P1     | 盈亏平衡点计算 + 可视化        | ✅ 已上线 |
| BA-02 | 客户分析 | P1     | 客户画像 + 业务分析 + 风险管理 | ✅ 已上线 |
| BA-03 | 库存分析 | P2     | 库存结构 + 仓位 + 规模分析     | ✅ 已上线 |

### 模块 D：产业数据（Industry Data）

| ID | 功能 | 优先级 | 验收标准 | 状态 |
| --- | --- | --- | --- | --- |
| ID-01 | Cattle Global Dashboard | P0 | 多国 Dashboard（Brazil/Argentina/Australia/USA/Global/Climate/Pasture），40+ 数据源采集 | ✅ 已上线 |
| ID-02 | Shipping Freight | P1 | 海运运价指数（CICFI/XSI-C/FBX 三种指数） | ✅ 已上线 |
| ID-03 | AgriData EU | P2 | 欧盟农业数据采集与分析 | ✅ 已上线 |
| ID-04 | Futures Discount | P1 | 期货贴水分析 | ✅ 已上线 |
| ID-05 | Macro Analysis | P2 | 宏观分析 | ✅ 已上线 |

### 模块 E：AI 集成（AI Integration）

| ID    | 功能            | 优先级 | 验收标准                          | 状态      |
| ----- | --------------- | ------ | --------------------------------- | --------- |
| AI-01 | Ollama 本地 LLM | P1     | 本地大模型集成与推理              | ✅ 已上线 |
| AI-02 | LLM Settings    | P1     | LLM 配置管理（模型选择/参数调优） | ✅ 已上线 |

### 模块 F：通用仪表盘（Dashboard）

| ID    | 功能       | 优先级 | 验收标准                 | 状态      |
| ----- | ---------- | ------ | ------------------------ | --------- |
| DB-01 | 通用仪表盘 | P1     | 可配置仪表盘，数据可视化 | ✅ 已上线 |

### 模块 G：系统管理（System）

| ID | 功能 | 优先级 | 验收标准 | 状态 |
| --- | --- | --- | --- | --- |
| SY-01 | 用户认证 | P0 | Supabase Auth + JWT + 角色权限 | ✅ 已上线 |
| SY-02 | IAM 权限管理 | P0 | 字段级权限 + RBAC + IP 白名单 | ✅ 已上线 |
| SY-03 | API Gateway | P0 | JWT 验证 + 限流 + IAM 网关 | ✅ 已上线 |
| SY-04 | 数据中心 | P1 | 字典管理 + SQL 控制台 + 附件管理 | ✅ 已上线 |
| SY-05 | 系统监控 | P1 | Prometheus metrics + 健康检查 + 缓存管理 | ✅ 已上线 |
| SY-06 | 代码生成器 | P2 | 一键生成 CRUD 页面 + API + Store | ✅ 已上线 |
| SY-07 | 爬虫调度 | P1 | 数据爬虫调度 + Playwright 浏览器自动化 | ✅ 已上线 |
| SY-08 | Cattle Global | P1 | 多国 Dashboard（Brazil/Argentina/Australia/USA/Global/Climate/Pasture），40+ 数据源采集 | ✅ 已上线 |

---

## 三、非功能性需求（NFR）

| 类别         | 需求         | 量化标准                                | 当前状态    |
| ------------ | ------------ | --------------------------------------- | ----------- |
| **性能**     | API 响应时间 | P95 ≤500ms（查询类），P95 ≤2s（计算类） | 🟡 未基线化 |
| **性能**     | 前端首屏加载 | LCP ≤2.5s，FID ≤100ms                   | 🟡 未测量   |
| **性能**     | 并发支持     | 50 并发用户无降级                       | 🟡 未测试   |
| **可用性**   | 系统可用率   | ≥99.5%（月度）                          | 🟡 未测量   |
| **可用性**   | 故障恢复     | RTO ≤30min，RPO ≤1h                     | 🟡 未验证   |
| **安全**     | 数据加密     | 传输 HTTPS + 存储 Fernet                | ✅ 已实现   |
| **安全**     | 认证授权     | 全量路由认证 + 字段级权限               | ✅ 已实现   |
| **安全**     | 安全扫描     | CI Bandit + 定期审查                    | ✅ 已实现   |
| **兼容性**   | 浏览器支持   | Chrome/Edge 最新 2 版                   | ✅ 已实现   |
| **兼容性**   | 响应式       | ≥960px 完整可用                         | ✅ 已实现   |
| **可维护性** | 测试覆盖率   | Services 层 ≥80%                        | 🟡 ~78.7%   |
| **可维护性** | 代码规范     | 0 lint 错误                             | ✅ 已实现   |

---

## 四、需求优先级矩阵

### MoSCoW 分级

| 级别            | 含义                       | 功能数 | 占比 |
| --------------- | -------------------------- | ------ | ---- |
| **Must Have**   | 核心业务，缺失则产品不可用 | 8      | 27%  |
| **Should Have** | 重要功能，显著影响体验     | 12     | 40%  |
| **Could Have**  | 锦上添花，有则加分         | 8      | 27%  |
| **Won't Have**  | 本版本不做                 | 2      | 6%   |

### Must Have 清单（P0，v1.0 交付基线）

1. MD-01/02/03 市场数据核心三件套
2. QT-01/02/03/04 量化分析四件套
3. SY-01/02/03 认证权限三件套

### Won't Have（v1.0 不做，v1.1+ 考虑）

1. 移动端原生 App
2. 多语言国际化（i18n）

---

## 五、需求变更流程

### 轻量级变更管理（适合单人/小团队）

```
1. 提出变更 → 在 docs/PROJECT_BOARD.md 的 "Change Requests" 区域登记
2. 影响评估 → 自评：影响范围 + 工作量 + 优先级变化
3. 决策 → P0 立即执行 / P1 排入当前迭代 / P2 排入下迭代
4. 实施 → 代码变更 + 测试 + 文档更新
5. 关闭 → 在 PROJECT_BOARD.md 标记完成 + commit body 关联 CR#xxx
```

### 变更记录模板

| CR#    | 日期       | 描述 | 影响 | 优先级 | 状态 |
| ------ | ---------- | ---- | ---- | ------ | ---- |
| CR-001 | YYYY-MM-DD | ...  | ...  | P1     | Open |

---

## 六、需求追溯

### 需求→代码映射（核心模块）

| 需求 ID | 后端路由 | 前端页面 | Service 层 |
| --- | --- | --- | --- |
| MD-01~03 | backend/routers/market/ | market-analysis/ | market_data_service |
| MD-05 | backend/routers/market/market_insight_router.py | market-analysis/insight | - |
| MD-06 | backend/routers/sktime/ | market-analysis/ | market_sktime_service |
| MD-07 | backend/routers/beef/articles.py | article/ | beef_service |
| QT-01 | backend/routers/quant/factor_router.py | quant-analysis/factor | factor_service |
| QT-02 | backend/routers/quant/backtrader_router.py | quant-analysis/backtest-hub | backtest_execution |
| QT-03 | backend/routers/quant/workflow_router.py | quant-analysis/experiment | workflow_service |
| QT-04 | backend/routers/quant/experiment_router.py | quant-analysis/experiment | experiment_service |
| QT-05 | backend/routers/quant/exchange_router.py | quant-analysis/gateway | exchange_service |
| SY-01~03 | backend/routers/gateway/ | auth/ + system/ | auth (Supabase) |
| SY-07 | backend/src/apps/crawler/ | system/crawler | crawler_service |
| SY-08 | backend/src/apps/crawler/cattle_global/ | cattle-global/ | cattle_global_service |
| ID-01 | backend/src/apps/crawler/cattle_global/ | cattle-global/dashboard | cattle_global_service |
| ID-02 | backend/routers/shipping_freight/ | shipping-freight/ | shipping_freight_service |
| ID-03 | backend/src/apps/agri_data_eu/ | agri-data-eu/ | agri_data_eu_service |
| ID-04 | backend/src/apps/futures_discount/ | futures-discount/ | futures_discount_service |
| ID-05 | backend/src/apps/macro_analysis/ | macro-analysis/ | macro_analysis_service |
| AI-01 | backend/src/apps/ollama/ | ai/ollama | ollama_service |
| AI-02 | backend/src/apps/llm_settings/ | ai/llm-settings | llm_settings_service |
| DB-01 | backend/src/apps/dashboard/ | dashboard/ | dashboard_service |

### 需求→Commit 追溯约定

- commit body 中使用 `[QT-01]`、`[MD-03]` 等标记关联需求
- 示例：`feat(quant): add AST sandbox validation [QT-01]`

---

> 本文档随项目迭代持续更新，重大变更需在 PROJECT_BOARD.md 的 CR 区域登记。
