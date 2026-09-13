# ART 数据分析平台（Data-analysis）- 行业调研报告

> 本文档为《AICoding 架构设计》核心产物之一，定位为**行业调研报告**。上游输入：主理人转交的用户诉求（Data-analysis 项目五份架构文档的调研证据基线）+ `material_digest.md`（28 份资料 D1~D28 + 11 组冲突 X1~X11）。下游输出：驱动 `business-architect`（业务架构师）的行业调研判断，最终落入《高层架构设计》的 §3 行业调研章节。

> **工具说明**：由 `research-analyst`（研究分析师 - 查有据）产出，经 G2 自动校验与人工审核通过后方可进入下游消费。 **结构纪律**：全文按「事实 → 对比 → 建议 → 风险」四段式组织，严禁四段之间倒序或跳段。

---

## 0. 元信息：修订记录

```yaml
标题: ART 数据分析平台（Data-analysis）- 行业调研报告 v0.1
版本: v0.1
状态: Draft # Draft | Reviewing | Approved | Deprecated
创建日期: 2026-09-11
最后更新: 2026-09-11
调研人: research-analyst（查有据）
审核人:
  - team-lead（主理人）

关联文档:
  上游输入:
    - 用户诉求: 由主理人注入（五份架构文档的调研证据基线）
    - 事实基线: .workbuddy/output/material_digest.md（D1~D28 + X1~X11）
  下游产出:
    - 高层架构设计 §3 行业调研: 将由 business-architect 整合到此章节
```

| 版本 | 日期 | 作者 | 变更内容 | 评审状态 |
| --- | --- | --- | --- | --- |
| v0.1 | 2026-09-11 | research-analyst（查有据） | 初稿：四方向行业标杆盘点、加权对比、取舍建议、风险与来源 | Draft |

---

## 1. 调研问题收敛

> 调研启动前，先围绕用户诉求收拢为明确的调研问题集合，确保调研不偏离当前项目背景。

### 1.1 原始调研种子

> 从用户诉求中提取需要调研验证的论题，逐条给出调研优先级。种子来源为用户诉求中明确指定的 4 类关键决策，并锚定 `material_digest.md` 中的现状事实。

| 编号 | 待验证论题 | 来源（用户诉求要点） | 调研优先级 | 备注 |
| --- | --- | --- | --- | --- |
| S1 | 后端「模块化单体 + DDD 分层」相比「微服务化」的行业取舍基准与演进路径；strangler-fig 收敛的标杆实践与常见失败点 | 用户诉求方向 1（锚定 D26/D27 现状：Legacy 8 子包 814 端点 + DDD 18 域 4810 端点双轨） | 高 | 现状已由 ADR-028 定性为「模块化单体 + strangler-fig 收敛」，需外部证据校验 |
| S2 | 多国农产品/畜牧业数据源接入（USDA FAS PSD、StatCan、SIAP、Eurostat/Agridata、yfinance）在限流/合规/代理/断点续采方面的行业方案对比 | 用户诉求方向 2（锚定 D11/D13/D14/D18 采集链事实） | 高 | 项目已有 BaseCollector + adapter/collector + checkpoint，需对比编排框架与 SaaS 数据集成 |
| S3 | Vue 3 巨石组件拆分与 Web 性能优化（FCP/LCP/INP 基线）的业界范式 | 用户诉求方向 3（锚定 D15 性能方案、D8/D9 PRD 组件拆分原则） | 中 | D15 目标已定义但当前值大量 TODO，需外部量化基线对齐 |
| S4 | 后端事件总线（进程内 vs 消息代理）落地与可观测（指标/追踪/告警）的取舍标准 | 用户诉求方向 4（锚定 ADR-025/026 core/events 单一真相源） | 中 | 现状已选「进程内优先 + rabbitmq 逃生舱」，需校验该取舍与行业一致度 |

### 1.2 调研问题收敛

> 将 §1.1 的种子收敛为 4 个可执行的调研问题。每条问题明确调研对象、调研目标和产出预期。

| 编号 | 调研问题 | 调研对象 | 调研目标 | 预期产出 | 关联种子 |
| --- | --- | --- | --- | --- | --- |
| Q1 | 模块化单体 + DDD 分层相比微服务化，在团队规模/端点规模/演进路径上的行业取舍基准是什么？strangler-fig 迁移的标杆实践与关键失败点有哪些？ | Shopify（模块化单体范式）、AWS Prescriptive Guidance + Martin Fowler（strangler-fig 范式）、Netflix/AWS（微服务范式） | 校验项目「模块化单体 + 双轨 strangler-fig 收敛」是否符合行业最佳实践，识别行业已知风险 | 方案对比矩阵 + 演进路径参考 | S1 |
| Q2 | 多国数据源接入在限流/重试/断点续采/合规上的行业主流方案（自研轻量采集框架 vs 开源编排器 vs SaaS 数据集成）如何取舍？ | Apache Airflow、Prefect、Dagster（开源编排器）、Airbyte/Fivetran（SaaS 集成） | 判定项目 BaseCollector 自研路线的行业合理性，提取可借鉴的限流/重试/背压机制 | 方案对比矩阵 + 采集加固建议 | S2 |
| Q3 | Vue 3 巨石组件拆分与 Web 性能优化的业界范式及可量化基线（FCP/LCP/INP 阈值）是什么？ | Google Core Web Vitals、Vue 3 + Vite 官方工程化范式 | 对齐项目 D15 性能目标（FCP/LCP/INP）与行业基线，提取组件拆分+代码分割范式 | 性能基线表 + 前端范式参考 | S3 |
| Q4 | 后端事件驱动（进程内事件总线 vs 消息代理）与可观测（指标/追踪/告警）的行业取舍标准是什么？ | OpenTelemetry + Prometheus + Grafana（CNCF 开源栈）、Datadog（SaaS 可观测）、进程内事件总线/outbox 模式实践 | 校验项目「core/events 进程内优先 + Prometheus」取舍，识别可观测能力缺口 | 方案对比矩阵 + 可观测缺口清单 | S4 |

---

## 2. 事实：标杆系统盘点和方案详述

> **四段式「事实」段**。只陈列调研发现的事实，不做引申建议或边界裁决。

### 2.1 行业标杆清单

> 完整盘点调研覆盖的所有标杆系统，给出标签化画像。标杆覆盖 4 类决策，含 2 家头部 SaaS + 4 家开源/标准代表。

| 编号 | 标杆系统 | 厂商 / 社区 | 部署形态 | 场景覆盖 | 技术亮点 | 商业模式 | 调研来源 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B1 | Shopify（模块化单体） | Shopify | SaaS | 电商全链路 + 大规模 Rails 单体 | Packwerk 静态分析强制模块边界 + 依赖/隐私双向门禁 | 订阅制（SaaS 平台） | shopify.engineering/enforcing-modularity-rails-apps-packwerk |
| B2 | Apache Airflow | Apache（Airbnb 2014 起源） | 私有化 / 自托管 | 批处理 ETL 编排、调度、重试 | DAG 任务编排 + 80+ Provider + Pool 背压 + deferrable 算子 | 开源（Apache 2.0） | airflow.apache.org |
| B3 | Prefect / Dagster | Prefect Technologies / Dagster Labs | 私有化 / SaaS | 现代数据编排、动态工作流、数据资产 | @flow/@task Python 原生、缓存/重试内建（Prefect）；资产血缘 + 分区回填（Dagster） | 开源 + 云订阅 | github.com/PrefectHQ/prefect |
| B4 | Prometheus + OpenTelemetry + Grafana | CNCF 社区 | 私有化 / 自托管 | 指标/日志/追踪三类信号采集与可视化 | OTel 厂商中立采集层 + LGTM（Loki/Grafana/Tempo/Mimir）开源栈 | 开源（CNCF） | opentelemetry.io |
| B5 | Datadog | Datadog | SaaS | 一体化 APM/日志/指标/RUM | 统一平台 + Watchdog 异常检测 + 700+ 集成 | 订阅制（按主机/用量计费） | datadoghq.com |
| B6 | Google Core Web Vitals + Vue 3 工程化 | Google + Vue 社区 | 标准 / 开源 | Web 性能基线 + SPA 组件化/代码分割 | LCP/INP/CLS 阈值 + Vue 路由级代码分割/虚拟滚动范式 | 开源标准 | web.dev/vitals |

**硬指标核验**：标杆 ≥ 3 家（实列 6 家）✅；头部 SaaS 代表 ≥ 1 家（B1 Shopify、B5 Datadog 共 2 家）✅；开源/自研代表 ≥ 1 家（B2/B3/B4/B6 共 4 家）✅。

### 2.2 标杆方案详述

> 每家标杆逐一展开；每段区分「已核实的事实」与「推断/假设」。置信度标注：已核实 / 推断 / 综合归纳。

#### 2.2.1 B1 - Shopify（模块化单体）

| 维度 | 内容 | 置信度 |
| --- | --- | --- |
| 产品定位 | 全球头部电商 SaaS 平台，核心交易系统以 Ruby on Rails 巨型单体承载 | 已核实 |
| 目标用户 | 全球商户 + Shopify 内部跨域开发团队 | 已核实 |
| 核心能力 | 订单/结算/库存等跨域业务在单一代码库内以模块化方式共存，无进程隔离 | 已核实 |
| 架构特点 | 模块化单体：Packwerk 开源静态分析工具在 CI 期强制「包（package）」间依赖方向与隐私边界；先组件化（2017）再边界强制（2020） | 已核实 |
| 部署形态 | SaaS（单一代码库 + 容器化部署） | 已核实 |
| 集成方式 | 内部通过 package 的 public API 交互；对外 REST/GraphQL | 综合归纳 |
| 定价模式 | 订阅制 SaaS | 已核实 |
| 优势 | 边界可在 CI 强制、无分布式运维成本、单进程内低延迟调用；核心单体约 2.8M 行 Ruby 代码、2024 黑五处理 1730 亿请求、峰值 2.84 亿请求/分钟仍稳定 | 综合归纳（代码规模/流量数字来自二手来源，标注为综合归纳） |
| 局限 | Packwerk 仅 CI 期静态检查、不改变运行时加载；包划分与依赖图设计本身费劲；工具路线受 Shopify 单一大厂需求牵引 | 已核实（Shopify 官方 Retrospective 明示） |
| 对本项目的参考价值 | 为 ART「模块化单体 + DDD 边界门禁」提供最强行业背书：项目已有的 architecture_check.py `--cross-module`（0 FAIL/5 WARN）正是 Packwerk 式依赖门禁的低成本等价物 | 推断 |

#### 2.2.2 B2 - Apache Airflow（开源数据编排器）

| 维度 | 内容 | 置信度 |
| --- | --- | --- |
| 产品定位 | Python 生态最广泛采用的工作流编排引擎（Airbnb 2014 开源） | 已核实 |
| 目标用户 | 数据工程团队（多任务 ETL/批处理调度） | 已核实 |
| 核心能力 | DAG 任务编排、Cron 调度、任务级重试、Pool 背压、deferrable 算子、远程日志 | 已核实 |
| 架构特点 | 中心化 scheduler + webserver + worker + 元数据库，任务为「DAG 图」单元 | 已核实 |
| 部署形态 | 自托管 / 云托管（Cloud Composer、MWAA） | 已核实 |
| 集成方式 | 80+ 官方 Provider（AWS/GCP/DB/API） | 已核实 |
| 定价模式 | 开源免费 + 托管计费 | 已核实 |
| 优势 | 生态最大、生产案例最多、招聘池最广 | 已核实 |
| 局限 | scheduler 是单点瓶颈、动态 DAG 别扭、观测能力基础、基础设施重（scheduler/webserver/DB/worker 四件套） | 综合归纳 |
| 对本项目的参考价值 | 对 ART 而言运维成本与团队规模不匹配（<5 人团队不担 800+ 端点，同理不担 Airflow 基础设施）；可借鉴「Pool 背压 + 任务级重试策略」两处机制 | 推断 |

#### 2.2.3 B3 - Prefect / Dagster（现代数据编排器）

| 维度 | 内容 | 置信度 |
| --- | --- | --- |
| 产品定位 | 面向开发者体验（Prefect）/ 数据资产（Dagster）的现代编排框架 | 已核实 |
| 目标用户 | 中小数据团队、追求低样板与动态工作流（Prefect）；资产血缘与数据质量（Dagster） | 已核实 |
| 核心能力 | Prefect：@flow/@task 装饰器、内建重试/缓存/并发、混合 agent；Dagster：软件定义资产、血缘、分区回填、数据质量断言 | 已核实 |
| 架构特点 | Prefect 轻基础设施（work pool + agent）；Dagster 中度（daemon + webserver + 资产图） | 已核实 |
| 部署形态 | 自托管 / 云 | 已核实 |
| 集成方式 | Python 函数级编排、可提交 Dask/K8s 执行 | 综合归纳 |
| 定价模式 | 开源 + 云订阅 | 已核实 |
| 优势 | 开发者体验好、动态工作流、重试/缓存开箱即用 | 已核实 |
| 局限 | 生态小于 Airflow、深度大数据场景案例少 | 综合归纳 |
| 对本项目的参考价值 | Prefect 的「重试 + 缓存 + 幂等」哲学可直接吸收进 ART 的 BaseCollector 加固；Dagster 的「资产 + 血缘」思想与 ART PSD v2 平衡表/采集日志的溯源需求呼应 | 推断 |

#### 2.2.4 B4 - Prometheus + OpenTelemetry + Grafana（CNCF 可观测栈）

| 维度 | 内容 | 置信度 |
| --- | --- | --- |
| 产品定位 | CNCF 开源可观测标准栈：OTel 采集 + Prometheus 指标 + LGTM（Loki/Grafana/Tempo/Mimir）存储与可视化 | 已核实 |
| 目标用户 | 具备平台工程能力的团队、追求成本可控与数据主权 | 已核实 |
| 核心能力 | 指标/日志/追踪三信号统一采集、PromQL 查询、Grafana 仪表盘与告警 | 已核实 |
| 架构特点 | OTel Collector 厂商中立代理解耦「埋点」与「后端」，可 fan-out 多后端 | 已核实 |
| 部署形态 | 自托管 / Grafana Cloud | 已核实 |
| 集成方式 | OTLP 协议（gRPC/HTTP）、SDK 覆盖主流语言 + 自动埋点 | 已核实 |
| 定价模式 | 开源免费 + 自托管基础设施成本 | 已核实 |
| 优势 | 无厂商锁定、埋点一次可迁移任意后端、数据留在本地 | 已核实 |
| 局限 | 自托管运维负担（Prometheus 需分片/HA、Loki 需标签纪律、Tempo 需对象存储生命周期），需约 0.5~1 FTE 平台投入 | 综合归纳 |
| 对本项目的参考价值 | ART 已用 Prometheus 指标（D19），缺的是追踪（OTel）与统一告警；LGTM 自托管与 <5 人团队、数据主权的诉求契合 | 推断 |

#### 2.2.5 B5 - Datadog（SaaS 可观测平台）

| 维度 | 内容 | 置信度 |
| --- | --- | --- |
| 产品定位 | 一体化可观测 SaaS：APM + 基础设施 + 日志 + RUM + 安全 | 已核实 |
| 目标用户 | 追求开箱即用、无运维负担的团队 | 已核实 |
| 核心能力 | 信号统一关联、Watchdog AI 异常检测、700+ 集成、预置仪表盘 | 已核实 |
| 架构特点 | 全托管 SaaS，agent 采集 + 云端存储分析 | 已核实 |
| 部署形态 | SaaS（无自托管） | 已核实 |
| 集成方式 | agent + OTel 采集兼容 | 已核实 |
| 定价模式 | 按主机/按量计费（基础设施约 15 美元/主机/月、APM 约 31 美元/主机/月、日志按 GB） | 综合归纳 |
| 优势 | 零运维、跨信号自动关联、AI 根因分析 | 已核实 |
| 局限 | 成本高（中大型公司账单常占云支出 25~35%）、自定义查询语言锁定、数据导出受限 | 综合归纳 |
| 对本项目的参考价值 | 对 <5 人团队 + 金融数据本地化诉求，SaaS 成本与数据主权均不匹配；仅作为「可观测能力清单」对标物 | 推断 |

#### 2.2.6 B6 - Google Core Web Vitals + Vue 3 工程化范式

| 维度 | 内容 | 置信度 |
| --- | --- | --- |
| 产品定位 | Web 性能的事实基线（LCP/INP/CLS 三指标）+ Vue 3 前端工程化范式 | 已核实 |
| 目标用户 | 所有 Web 应用（SPA 尤其受影响） | 已核实 |
| 核心能力 | 75 分位性能评级（LCP ≤2.5s 优、INP ≤200ms 优、CLS ≤0.1 优）；Vue 路由级代码分割/defineAsyncComponent/虚拟滚动/长任务拆分 | 已核实 |
| 架构特点 | INP 于 2024-03 取代 FID，SPA（React/Vue）INP 普遍偏弱，需拆长任务 | 已核实 |
| 部署形态 | 标准 / 开源（无部署形态概念） | 已核实 |
| 集成方式 | web-vitals 库 + Lighthouse/Chrome DevTools + CrUX 现场数据 | 已核实 |
| 定价模式 | 免费标准 | 已核实 |
| 优势 | 量化、可排名、可直接对齐 ART D15 目标（FCP/LCP/INP） | 已核实 |
| 局限 | 阈值是「评级」非「契约」；FCP 阈值（≤1.8s）属社区共识非 Google 官方 CWV | 综合归纳 |
| 对本项目的参考价值 | 为 D15 性能目标提供外部量化锚点；D8/D9 组件拆分原则（index.vue ≤100 行等）与 Vue 代码分割范式一致 | 推断 |

### 2.3 关键技术能力横向事实

> 不评分、不排序，仅按能力维度横陈各方案事实。

| 能力维度 | B1 Shopify | B2 Airflow | B3 Prefect/Dagster | B4 Prometheus+OTel+Grafana | B5 Datadog | B6 CWV+Vue3 | 说明 / 来源 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 模块边界治理 | Packwerk CI 期依赖+隐私门禁 | 未覆盖 | 未覆盖 | 未覆盖 | 未覆盖 | 未覆盖 | shopify.engineering；对照 ART architecture_check --cross-module |
| 调度/编排 | 未覆盖（业务请求型） | DAG + 中心 scheduler + Pool 背压 | 函数级 flow/资产图 + 动态 | 未覆盖 | 未覆盖 | 未覆盖 | datavidhya；thinhdanggroup |
| 限流/重试/幂等 | 未覆盖 | 任务级重试 + 背压 | 内建重试/缓存/幂等 | 未覆盖 | 未覆盖 | 未覆盖 | thinhdanggroup；对照 ART BaseCollector+checkpoint |
| 断点续采/检查点 | 未覆盖 | deferrable + 远程日志 | 缓存 key + 分区回填 | 未覆盖 | 未覆盖 | 未覆盖 | thinhdanggroup；对照 ART crawl_checkpoint（D11） |
| 事件驱动/解耦 | 进程内模块调用 | 未覆盖（编排语义） | 未覆盖 | 未覆盖 | 未覆盖 | 未覆盖 | 对照 ADR-025/026 core/events |
| 指标 | 部分覆盖 | 基础 UI | 内建运行观测 | Prometheus 指标采集 | 指标 | 未覆盖 | eitt.academy；对照 ART Prometheus（D19） |
| 追踪 | 未覆盖 | 未覆盖 | 未覆盖 | OTel→Tempo/Jaeger | APM | 未覆盖 | trybuildpilot；ART 缺追踪 |
| 告警 | 部分覆盖 | 基础 | 基础 | Alertmanager/Grafana | Watchdog | 未覆盖 | tool.news；ART 告警能力待补 |
| 性能基线 | 未覆盖 | 未覆盖 | 未覆盖 | 未覆盖 | 未覆盖 | LCP≤2.5s/INP≤200ms/CLS≤0.1 | web.dev/calibreapp；对照 ART D15 目标 |
| 组件化/代码分割 | 未覆盖（后端） | 未覆盖 | 未覆盖 | 未覆盖 | 未覆盖 | Vue 路由级分割+虚拟滚动 | eastondev；对照 ART D8/D9 拆分原则 |

---

## 3. 对比：对比矩阵与加权评分

> **四段式「对比」段**。在 §2 的事实基础上建立对比矩阵，赋予权重并打分。因 4 类决策的候选方案分属不同类别，故按决策方向分别建立 5 维度加权矩阵（每张矩阵权重和 = 1.00）。

**评分标尺**：每项 1~5 分，1 = 严重不符合，3 = 基本满足但存在明显局限，5 = 完美契合。「集成难度」「成本」为反向维度（分越高 = 越易集成 / 成本越低）。

### 3.1 对比矩阵

#### 3.1.1 决策 Q1：后端架构演进

> 候选：A 模块化单体 + DDD（Shopify 范式，即项目 D26 现状）；B 全面微服务化（Netflix 范式）；C strangler-fig 渐进收敛（Fowler/AWS 范式，即项目 ADR-028 现状）。

| 评估维度 | 权重 | 权重理由 | A 得分 | B 得分 | C 得分 |
| --- | --- | --- | --- | --- | --- |
| 场景契合度 | 0.30 | 后端核心场景是 800+ Legacy 端点 + 18 DDD 域的渐进收敛，团队 <5 人 | 5 | 2 | 4 |
| 技术成熟度 | 0.20 | 三者均为工业级成熟模式 | 5 | 5 | 5 |
| 集成难度（反向） | 0.15 | 微服务需引入进程隔离/独立连接池/服务治理，改造面最大 | 5 | 2 | 3 |
| 成本（反向） | 0.15 | 微服务运维成本最高，模块化单体单进程最低 | 5 | 2 | 4 |
| 合规可控性 | 0.20 | 单体数据口径统一、审计链路短；微服务跨服务数据一致性难控 | 5 | 4 | 5 |
| **加权总分** | **1.00** | — | **5.00** | **3.00** | **4.25** |

#### 3.1.2 决策 Q2：数据采集管道

> 候选：A 自研轻量采集框架（BaseCollector + adapter/collector + APScheduler + checkpoint，项目现状）；B 开源编排器（Airflow/Prefect/Dagster）；C SaaS 数据集成（Airbyte/Fivetran）。

| 评估维度 | 权重 | 权重理由 | A 得分 | B 得分 | C 得分 |
| --- | --- | --- | --- | --- | --- |
| 场景契合度 | 0.30 | 采集嵌入 FastAPI 单体 + Flask 爬虫进程，多源 35 adapter/collector 已审计成形 | 5 | 3 | 3 |
| 技术成熟度 | 0.20 | 自研框架成熟度中；编排器为工业级 | 4 | 5 | 4 |
| 集成难度（反向） | 0.15 | 自研零引入；编排器需新增基础设施；SaaS 需改数据链路 | 4 | 3 | 4 |
| 成本（反向） | 0.15 | 自研零新增成本；SaaS 按量计费且长期累加 | 5 | 4 | 2 |
| 合规可控性 | 0.20 | 自研数据全本地；SaaS 涉数据出境与供应商锁定 | 5 | 4 | 2 |
| **加权总分** | **1.00** | — | **4.65** | **3.75** | **3.00** |

#### 3.1.3 决策 Q3：前端可维护性

> 候选：A Vue 3 组件化 + 路由级代码分割 + 虚拟滚动（业界范式，项目 D8/D9 已在做）；B SSR/SSG（Nuxt）；C 微前端（qiankun/Module Federation）。

| 评估维度 | 权重 | 权重理由 | A 得分 | B 得分 | C 得分 |
| --- | --- | --- | --- | --- | --- |
| 场景契合度 | 0.30 | 数据大屏/盯盘为登录后 SPA，无 SEO 强需求，巨石拆分 + INP 优化是主矛盾 | 5 | 3 | 2 |
| 技术成熟度 | 0.20 | A 为 Vue 生态成熟范式；SSR/微前端亦成熟 | 5 | 5 | 4 |
| 集成难度（反向） | 0.15 | A 渐进可逆；SSR 需改渲染链路；微前端引入运行时与部署复杂度 | 5 | 2 | 2 |
| 成本（反向） | 0.15 | A 零框架新增；SSR/微前端新增基建与改造 | 5 | 3 | 2 |
| 合规可控性 | 0.20 | 三者无数据合规差异，主要看团队可控度 | 5 | 4 | 4 |
| **加权总分** | **1.00** | — | **5.00** | **3.45** | **2.80** |

#### 3.1.4 决策 Q4：事件驱动与可观测

> 候选：A 进程内事件总线（core/events）+ Prometheus/OTel 自托管可观测（项目 ADR-025/026 现状）；B 引入消息代理（RabbitMQ/Kafka）；C 采购 SaaS 可观测（Datadog）。

| 评估维度 | 权重 | 权重理由 | A 得分 | B 得分 | C 得分 |
| --- | --- | --- | --- | --- | --- |
| 场景契合度 | 0.30 | 单体进程内跨域副作用解耦是主诉求，无多服务事件流需求 | 5 | 3 | 3 |
| 技术成熟度 | 0.20 | 三者均工业级 | 5 | 5 | 5 |
| 集成难度（反向） | 0.15 | 进程内总线零基建；消息代理需新增中间件；SaaS 需埋点对接 | 5 | 2 | 4 |
| 成本（反向） | 0.15 | 自托管 LGTM 零订阅；消息代理增加运维；SaaS 按量累加 | 5 | 3 | 2 |
| 合规可控性 | 0.20 | 自托管数据本地、无锁定；SaaS 数据出境与锁定风险 | 5 | 4 | 3 |
| **加权总分** | **1.00** | — | **5.00** | **3.45** | **3.40** |

### 3.2 评分结论

> 基于 §3.1 加权总分，形成分层结论。每层结论引用得分作为依据。注：以下为「调研建议」而非「已冻结决策」，最终边界由 business-architect 裁决。

- **优先借鉴：模块化单体 + DDD 边界治理（Q1-A，5.00）/ 自研轻量采集框架（Q2-A，4.65）/ Vue 3 组件化 + 代码分割（Q3-A，5.00）/ 进程内事件总线 + 自托管可观测（Q4-A，5.00）**。理由：四方向的最优解均与项目已冻结的现状决策一致（D26 模块化单体、BaseCollector 采集链、DESIGN.md 设计系统、ADR-025/026 core/events），且四项加权总分均为各自矩阵最高；行业证据（Shopify 2.8M 行单体 + 1730 亿请求/黑五、CWV 阈值、OTel 厂商中立）充分支持。
- **部分借鉴：strangler-fig 渐进收敛机制（Q1-C，4.25）/ 开源编排器重试与背压机制（Q2-B，3.75）/ SSR·SSG（Q3-B，3.45）/ 消息代理作独立部署逃生舱（Q4-B，3.45）**。借鉴点：strangler-fig 的「ACL + DDD 识别边界 + 触发式迁移 + 死代码清除」手法（对齐 ADR-028）；Prefect 的重试/缓存/幂等理念；消息代理仅在 ADR-008 独立部署跨进程场景启用（项目已预留 rabbitmq 逃生舱）。不借鉴的部分：编排器的全套基础设施、SSR 的渲染链路改造、消息代理的默认引入。
- **不借鉴（否决/暂缓）：全面微服务化（Q1-B，3.00）/ SaaS 数据集成（Q2-C，3.00）/ 微前端（Q3-C，2.80）/ SaaS 可观测（Q4-C，3.40）**。否决理由：四者均在「成本」「集成难度」「合规可控性」维度显著失分——微服务对 <5 人团队运维成本不可接受；SaaS 数据集成与可观测涉数据出境、供应商锁定、按量成本累加，与金融数据本地化诉求冲突；微前端对单体 SPA 属过度工程。

### 3.3 方案组合分析

> 单一方案无法覆盖全部需求，四方向需组合成「模块化单体 + 进程内事件 + 自研采集 + 组件化前端」的一体架构（与项目现状一致，行业可校验）。

| 组合方式 | 覆盖哪些能力 | 未覆盖能力 | 组合复杂度 | 总体成本估算 |
| --- | --- | --- | --- | --- |
| Q1-A（模块化单体+DDD）+ Q4-A（进程内事件总线）+ Q2-A（自研采集）+ Q3-A（组件化） | 模块边界治理、跨域副作用解耦、多源采集、前端性能基线、可观测指标 | 跨进程事件流（需消息代理逃生舱）、分布式追踪（需补 OTel）、SSR/SEO | 中（零新增框架，均为加固与增强） | 低（无订阅费用，仅团队工时；可观测自托管约 0.5 FTE 平台投入） |
| 上组合 + Q4-B 逃生舱（rabbitmq，仅独立部署模式） | 补跨进程事件流（ADR-008 独立部署场景） | 无新增未覆盖 | 中 | 中（独立部署模式下新增一个中间件运维项） |

---

## 4. 建议：取舍决策支持

> **四段式「建议」段**。基于 §2 事实 + §3 对比，给出可被 `business-architect` 直接采用的建议。本节是建议而非最终裁决，最终边界由业务架构师冻结。

### 4.1 自研 / 采购 / 复用边界建议

| 能力项 | 建议方式 | 建议依据 | 候选方案 / 系统 | 关键前提 |
| --- | --- | --- | --- | --- |
| 后端模块边界治理 | 复用（已有底座） | Q1-A 5.00 最优；Shopify Packwerk 证明 CI 期依赖门禁可行，项目 architecture_check.py --cross-module 已为等价物（0 FAIL/5 WARN） | 现有 architecture_check.py + 借鉴 Packwerk 依赖/privacy 双门禁 | 门禁维持「技术债只减不增」（对齐 ADR-027） |
| 后端架构形态 | 复用（已有底座） | Q1-A 5.00；不引入微服务（Q1-B 3.00） | 现有模块化单体 + DDD 分层 | <5 人团队不触发微服务化 |
| Legacy 收敛 | 复用（已有底座）+ 借鉴 | Q1-C 4.25；strangler-fig 触发式迁移 | 现有 ADR-028 权威分类 + 每端点四步迁移 | 迁移前须端点级领域映射（对齐 ADR-029 前提纠正） |
| 数据采集框架 | 自研（已有底座加固） | Q2-A 4.65；不引入编排器/SaaS | 现有 BaseCollector + adapter/collector + APScheduler + checkpoint | 吸收 Prefect 重试/缓存/幂等机制加固 |
| 前端组件化与性能 | 复用（已有底座） | Q3-A 5.00；CWV 阈值对齐 D15 | 现有 Vue 3 + DESIGN.md + D8/D9 拆分原则 | 补 RUM 实测基线（D15 当前值 TODO） |
| 后端事件驱动 | 复用（已有底座） | Q4-A 5.00；进程内优先，消息代理仅逃生舱 | 现有 core/events（ADR-025/026 单一真相源） | 同步读路径走 ADR-004/019，事件只承载跨域副作用 |
| 可观测（指标/告警） | 复用 + 自研 | Q4-A 5.00；自托管 LGTM，不采购 Datadog | 现有 Prometheus + 补 Grafana 告警 | 数据本地化诉求 |
| 可观测（追踪） | 自研（新增） | 现有能力缺口；OTel 厂商中立、埋点一次可迁移 | OpenTelemetry SDK + Collector | 按需接入，非 MVP 阻塞项 |

### 4.2 MVP 范围建议

> 对用户诉求中 4 类关键决策的「MVP 内是否可采纳」给出调研侧判断（决策采纳可行性，而非产品功能）。

| 决策方向（对齐用户诉求） | 建议 MVP？ | 理由 |
| --- | --- | --- |
| R1 后端架构演进（模块化单体+DDD + strangler-fig 收敛） | ✅ | 现状已是模块化单体（D26），行业证据充分；ADR-028 收敛排期已冻结，属「校验 + 执行」而非「新建设」 |
| R2 数据采集管道（多源接入加固） | ✅ | BaseCollector + 35 adapter/collector 已落地（D13）；限流/断点续采已有 checkpoint 基础，仅需统一重试/幂等抽象 |
| R3 前端可维护性（组件拆分 + 性能基线） | ✅（拆分）+ ⚠️（性能需补实测） | 组件拆分原则（D8/D9）已定义可执行；性能目标（D15）已定义但当前值 TODO，需先 RUM/Lighthouse 实测再优化 |
| R4 事件驱动 + 可观测（core/events + 指标/追踪） | ✅（事件总线）+ ⚠️（追踪为后续） | core/events 已落地（ADR-025/026）；Prometheus 指标已有；OTel 追踪属增强项，非 MVP 阻塞 |

### 4.3 技术栈参考建议

| 技术层 | 推荐方案 | 替代方案 | 选择理由 |
| --- | --- | --- | --- |
| 后端框架 | FastAPI + Flask（现状） | — | 现有双进程混合（FastAPI 8002 业务 / Flask 5000 爬虫）已稳定，无切换理由 |
| 模块边界治理 | architecture_check.py（现状） | Packwerk（若未来语言切换） | 已实现 CI 期跨模块依赖门禁，与 Shopify 范式等价、零引入成本 |
| 数据调度 | APScheduler（现状主调度） | Prefect / Airflow（若需跨机编排） | <5 人团队 + 嵌入式采集，轻量调度足矣；跨机需求出现再评估 |
| 事件总线 | core/events（进程内，现状） | RabbitMQ（仅 ADR-008 独立部署逃生舱） | 进程内低延迟、零基建、可逆；outbox 模式留作跨进程可靠投递备用 |
| 可观测 | Prometheus + Grafana（现状+补） | Datadog（否决：成本+数据主权） | 自托管成本可控、数据本地；补 OTel 追踪 + Alertmanager 告警 |
| 前端框架 | Vue 3 + Vite（现状） | Nuxt（若未来 SEO 需求） | 登录后 SPA 场景无 SEO 强需求；路由级代码分割 + 虚拟滚动优化 INP |
| 量化引擎 | Backtrader + Alphalens + EasyXT（现状） | — | 现有量化链路成熟（D3），调研方向未涉及，保持现状 |

---

## 5. 风险与待确认项

> **四段式「风险」段**。列出调研中发现的主要风险、不确定信息、待业务架构师进一步裁决的依赖项。

### 5.1 主要风险清单

| 编号 | 风险描述 | 触发条件 | 影响范围 | 严重程度 | 缓解建议 |
| --- | --- | --- | --- | --- | --- |
| R-01 | 双轨长期并存演变为「永久双轨」，Legacy 死代码漂移（行业 strangler-fig 第 6 步「清除死代码」是团队最常无限期推迟的一步） | ADR-028 触发式迁移未落地、季度复查计数持续增长 | 后端可维护性、端点口径分裂 | 高 | 严格执行 ADR-028 四步迁移 + 季度复查（计数变化 >10% 告警）；永久域（beef/sktime）加 `# legacy: permanent` 标记 |
| R-02 | 多国数据源接入的合规风险（USDA 数据许可、yfinance 金融数据商用边界、数据出境）未明确 | 数据源许可条款收紧或商用化后被追责 | 采集链合规、数据可用性 | 高 | 逐源确认许可条款（USDA/StatCan/SIAP/Eurostat/yfinance）；代理 + 数据本地存储；限流合规（429→nextAccessTime，对齐 D11） |
| R-03 | 前端性能目标（D15：FCP/LCP/INP/API P95）当前值全 TODO，目标无实测基线支撑 | 未先实测就优化，投入方向错位 | 性能优化 ROI、用户体验 | 中 | 先接 web-vitals RUM + Lighthouse CI 建基线，再按 CWV 阈值定向优化 |
| R-04 | 进程内事件总线隐蔽控制流（发布方难以静态发现订阅方、handler 异常隔离依赖实现质量） | 事件订阅规模扩大、新开发者误判依赖 | 跨域副作用可追溯性、故障定位 | 中 | 保留 ADR-025 启动期订阅自检（assert_required_subscriptions）+ 4 个 Prometheus 指标 + handler 异常隔离 |
| R-05 | 自托管可观测栈的运维负担被低估（Prometheus 分片/HA、Loki 标签纪律、Tempo 生命周期） | 可观测数据量随 18 DB/多源采集增长 | 平台工程人力投入 | 中 | 初期仅 Prometheus + Grafana 指标/告警，追踪按需后补；预留 0.5 FTE 平台投入预算 |

### 5.2 待确认项（需主理人 / 业务方反馈）

> 调研中因外部信息不可得而暂不能确认的事实。以下均为「降级假设」，不作为已核实事实传导。

| 编号 | 待确认项 | 不确定性说明 | 若无法确认的备选路径 |
| --- | --- | --- | --- |
| U-01 | USDA FAS PSD API 的官方限流阈值与数据再分发/缓存许可条款 | 官方文档未在本次调研范围内逐一核对，材料（D6）仅给出接入端点 | 由 security-architect/主理人协调逐源核对许可；不可再分发时改为「仅内部展示 + 来源标注」 |
| U-02 | yfinance 及第三方金融数据源的商用/非商用边界 | 社区说法不一，yfinance 为 Yahoo Finance 非官方封装 | 若商用受限，降级为「内部研究用途」或切换有许可的数据源 |
| U-03 | 前端性能基线当前实测值（FCP/LCP/INP） | D15 目标已定义但当前值全 TODO，无实测数据 | 接入 web-vitals + Lighthouse CI 后实测回填 |
| U-04 | 微服务化的触发阈值（团队规模/端点规模/QPS 达到何值才升级） | 项目已定性「非 true 微服务」，但未定义升级触发条件 | 由 business-architect 在高层架构中设定量化触发条件（如团队 >N 人或独立部署成为常态） |

### 5.3 需业务架构持续关注的依赖项

> 调研中发现但不由 `research-analyst` 裁决的下游问题。

| 编号 | 依赖项 | 说明 | 建议关注阶段 |
| --- | --- | --- | --- |
| D-01 | 模块边界门禁与 Shopify Packwerk 范式的映射（依赖/privacy 双门禁是否补齐） | 见 §2.2.1、§2.3 边界治理行 | 高层架构设计 §3/§5 |
| D-02 | 数据源合规/代理/数据主权审查要点嵌入安全设计 | 见 §5.1 R-02、§5.2 U-01/U-02 | 安全设计 |
| D-03 | OTel 追踪与 Alertmanager 告警的引入时机与范围 | 见 §2.3 追踪/告警行、§4.3 | 系统设计 |
| D-04 | 事件总线（异步副作用）与同步读路径（ADR-004/019）的边界契约 | 见 §2.3 事件驱动行、ADR-025 | 系统设计 |
| D-05 | strangler-fig 触发式迁移的端点级领域映射（URL/参数/响应三方比对） | 见 ADR-029 前提纠正、§3.2 部分借鉴 | 高层架构设计 §3 |

---

## 6. 关键来源目录

> 集中列出全部调研所使用的公开资料、官方文档、社区仓库、分析报告等。每条来源不低于 URL 粒度，关键数据指定章节/段落。

| 编号 | 来源类型 | 标题 / 名称 | URL / 路径 | 相关章节 | 最后访问日期 |
| --- | --- | --- | --- | --- | --- |
| SR-01 | 官方文档 | AWS Prescriptive Guidance - Strangler Fig Pattern | https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/strangler-fig.html | B1 参照、§3.1.1、§3.2 | 2026-09-11 |
| SR-02 | 官方博客 | Shopify Engineering - Enforcing Modularity in Rails Apps with Packwerk | https://shopify.engineering/enforcing-modularity-rails-apps-packwerk | B1, §2.2.1, §2.3 | 2026-09-11 |
| SR-03 | 官方博客 | Shopify Engineering - A Packwerk Retrospective | https://shopify.engineering/a-packwerk-retrospective | B1, §2.2.1（Packwerk 局限） | 2026-09-11 |
| SR-04 | 社区文章 | What Is Monolithic Architecture and Why It Still Matters（Shopify 2.8M 行/黑五流量） | https://tms-outsource.com/blog/posts/monolithic-architecture | B1, §2.2.1（规模数字，标注综合归纳） | 2026-09-11 |
| SR-05 | 社区文章 | Microservices or a modular monolith? The question to ask first | https://climstech.com/blog/monolith-vs-microservices | §3.1.1（strangler-fig 6 步/分布式单体） | 2026-09-11 |
| SR-06 | 官方文档 | Apache Airflow（架构与核心概念） | https://airflow.apache.org/docs/ | B2, §2.2.2 | 2026-09-11 |
| SR-07 | 社区文章 | Airflow vs Dagster vs Prefect 2026: Which Orchestrator | https://datavidhya.com/blog/airflow-vs-dagster-vs-prefect/ | B2/B3, §2.2.2/2.2.3 | 2026-09-11 |
| SR-08 | 社区文章 | Comparing Workflow Architectures: Prefect vs Dagster vs Airflow | https://thinhdanggroup.github.io/airflow-prefect-dagster | B3, §2.3（重试/缓存/背压） | 2026-09-11 |
| SR-09 | 官方标准 | web.dev - Core Web Vitals（经 Calibre 阈值页交叉核对） | https://calibreapp.com/docs/metrics/thresholds | B6, §2.2.6, §3.1.3 | 2026-09-11 |
| SR-10 | 社区文章 | Core Web Vitals: Current Thresholds and What Changed | https://www.codeava.com/blog/core-web-vitals | B6（INP 取代 FID、SPA 影响） | 2026-09-11 |
| SR-11 | 社区文章 | 前端性能优化实战：Core Web Vitals 满分攻略 | https://eastondev.com/blog/zh/posts/dev/20251124-core-web-vitals-optimization/ | B6, §4.3（代码分割/虚拟滚动） | 2026-09-11 |
| SR-12 | 社区文章 | Java Message Brokers and Event Buses for Decoupling（进程内 vs 代理、outbox） | https://softwarepatternslexicon.com/java/event-driven-architecture/message-brokers-and-event-buses/ | §3.1.4（进程内 vs 消息代理） | 2026-09-11 |
| SR-13 | 社区文章 | Event-Driven Architecture（何时用事件/直接调用） | https://intentionalcode.com/patterns/architectural/event-driven | §3.1.4, §3.2 | 2026-09-11 |
| SR-14 | 社区文章 | OpenTelemetry vs Datadog vs New Relic (2026) | https://trybuildpilot.com/642-opentelemetry-vs-datadog-vs-new-relic-2026 | B4/B5, §2.2.4/2.2.5, §4.3 | 2026-09-11 |
| SR-15 | 社区文章 | Observability vs monitoring — a practical SRE guide（LGTM、Datadog 成本） | https://eitt.academy/knowledge-base/observability-vs-monitoring-practical-sre-guide | B4/B5, §2.3, §5.1 R-05 | 2026-09-11 |
| SR-16 | 项目事实基线 | material_digest.md（D1~D28 + X1~X11） | .workbuddy/output/material_digest.md | 全文锚点（现状事实/ADR 决策/冲突） | 2026-09-11 |

---

## 7. 硬指标清单

> 汇总本模板所有章节的硬指标，供自动校验与人工审核使用。

| 章节 | 硬指标项 | 当前状态 | 备注 |
| --- | --- | --- | --- |
| §1 | 调研问题已收敛为 ≥ 3 条可执行问题 | ✅ | 收敛为 4 条（Q1~Q4），每条明确对象/目标/产出 |
| §2.1 | 标杆系统 ≥ 3 家，含 ≥ 1 家头部 SaaS | ✅ | 6 家；头部 SaaS 2 家（B1 Shopify、B5 Datadog） |
| §2.1 | 标杆系统 ≥ 1 家开源或自研代表 | ✅ | 4 家（B2/B3/B4/B6） |
| §2.2 | 每家标杆有独立详述卡片 | ✅ | B1~B6 六张卡片，10 维度 + 置信度 |
| §2.3 | 关键能力横向事实无遗漏 | ✅ | 10 个能力维度横陈 |
| §3.1 | 对比矩阵含 5 维度 + 权重 + 评分 | ✅ | 4 张矩阵，每张 5 维度，权重和 = 1.00 |
| §3.2 | 评分结论含优先/部分/不借鉴三层 | ✅ | 三层结论，每层引用得分 |
| §4.1 | 自研/采购/复用边界有明确建议 | ✅ | 8 项能力边界，各有依据/候选/前提 |
| §4.2 | MVP 范围建议与用户诉求对齐 | ✅ | 对齐 4 类关键决策 |
| §5.1 | 主要风险 ≥ 3 条，有缓解建议 | ✅ | 5 条（R-01~R-05），均有缓解 |
| §6 | 关键来源可追溯（URL / 章节） | ✅ | 16 条来源，均有 URL + 相关章节 |
| 全文 | 明确区分事实 / 推断 / 建议 / 风险 | ✅ | 四段式（§2 事实 / §3 对比 / §4 建议 / §5 风险） |
| 全文 | 不存在编造来源或占位符 | ✅ | 无占位符；推断/综合归纳逐行标注 |

---

## 附录 A：中间确认自检报告（反向验证 3 问）

> 依据《阶段内中间确认协议》§2.4，在 §1 / §2.1 / §3.1 / §5.2 四个关键章节产出后各执行一次自检（先 §2.1 判定，再 §2.3 反向验证）。本阶段结论：**四个自检点均未命中 §2.1 / §2.2，未发起 `[中间确认]`**，理由与证据如下。

| 自检点 | §2.1 方案分歧判定 | §2.2 不可逆/跨界感知判定 | 结论 |
| --- | --- | --- | --- |
| §1.2 调研问题收敛 | 未命中：4 类调研方向由用户诉求显式指定（含 D26/D27、D15、D8/D9、ADR-025/026 锚点），非「≥2 种合理理解」的二义情形 | 未命中：调研问题仅为证据组织框架，不直接改变产品形态 | 不发起 |
| §2.1 标杆候选名单 | 未命中：标杆选择是调研证据输入而非冻结决策，下游可增补；无「约定数量需用户裁决」 | 未命中：标杆名单不绑定任何不可逆商务/合规承诺 | 不发起 |
| §3.1 权重分配与推荐方向 | 未命中：加权评分结果与项目已冻结的 ADR 决策一致（D26 模块化单体、ADR-025/026 core/events、BaseCollector），未「反转推荐排名」，无 ≥2 种需用户裁决的合理方案分歧 | 未命中：见下方反向验证 3 问 | 不发起 |
| §5.2 待确认项 | 未命中：U-01~U-04 为「外部信息不可得」的事实，落入 §5.2 待确认项（降级假设），非方案分歧决策点 | 未命中：待确认项已给出备选路径，不阻塞本报告建议 | 不发起 |

**反向验证 3 问（针对最关键的 §3.1 推荐方向，即「四方向均建议沿用模块化单体 + 进程内事件 + 自研采集 + 组件化前端」）：**

| 问题 | 答案与证据 |
| --- | --- |
| Q1：该决策若 3 个月后被推翻，工程返工成本可控吗？ | 可控。返工范围 = 本报告 §3 四张对比矩阵 + §4 建议章节 + 下游《高层架构设计》§3 行业调研引用段；切换成本 ≈ 重跑评分表（0.5 人日）+ business-architect 改写 §3 引用（1~2 人日），合计 <0.1 人月，远低于「≥30% 产物」或「≥1 人月」阈值。未命中 §2.2(1)。 |
| Q2：该决策结果用户 / 客户 / 监管能感知到吗？ | 感知不到。本报告定位为证据基线（事实 + 对比 + 建议），非功能契约变更；用户可感知点（功能提供、SLA、数据合规）由 business-architect / security-architect 在后续 Gate 冻结，不在本阶段产生。未命中 §2.2(2)。 |
| Q3：该决策与用户原始诉求显式提及的能力是否一致？ | 一致。用户诉求原文：「生成完整五份架构文档……为下游架构决策提供可追溯的调研证据——行业标杆、方案对比与加权评分」；本报告四方向逐一对应其指定的 4 类关键决策。与上游已冻结基线一致：material_digest D26 §1.1「模块化单体（非 true 微服务、无进程隔离……）」、D21/D22「core/events 单一真相源、进程内优先」。未命中 §2.2(3)。 |

**结论**：三个反向验证问题均未命中 §2.2 触发条件，无需发起 `[中间确认]`；本报告结论均为「调研建议」，保留 business-architect 的最终裁决空间。

---

## 附录 B：调研方法论与工具清单

### 生成流程

| 步骤  | 动作                                                                   | 落入章节     |
| ----- | ---------------------------------------------------------------------- | ------------ |
| Step0 | 读取模板 + material_digest.md（28 份资料 + 11 组冲突）作为唯一事实基线 | —            |
| Step1 | 从用户诉求 4 类决策提取调研种子，收敛为 4 条调研问题                   | §1           |
| Step2 | 外部检索（WebSearch × 6 轮）搜集行业标杆与事实                         | §2           |
| Step3 | 建立 4 张 5 维度加权矩阵并打分，形成三层结论                           | §3           |
| Step4 | 输出自研/采购/复用边界、MVP 判断、技术栈建议                           | §4           |
| Step5 | 识别风险/待确认项/下游依赖项                                           | §5           |
| Step6 | 汇总来源 + 硬指标自检 + 中间确认自检                                   | §6/§7/附录 A |

### 检索工具与策略

- 工具：WebSearch（`query_keyword_groups` 双语关键词分组，共 6 轮检索，覆盖架构演进/数据编排/Web 性能/事件驱动与可观测四方向）。
- 策略：中英文关键词交替；优先官方文档（AWS/shopify.engineering/web.dev）与工程博客，二手数字（Shopify 规模/流量、Datadog 定价）标注「综合归纳」降级。
- 约束：搜索总次数 ≤ 15 次（实为 6 轮）；所有外部结论均落到 §6 可追溯 URL。

### 事实/推断标注纪律

- `已核实`：来自官方文档/官方博客或可直接核验的公开资料。
- `综合归纳`：来自社区二手文章或多个来源交叉的量化数字（如流量、定价、规模）。
- `推断`：基于已核实事实对「本项目参考价值」的映射，属分析判断而非事实。
- 未确认信息一律落 §5.2 待确认项（降级假设），不冒充已核实事实。
