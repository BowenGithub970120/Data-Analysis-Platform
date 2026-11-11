# 量化分析模块 · 最小度量基线（V0.3 / V0.4 采集闭环）

**文档信息**

| 项 | 内容 |
| --- | --- |
| 版本 | v1.1 |
| 日期 | 2026-11-11 |
| 状态 | **口径已定义 / 采集闭环已通 / 窗口不足（N/A）** |
| 依据 | `deliverables/gstack/implementation-plan-quant-analysis-2026-11-09.md:135-139`（§3.3 V0.3）、`docs/project/requirements.md:19-27,111-126` |
| 采集脚本 | `backend/scripts/measure_quant_baseline.py`（只读、可复跑，口径基线）<br>`backend/scripts/collect_quant_metrics.py`（Prometheus 抓取 → 指标读数，V0.4 新增）<br>`backend/scripts/health_probe.py`（外部分钟级健康探针，M-03 唯一合法数据源，V0.4 新增） |
| 复跑命令 | `python backend/scripts/measure_quant_baseline.py`<br>`python backend/scripts/collect_quant_metrics.py --metrics-url http://127.0.0.1:8002/metrics`<br>`python backend/scripts/health_probe.py --interval 60` |
| 合规声明 | 本方案为产品设计参考，具体实施请结合公司合规与法务要求确认 |

> **v1.1 变更要点（2026-11-11 · V0.4）**：三项指标的**采集通道已从「口径已定义」推进到「闭环已通」**—— ① M-02 的**生产流量 P95 通道存在结构性缺口已修复**（此前 `logging_middleware.py` 只记 Counter + Summary，**未记 Histogram**，`http_request_duration_seconds_bucket` 恒为空 → P95 在生产侧永远取不到分桶；现已补记 `HTTP_REQUEST_DURATION_SECONDS`，见 §五 E-02）；② M-01/M-02/M-03 统一由 `collect_quant_metrics.py` 从真实 `/metrics` 与探针日志读取，无样本一律 `N/A`；③ M-03 的唯一合法数据源 `health_probe.py` 已落地（进程外分钟级判活）。 **仍未变的纪律**：口径未放宽、达标阈值未改、**未把 🟡 改 🟢**、不把本地值伪装成生产值。

---

## 一、背景与目标

`requirements.md` 中 3 项成功标准长期标「🟡 未测量」，导致「该补功能还是补可信度」无法用数据回答（调研报告 P-3）。V0.3 的目标不是把标记改绿，而是**先把口径钉死、再把采集通道接通、最后才填实测值**。

本期范围：口径定义 + 采集通道 + 可复跑测量脚本 + 最小指标看板。本期不做：伪造实测值、放宽达标阈值、为凑指标新增 DDL。

> **口径先定义再采集**（计划书 §3.3:138）：任何指标在口径冻结前采集的数据一律不入库、不进看板。

---

## 二、名词与术语

| 术语 | 定义 |
| --- | --- |
| 用户发起 | 经 `POST /api/backtrader/run` 由前端交互发起的回测；`origin=backend in-process` 的脚本直连不计入 |
| 合规样本 | 满足「用户发起 + 执行完成 + 可在绩效/对比页按同一 `backtest_id` 复查」三条的 `backtest_history` 记录 |
| 夹具 / 种子 / mock | `user_id='test-user-123'` 的测试数据、`note` 含 `mock/fixture/sample` 的记录，一律排除 |
| 查询类接口 | `/api/performance/summary`、`/api/performance/compare`、`/api/backtrader/history`（数据查询，P95 ≤500ms） |
| 计算类接口 | `/api/backtrader/run` 等回测执行接口（P95 ≤2s，单独口径） |

---

## 三、指标口径定义（冻结）

### M-01 · 回测成功率

| 项 | 内容 |
| --- | --- |
| 公式 | `成功落库数 ÷ 发起数` |
| 分子 | `quant_backtest_run_total{origin="user", result="success"}` 在统计周期内的增量 |
| 分母 | 同上 Counter 的 `success + failure` 增量之和 |
| 采集通道 | `backend/src/shared/core/metrics.py::BACKTEST_RUN_TOTAL`（V0.3 新增），埋点位于 `backtrader_router.py::run_backtest` 的三个出口；埋点失败只写 debug 日志、不影响回测主流程 |
| 统计周期 | 自然日 00:00–24:00（本地时区） |
| 排除项 | `origin=backend_in_process` / `mock` / 压测流量；分母为 0 时输出 `N/A` 而非 100% |
| 目标值 | ≥95%（`requirements.md:24`） |
| 当前状态 | **N/A（不构成完整统计周期）**：埋点与采集通道均已闭环 —— `collect_quant_metrics.py` 能从真实 `/metrics` 读出 `quant_backtest_run_total{origin="user",result=...}` 的**首末增量**（Counter 重启清零则整段重算）。最近一次抓取的**具体数值见机器生成快照**（`quant-metrics-collected.json`），但其 `scope=process_since_start`（进程启动以来累计，**非自然日窗口**）、`status=measured_process_cumulative`，仅 1 个抓取点，**不构成完整统计周期、仅供调试，不用于判定达标**。本仓库无连续运行的用户发起流量 |
| 解锁条件 | 部署侧按日抓取 `/metrics` 并持久化 ≥1 个完整统计周期（自然日 00:00–24:00），且抓取点 ≥2 以构成首末增量 |

### M-02 · 查询 P95

| 项 | 内容 |
| --- | --- |
| 公式 | 查询类接口响应耗时的第 95 百分位（升序第 `ceil(0.95×N)` 个） |
| 分子 | 排序后的耗时样本序列 |
| 分母 | 统计周期内查询类请求数 N；`N < 20` 时输出 `N/A`（样本不足以估分位） |
| 采集通道 | `HTTP_REQUEST_DURATION_SECONDS`（`metrics.py`，Histogram）+ `logging_middleware.py`（**V0.4 已补记**：此前中间件只记 Counter + Summary，Histogram 桶恒为空 → P95 在生产侧永远取不到分桶）；`HTTP_REQUEST_LATENCY_SUMMARY` 保留为 `_count`/`_sum` 旁证。**注意**：Python `prometheus_client` 的 `Summary` **不导出 quantile 标签**（只有 `_count`/`_sum`/`_created`），故 `{quantile="0.5"}` 查询路径在本实现下不可用，P95 只能由 Histogram 桶经 `histogram_quantile` 插值得到 |
| 统计周期 | 滚动 5 分钟窗口 |
| 排除项 | `/health` 探针、SSE/流式端点、非 2xx 请求 |
| 目标值 | ≤500ms（查询类，`requirements.md:25`）；计算类 ≤2s |
| 当前状态 | **🟡 通道已通、可读出真实流量 P95，但仍不构成生产口径窗口**：`collect_quant_metrics.py` 从真实 `/metrics` 的 `http_request_duration_seconds_bucket` 读出最近一次的 P95 **具体数值见机器生成快照**（60 个查询类样本，`scope=production_traffic`，即真实业务请求流量而非合成探测；方法为 `histogram_quantile(0.95)` **桶内线性插值近似值**，取查询类端点分组估计的最大值，**与本地原始样本精确分位不是同一口径、不可混用**）。样本量已 ≥20 的下限门槛，但**窗口仍为单次抓取**，不满足「连续 ≥1 天」的生产口径要求，故**不判达标** |
| 解锁条件（生产口径） | 连续 ≥1 天的 Prometheus 抓取数据（`collect_quant_metrics.py` 定时落盘 `quant-metrics-history.jsonl`，按滚动 5 分钟窗口聚合） |

### M-03 · 可用率

| 项 | 内容 |
| --- | --- |
| 公式 | `(周期总分钟数 − 不可用分钟数) ÷ 周期总分钟数` |
| 分子 / 分母 | 由外部健康探针按分钟判活；不可用 = 连续 ≥2 次探针失败或 5xx |
| 采集通道 | **外部进程**分钟级健康探针 `backend/scripts/health_probe.py`（V0.4 新增，**M-03 的唯一合法数据源**）：按分钟请求健康端点，2xx 且响应体含 `ok` 记为可用分钟，追加写 `health-probe-log.jsonl`。进程重启 / 中断如实体现为分钟缺口，**不补齐、不美化**。`HTTP_REQUESTS_TOTAL` 的 `/health` 状态维度仅作旁证 |
| 统计周期 | 自然月 |
| 排除项 | 计划内维护窗口（须留痕） |
| 目标值 | ≥99.5%（`requirements.md:23`） |
| 当前状态 | **N/A（窗口不足）**：采集通道已闭环，探针实测可用（最近一次判活 2xx，延迟读数见机器生成快照），但窗口仅覆盖 **1 分钟**，远未达到自然月所需 **43200 分钟** → `scope=insufficient_window`。**无探针日志时输出 `no_probe_log`，不伪造可用率**；探针缺失期间的 5xx 由 `HTTP_REQUESTS_TOTAL` 代理，但该代理**明确不参与达标判定** |
| 解锁条件 | 部署常驻实例 + 外部探针持续运行 ≥1 个自然月（43200 分钟连续窗口） |

### M-04 · 北极星：可复现的端到端研究闭环数

| 项 | 内容 |
| --- | --- |
| 公式 | 统计周期内 `backtest_history` 中「用户发起 + 状态 completed + 可按同一 ID 在绩效/对比页复查」的记录数 |
| 分母 | 不适用（计数型指标） |
| 数据源 | `data/app/unified.db::backtest_history`（唯一事实源，ADR-034/052） |
| 判定方式 | ① `note` 中 `origin=backend in-process` / `mock` / `fixture` 排除；② 对剩余记录真打 `/summary` 与 `/compare`，两者均返回同一 ID 才算「可复查」 |
| 统计周期 | 自然周 |
| 排除项 | 夹具、种子、mock、后端进程内脚本直连记录 |
| 目标值 | 计划书未设阈值（建议稿，待 owner 确认后固化） |
| 当前状态 | **0（真实实测值）**：`backtest_history` 共 1 行，`note` 显式标注 `origin=backend in-process ... exclude from V0.3 user-initiated metric`，按口径排除后合规样本 0。`0` 是排除后的真实计数，**不是失败值也不是占位** |
| 解锁条件 | 出现第一条由前端用户发起并成功落库的回测 |

---

## 四、最小指标看板（每版本 1 个核心指标）

看板由 `python backend/scripts/measure_quant_baseline.py`（口径基线）与 `python backend/scripts/collect_quant_metrics.py`（Prometheus 抓取读数）生成，输出到桌面证据目录 `ART-backups-2026-11-11/v03-full-closeout/evidence/quant-baseline.json` 与 `ART-backups-2026-11-11/v04-six-fixes/evidence/quant-metrics-collected.json` + `quant-metrics-collected-snapshot.md`（本机快照，不入库）。本文件**不写入任何运行时读数**，避免文档与机器生成值双真相源。

| 指标 | 目标 | 本期读数 | 状态 | 达标判据 |
| --- | --- | --- | --- | --- |
| M-01 回测成功率 | ≥95% | N/A（不构成完整统计周期；进程累计读数见机器生成快照） | 🟡 采集闭环已通，口径待完整周期 | 有 ≥1 完整周期的日抓取数据且比值 ≥0.95 |
| M-02 查询 P95 | ≤500ms | 可从真实 `/metrics` 读出流量 P95（桶插值近似；单次抓取窗口，数值见机器生成快照） | 🟡 生产流量通道已打通，窗口不足 | 生产流量连续抓取 ≥1 天且 P95 ≤500ms |
| M-03 可用率 | ≥99.5% | N/A（`insufficient_window`，探针窗口 1 分钟） | 🟡 采集闭环已通，窗口不足 | 常驻部署 + 外部探针 ≥1 自然月且 ≥0.995 |
| M-04 北极星 | 待定 | **0**（真实计数） | 🟢 已可测量 | 口径已冻结，出现首个合规样本即自动 >0 |

> **不把 🟡 改 🟢**：`AC-11` 要求「3 项指标可填实测值」，当前仅 M-04 有合规实测值。M-01/M-02/M-03 虽已能产出读数，但**读数 ≠ 达标证据**：M-01 缺完整统计周期、M-02 缺连续 1 天窗口、M-03 缺 43200 分钟月度窗口。编造达标值会把「可信护栏」变成新的不可信来源，故 `requirements.md` 状态保持「口径已定义 / 采集闭环已通 / 窗口不足」，而非 `🟢`。

---

## 五、埋点与数据需求

| 编号 | 埋点 | 位置 | 维度 | 上报时机 |
| --- | --- | --- | --- | --- |
| E-01 | `quant_backtest_run_total` | `metrics.py` 定义 / `backtrader_router.py::run_backtest` 调用 | `origin`, `result` | 每次 `/run` 成功 / 参数失败 / 异常失败 |
| E-02 | `http_request_duration_seconds`（**Histogram**） | `metrics.py` 定义 / `logging_middleware.py` 调用（**V0.4 补记**） | `method`, `endpoint` | 每个请求结束（`response_time/1000` 秒） |
| E-03 | `http_request_latency_summary_seconds` | 既有 `logging_middleware.py` | `method`, `endpoint` | 每个请求结束（复用，V0.3 未改；**不导出 quantile 标签**，仅 `_count`/`_sum`） |
| E-04 | `http_requests_total` | 既有 | `method`, `endpoint`, `status_code` | 每个请求结束（复用） |

> **E-02 为何必须存在**：P95 是分位数，而 Python `prometheus_client` 的 `Summary` **不导出 quantile 标签**（只有 `_count` / `_sum` / `_created`），因此 `metrics_router.py` 文档中宣称的 `{quantile="0.5"}` 查询路径在本实现下**不可用**。此前 `logging_middleware.py` 只记 Counter + Summary，**未记 Histogram** → `http_request_duration_seconds_bucket` 恒为空 → M-02 在生产侧永远取不到分桶。V0.4 已补记，桶内线性插值可给出近似 P95。

**数据纪律**：埋点只增不删、指标名不复用；进程内 Counter 不落库，须由部署侧抓取；任何指标值不得手工填写；**桶插值近似值与本地原始样本精确分位不是同一口径，不可混用**。

---

## 六、风险与遗留（需求风险登记册）

| 编号 | 风险 | 类别 | 概率 | 影响 | 等级 | 应对 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| RK-V03-01 | 无连续运行流量，M-01/M-03 长期 N/A | 数据 | 5 | 3 | 15 高 | 口径先冻结 + 采集通道就位；部署常驻后自动解锁 | 已缓解，跟踪中 |
| RK-V03-02 | 本地探测 P95 被误读为生产 P95 | 数据 | 4 | 3 | 12 中 | 读数显式标注 `scope=local_probe`，看板分列 | 已缓解 |
| RK-V03-03 | `backtest_history` 无 `status/origin/user_id` 列，北极星靠 `note` 文本判定 | 技术 | 3 | 3 | 9 中 | 判定逻辑集中在测量脚本并留排除明细；新增结构化列属 DDL，挂 `ADR-057` / V0.4 评审，本期不动 | 已登记 |
| RK-V03-04 | Counter 重启清零导致跨周期统计断裂 | 技术 | 4 | 2 | 8 中 | 要求部署侧按日抓取持久化；脚本不做跨重启累加 | 已登记 |
| **RK-V04-05** | **桶插值近似 P95 被当作精确分位**（Histogram 分桶 + 桶内线性插值，与原始样本精确分位不同口径） | 数据 | 4 | 2 | 8 中 | 采集器输出显式标注 `method=histogram_quantile(0.95) bucket interpolation` 与 `note`；看板与快照并列展示；`AC-11` 判达标只认连续窗口读数 | 已登记 |
| **RK-V04-06** | **`Summary` 无 quantile 标签导致 P95 查询路径静默失效**（文档曾宣称 `{quantile="0.5"}` 可查） | 技术 | 3 | 3 | 9 中 | 已补记 Histogram（E-02）；采集器双路（优先 `summary_quantile_label`，主路径走 Histogram 桶插值），并以 `--self-test` 用独立 `CollectorRegistry` 构造合成 exposition 自测 | 已缓解 |
| **RK-V04-07** | **探针窗口不足被误读为可用率达标** | 数据 | 3 | 3 | 9 中 | 窗口不足一律输出 `N/A` + `scope=insufficient_window` + `unlock_condition`；无探针日志输出 `no_probe_log`；5xx 代理**明确不参与达标判定** | 已缓解 |

---

## 七、需求追溯矩阵（RTM）

| 需求编号 | 来源 | 本文档章节 | 代码 / 脚本落点 | 验收 | 状态 |
| --- | --- | --- | --- | --- | --- |
| R-V03-01 | 计划书 §3.3:137 | 三、M-01~M-03 | `metrics.py` / `backtrader_router.py` / `measure_quant_baseline.py` | 复跑脚本产出结构化读数 | 已实现 |
| R-V03-02 | 计划书 §3.3:138 | 四、最小看板 | `measure_quant_baseline.py` + 本文件读数快照 | 看板含 ≥1 核心指标与达标判据 | 已实现 |
| R-V03-03 | 计划书 §3.3:139 | 三、M-04 | `measure_quant_baseline.py::measure_north_star` | 排除项可核对、合规样本真实计数 | 已实现 |
| R-V03-04 | `AC-11` | 四、状态说明 | `requirements.md` 状态列 | 🟡→🟢 仅在有实测值时发生 | **部分**（M-01/M-02/M-03 均已产出读数但窗口不足，如实保留 🟡） |
| R-V03-05 | `ADR-057` #12 | 五、数据纪律 | 埋点定义 | 零 DDL、零口径改写 | 已实现 |
| **R-V04-01** | V0.4 · R3 缺口 | 三、M-02 / 五、E-02 | `logging_middleware.py`（补记 Histogram） | `http_request_duration_seconds_bucket` 非空；采集器读出流量 P95 | 已实现 |
| **R-V04-02** | V0.4 · R2 缺口 | 三、M-01/M-02/M-03 | `collect_quant_metrics.py` / `health_probe.py` | 无样本/窗口不足一律 `N/A` + `reason` + `unlock_condition`；`--self-test` 自测通过 | 已实现 |

---

## 八、变更记录

| 版本 | 日期 | 变更 | 依据 |
| --- | --- | --- | --- |
| v1.0 | 2026-11-11 | 首次冻结 4 项指标口径、接入 E-01 埋点、落地只读测量脚本与最小看板 | V0.3 全量收口批次 |
| v1.1 | 2026-11-11 | **采集闭环打通**：① 修复 M-02 生产侧 Histogram 断层（中间件补记 `HTTP_REQUEST_DURATION_SECONDS`），此前 `http_request_duration_seconds_bucket` 恒为空导致 P95 永远取不到分桶；② 新增 `collect_quant_metrics.py`（Prometheus 抓取 → 三指标读数，无样本一律 `N/A` + `reason` + `unlock_condition`，含 `--self-test`）；③ 新增 `health_probe.py`（外部分钟级判活，M-03 唯一合法数据源）；④ 看板状态由「采集已接入」改为「采集闭环已通 / 窗口不足」，**仍不把 🟡 改 🟢**，阈值与口径零放宽 | V0.4 · R2 / R3 |

## 九、读数快照

（由 `python backend/scripts/measure_quant_baseline.py` 与 `python backend/scripts/collect_quant_metrics.py` 写入桌面证据目录 `quant-baseline.json`、`quant-metrics-collected.json` / `quant-metrics-collected-snapshot.md` / `quant-metrics-history.jsonl`；本文件不手写任何指标值，读数以机器生成文件为准。）

> 本方案为产品设计参考，具体实施请结合公司合规与法务要求确认。
