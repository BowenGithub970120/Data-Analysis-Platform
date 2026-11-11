# 量化分析模块 · 最小度量基线（V0.3）

**文档信息**

| 项 | 内容 |
| --- | --- |
| 版本 | v1.0 |
| 日期 | 2026-11-11 |
| 状态 | **口径已定义 / 采集通道已接入 / 样本不足（N/A）** |
| 依据 | `deliverables/gstack/implementation-plan-quant-analysis-2026-11-09.md:135-139`（§3.3 V0.3）、`docs/project/requirements.md:19-27,111-126` |
| 采集脚本 | `backend/scripts/measure_quant_baseline.py`（只读、可复跑） |
| 复跑命令 | `python backend/scripts/measure_quant_baseline.py` |
| 合规声明 | 本方案为产品设计参考，具体实施请结合公司合规与法务要求确认 |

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
| 当前状态 | **N/A（样本 0）**：埋点已接入，但本仓库无连续运行的用户发起流量；Counter 为进程内指标，重启清零，须由 `/metrics` 按周期抓取落盘后方可计算 |
| 解锁条件 | 部署侧按日抓取 `/metrics` 并持久化 ≥1 个完整统计周期 |

### M-02 · 查询 P95

| 项 | 内容 |
| --- | --- |
| 公式 | 查询类接口响应耗时的第 95 百分位（升序第 `ceil(0.95×N)` 个） |
| 分子 | 排序后的耗时样本序列 |
| 分母 | 统计周期内查询类请求数 N；`N < 20` 时输出 `N/A`（样本不足以估分位） |
| 采集通道 | 复用既有 `HTTP_REQUEST_LATENCY_SUMMARY`（`metrics.py:73`）+ `logging_middleware.py:332-335`，不重复注册指标 |
| 统计周期 | 滚动 5 分钟窗口 |
| 排除项 | `/health` 探针、SSE/流式端点、非 2xx 请求 |
| 目标值 | ≤500ms（查询类，`requirements.md:25`）；计算类 ≤2s |
| 当前状态 | **可测（本地探测）**：测量脚本对生产库一致副本真打 ASGI 请求，输出「本地单进程探测 P95」，该值**不等同生产流量 P95**，仅作基线锚点与回归对照；生产流量值需部署侧持续抓取 |
| 解锁条件（生产口径） | 连续 ≥1 天的 Prometheus 抓取数据 |

### M-03 · 可用率

| 项 | 内容 |
| --- | --- |
| 公式 | `(周期总分钟数 − 不可用分钟数) ÷ 周期总分钟数` |
| 分子 / 分母 | 由外部健康探针按分钟判活；不可用 = 连续 ≥2 次探针失败或 5xx |
| 采集通道 | 复用 `HTTP_REQUESTS_TOTAL` 的 `/health` 状态维度 + 部署侧探针；本期**不新增**心跳表/DDL |
| 统计周期 | 自然月 |
| 排除项 | 计划内维护窗口（须留痕） |
| 目标值 | ≥99.5%（`requirements.md:23`） |
| 当前状态 | **N/A（不可测）**：单人本地开发、无常驻部署与连续观测窗口，一次会话无法测出月度可用率 |
| 解锁条件 | 部署常驻实例 + 外部探针 ≥1 个自然月 |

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

看板由 `python backend/scripts/measure_quant_baseline.py` 生成，输出到桌面证据目录 `ART-backups-2026-11-11/v03-full-closeout/evidence/quant-baseline.json` 与 `quant-baseline-snapshot.md`（本机快照，不入库）。本文件**不写入任何运行时读数**，避免文档与机器生成值双真相源。

| 指标 | 目标 | 本期读数 | 状态 | 达标判据 |
| --- | --- | --- | --- | --- |
| M-01 回测成功率 | ≥95% | N/A（样本 0） | 🟡 口径已定义 + 采集已接入 | 有 ≥1 完整周期的日抓取数据且比值 ≥0.95 |
| M-02 查询 P95 | ≤500ms | 本地探测值见机器生成看板（单进程，逐次波动） | 🟡 仅本地锚点 | 生产流量连续抓取且 P95 ≤500ms |
| M-03 可用率 | ≥99.5% | N/A（无观测窗口） | 🟡 口径已定义 | 常驻部署 + 外部探针 ≥1 自然月且 ≥0.995 |
| M-04 北极星 | 待定 | **0**（真实计数） | 🟢 已可测量 | 口径已冻结，出现首个合规样本即自动 >0 |

> **不把 🟡 改 🟢**：`AC-11` 要求「3 项指标可填实测值」，当前仅 M-04 有合规实测值；M-01/M-03 物理上无样本，M-02 只有本地探测锚点。编造达标值会把「可信护栏」变成新的不可信来源，故 `requirements.md` 状态改为「口径已定义 / 采集已接入 / 样本不足」，而非 `🟢`。

---

## 五、埋点与数据需求

| 编号 | 埋点 | 位置 | 维度 | 上报时机 |
| --- | --- | --- | --- | --- |
| E-01 | `quant_backtest_run_total` | `metrics.py` 定义 / `backtrader_router.py::run_backtest` 调用 | `origin`, `result` | 每次 `/run` 成功 / 参数失败 / 异常失败 |
| E-02 | `http_request_latency_summary_seconds` | 既有 `logging_middleware.py` | `method`, `endpoint` | 每个请求结束（复用，V0.3 未改） |
| E-03 | `http_requests_total` | 既有 | `method`, `endpoint`, `status_code` | 每个请求结束（复用，V0.3 未改） |

**数据纪律**：埋点只增不删、指标名不复用；进程内 Counter 不落库，须由部署侧抓取；任何指标值不得手工填写。

---

## 六、风险与遗留（需求风险登记册）

| 编号 | 风险 | 类别 | 概率 | 影响 | 等级 | 应对 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| RK-V03-01 | 无连续运行流量，M-01/M-03 长期 N/A | 数据 | 5 | 3 | 15 高 | 口径先冻结 + 采集通道就位；部署常驻后自动解锁 | 已缓解，跟踪中 |
| RK-V03-02 | 本地探测 P95 被误读为生产 P95 | 数据 | 4 | 3 | 12 中 | 读数显式标注 `scope=local_probe`，看板分列 | 已缓解 |
| RK-V03-03 | `backtest_history` 无 `status/origin/user_id` 列，北极星靠 `note` 文本判定 | 技术 | 3 | 3 | 9 中 | 判定逻辑集中在测量脚本并留排除明细；新增结构化列属 DDL，挂 `ADR-057` / V0.4 评审，本期不动 | 已登记 |
| RK-V03-04 | Counter 重启清零导致跨周期统计断裂 | 技术 | 4 | 2 | 8 中 | 要求部署侧按日抓取持久化；脚本不做跨重启累加 | 已登记 |

---

## 七、需求追溯矩阵（RTM）

| 需求编号 | 来源 | 本文档章节 | 代码 / 脚本落点 | 验收 | 状态 |
| --- | --- | --- | --- | --- | --- |
| R-V03-01 | 计划书 §3.3:137 | 三、M-01~M-03 | `metrics.py` / `backtrader_router.py` / `measure_quant_baseline.py` | 复跑脚本产出结构化读数 | 已实现 |
| R-V03-02 | 计划书 §3.3:138 | 四、最小看板 | `measure_quant_baseline.py` + 本文件读数快照 | 看板含 ≥1 核心指标与达标判据 | 已实现 |
| R-V03-03 | 计划书 §3.3:139 | 三、M-04 | `measure_quant_baseline.py::measure_north_star` | 排除项可核对、合规样本真实计数 | 已实现 |
| R-V03-04 | `AC-11` | 四、状态说明 | `requirements.md` 状态列 | 🟡→🟢 仅在有实测值时发生 | **部分**（2/3 项无样本，如实保留 🟡） |
| R-V03-05 | `ADR-057` #12 | 五、数据纪律 | 埋点定义 | 零 DDL、零口径改写 | 已实现 |

---

## 八、变更记录

| 版本 | 日期 | 变更 | 依据 |
| --- | --- | --- | --- |
| v1.0 | 2026-11-11 | 首次冻结 4 项指标口径、接入 E-01 埋点、落地只读测量脚本与最小看板 | V0.3 全量收口批次 |

## 九、读数快照

（由 `python backend/scripts/measure_quant_baseline.py` 写入桌面证据目录 `quant-baseline.json` 与 `quant-baseline-snapshot.md`；本文件不手写任何指标值，读数以机器生成文件为准。）

> 本方案为产品设计参考，具体实施请结合公司合规与法务要求确认。
