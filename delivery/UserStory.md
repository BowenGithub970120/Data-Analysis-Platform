# AICoding 架构设计 · UserStory

> 本文档为《AICoding 架构设计》核心产物之一，定位为**产品需求与用户故事（UserStory）**。上游输入：《高层架构设计》（G3 已冻结）中的需求概要、行业调研、业务架构、产品原型；下游输出：驱动《系统设计》《部署设计》《安全设计》的具体功能实现。

```yaml
标题: ART 数据分析平台（Data-analysis） - UserStory v1.0
版本: v1.0
状态: Draft # Draft | Reviewing | Approved | Deprecated
创建日期: 2026-09-11
最后更新: 2026-09-11
作者: product-story-designer（顾全景）
评审人:
  - team-lead（主理人）

关联文档:
  上游输入:
    - 高层架构设计: .workbuddy/output/高层架构设计.md（G3 已冻结，业务边界唯一基线）
    - 资料摘要（事实基线）: .workbuddy/output/material_digest.md
  下游产出:
    - 系统设计 / 部署设计 / 安全设计（由 system-architect / platform-architect / security-architect 承接）
```

| 版本 | 日期 | 作者 | 变更内容 | 评审状态 |
| --- | --- | --- | --- | --- |
| v1.0 | 2026-09-11 | product-story-designer（顾全景） | 初稿：按 G3 冻结边界翻译为 14 条 US（覆盖 F1~F11 + N1/N2） | Draft |

---

## 1. 业务背景与价值

### 1.1 业务背景

- **当前业务现状（行业 / 产品 / 用户规模）**：ART 数据分析平台（Data-analysis 项目）是面向「全球牛肉产业链研究 + 金融量化分析」的一体化数据平台，已通过 Phase 0-8 落地成型。技术栈为 Vue 3 + TypeScript 前端（代号 GStack）、FastAPI（8002）+ Flask（5000）混合后端、Supabase BaaS（认证/用户/Realtime）、Backtrader/Alphalens/EasyXT 量化引擎、模块化单体 + DDD 四层 + 双轨路由底座。服务对象为小规模专业团队（<5 人研发）支撑的量化研究员、产业数据分析师与研究主管/决策者，属单实例、多用户多角色的内部专业工具（非 SaaS 多租户）。
- **触发本次需求的事件（新场景 / 痛点修复）**：本期由「为已落地系统补齐五份权威架构文档、冻结业务边界」这一触发事件驱动。核心痛点为：双轨架构文档与代码长期漂移（端点分类/计数冲突，文档漂移 5 条，P1）、多国数据源接入的合规与数据主权边界未明确（14 源 280+ 表，USDA/yfinance 许可待核，P2），以及前端巨石组件与性能基线缺失、后端测试覆盖率偏低等 P2/P3 痛点。
- **本系统在产品矩阵中的位置**：本系统在「数据分析产品」中承担「牛肉产业数据 + 供需平衡 + 量化研究 + 宏观研判」的核心职责，与「数据采集底座」「平台治理底座」共同形成「采集 → 平衡 → 分析 → 研判」的完整业务闭环。

### 1.2 行业方案

> 同类功能、痛点的行业标杆系统及解决方案（引自高层架构 §3 行业调研，详情见 research_report.md）。

| 标杆系统 | 场景 | 本系统借鉴点 |
| --- | --- | --- |
| Shopify（模块化单体） | 大规模单体边界治理 | Packwerk CI 期依赖/隐私双门禁 → 本系统 architecture_check --cross-module 门禁（0 FAIL / 5 WARN 冻结） |
| Prefect / Dagster（数据编排） | 采集/重试/幂等 | @flow/@task 内建重试/幂等 → 本系统 BaseCollector 统一重试/限流/幂等抽象（吸收 429→nextAccessTime、checkpoint 续采） |
| Prometheus + OpenTelemetry + Grafana | 指标/日志/追踪 | OTel 厂商中立采集 + LGTM 自托管 → 本系统复用 Prometheus，完整版补 Grafana 告警 + OTel |
| Google CWV + Vue 3 工程化 | Web 性能基线 | LCP≤2.5s / INP≤200ms + 路由级代码分割/虚拟滚动 → 本系统完整版性能落地 |

### 1.3 方案收益与价值

| 项 | 说明 |
| --- | --- |
| 功能模块 | 牛肉产业数据多源采集（cattle_global）、全球供需平衡表（PSD v2 11 国）、量化研究（因子/回测/模拟交易）、市场行情与期货、宏观分析（CPI hybrid）、平台治理 |
| 预期价值收益 | 缩短「原始数据 → 产业洞察」周期；核心采集链数据来源 100% 可追溯（合规）；双轨分类冻结（治理可控）；前端核心链路性能达标（体验） |
| 量化标准 | API P95 ≤ 500ms（MVP 上线）；数据源来源标注覆盖率 100%（MVP 上线）；FCP ≤1.5s / LCP ≤2.5s / INP ≤200ms（完整版上线）；后端行覆盖率 80%（完整版上线）；门禁维持 0 FAIL、WARN 不增（持续） |

### 1.4 术语清单

> 统一文档中专有名词的中英文对照与含义，与 `system-architect` 术语表对齐。

| 术语 | 全称 / 含义 |
| --- | --- |
| ART | Data-analysis 项目代号（数据分析平台，前端应用代号 GStack） |
| GStack | 前端应用代号（Vue 3 + TypeScript + Element Plus + ECharts） |
| cattle_global | 牛肉产业数据多源采集模块（DDD 应用 `crawler` 的子模块，含 US/CA/NZ/MX/BR/AR/EU 等多源 adapter/collector） |
| PSD v2 | 全球供需平衡表（USDA FAS PS&D，11 国，`psd_raw` 3,927 行原始数据） |
| DDD | 领域驱动设计（四层 api→application→domain→infrastructure + CQRS） |
| 双轨路由 | Legacy 轨（`backend/routers/` 8 子包 814 端点）+ DDD 轨（`backend/src/apps/` 19 域 4810 端点）并存 |
| BaseCollector | 采集框架基类（adapter/collector/checkpoint 三层 + 统一重试/限流/幂等） |
| checkpoint | 断点续采检查点（记录采集进度，支持中断后从断点继续） |
| CRAWL_COMPLETED | 采集完成事件（core/events 事件总线，驱动归一化与读模型刷新，ADR-025/026） |
| Alphalens | 因子分析引擎（IC/分层收益/Tear Sheet） |
| Backtrader | 回测引擎（回测/指标/收益分析） |
| EasyXT | 统一量化接口（数据/交易/高级交易，数据源 xtquant/akshare/tushare） |
| CPI hybrid | CPI 预测混合模式（逐子项先 SARIMAX，收敛失败→Holt-Winters 兜底） |
| SARIMAX / Holt-Winters | CPI 预测主/备模型（HW 仅作 SARIMAX 收敛失败兜底） |
| paper trade | 模拟交易（paper trade + 6 种运算符告警） |
| Supabase BaaS | 身份与实时能力底座（认证/用户/Realtime，三层降级 HS256→ES256→Admin API） |
| 中国成本效益 | 中国牛肉供需平衡独立计算（4 段公式法，不依赖 USDA） |

---

## 2. 范围与边界

### 2.1 系统内模块及功能

> 一级功能清单，严格对齐高层架构 §6.1 In-Scope（F1~F11 + N1/N2，共 13 项）。

| 一级模块 | 二级功能（对应高层架构编号） | 说明 |
| --- | --- | --- |
| 牛肉产业数据采集 | 多国数据源采集（F1） | US/CA/NZ/MX/BR/AR/EU 等多源 adapter/collector 接入（BaseCollector + adapter） |
| 牛肉产业数据采集 | 调度与断点续采（F2） | APScheduler 定时 + checkpoint 断点 + 限流重试（429→nextAccessTime） |
| 牛肉产业数据采集 | 采集控制台（F3） | 手动触发 / 日志 / 状态 / PID 管理 |
| 全球供需平衡 | PSD 拉取与存储（F4） | USDA FAS PSD 拉取 → psd_raw（11 国） |
| 全球供需平衡 | 平衡表查询展示（F5） | balance-sheet 系列 + 中国成本效益（4 段公式） |
| 量化研究 | 因子研究与分析（F6） | builtin/alpha101/alpha191/custom + Alphalens |
| 量化研究 | 回测与收益分析（F7） | Backtrader 回测/指标/收益分析 |
| 量化研究 | 模拟交易与告警（F8） | paper trade + 6 种运算符告警（邮件/企微已实现；SMS 预留未实现） |
| 市场行情与期货 | 行情与期货升贴水（F9） | 行情数据 + 期货升贴水 + 宏观关联指标 |
| 宏观分析 | CPI 预测与全球宏观（F10） | SARIMAX 优先 + HW 兜底 hybrid + 全球宏观 |
| 平台治理 | 身份/权限/调度/监控（F11） | IAM + 字段权限 + APScheduler + 健康检查 |
| 治理与合规 | 双轨架构冻结（N1） | 以 ADR-028 权威分类冻结 Legacy 8 子包 / DDD 19 域边界 |
| 治理与合规 | 数据源来源标注与许可边界清单化（N2） | 核心数据源许可/来源标注 100% 可追溯 |

### 2.2 系统外模块及功能

> 当前系统**不覆盖**的功能，及其原因（对齐高层架构 §6.1 Out-of-Scope O1~O5）。

| 编号 | 不做的事 | 原因 |
| --- | --- | --- |
| O1 | 真正微服务化拆分 | <5 人团队运维成本不可承受（research Q1-B 3.00），ADR-002 明确不触发；后续待团队规模/独立部署常态化再评估（U-04） |
| O2 | OTel 分布式追踪 + Grafana 告警平台落地 | 属完整版增强项（F13），非 MVP 阻塞，完整版按需接入 |
| O3 | 数据源许可的正式法律审查 / 商用再分发 | 超出业务架构范围，属安全/合规职责，由 security-architect 在安全设计阶段处理（U-01/U-02） |
| O4 | 前端性能实测优化落地 | 需先建 web-vitals + Lighthouse CI 基线再优化（R-03），完整版执行（F12） |
| O5 | LLM/智能体应用深化（RAG/Agent） | 现有 Ollama 集成已满足基础需求，深化属长尾，完整版 / 待业务确认 |

> 说明：F12（前端性能优化落地）、F13（分布式追踪与告警）、F14（market DDD 分层与循环解耦）为完整版范围，本期 MVP **不覆盖**，仅在 §3 功能清单中作为完整版范围标注，不展开为 UserStory。

### 2.3 外部依赖

| 依赖系统 | 提供方 | 依赖能力 | 接入方式 | 接口人 |
| --- | --- | --- | --- | --- |
| USDA FAS PSD API | USDA 官方 | 全球供需平衡原始数据（11 国，psd_raw） | HTTPS / REST（同步拉取，checkpoint 断点续采） | USDA（许可待核 U-01） |
| yfinance | Yahoo Finance（非官方封装） | B3 牛肉企业股价（JBSS3/MRFG3/BEEF3） | Python SDK（同步拉取，增量从 MAX(date)） | Yahoo（商用边界待核 U-02） |
| Agridata API | 欧盟农业价格公开数据 | 欧盟牛肉胴体周度价格 | HTTPS / REST（限流 429→nextAccessTime 重试） | Agridata |
| StatCan / SIAP / Eurostat 等 | 各国官方 | 多国牛肉/畜牧数据（14 源 280+ 表） | HTTPS / REST（代理 + 本地存储） | 各国官方 |
| Supabase BaaS | Supabase | 认证/用户/Realtime 实时订阅 | SDK + JWT（三层降级 HS256→ES256→Admin API） | GStack 平台组（对接）/ Supabase |
| 量化引擎（Backtrader/Alphalens/EasyXT） | 开源 | 回测/指标/因子/交易接口 | Python 库（同步，数据源 xtquant/akshare/tushare） | 开源社区 |

---

## 3. 功能清单

> **定位**：全景骨架表，进入"角色 / 场景 / US"之前先看到完整功能版图。本节与高层架构 §6.3 功能清单互查一致（F1~F14 全量保留，MVP 范围严格为 F1~F11）。

### 3.1 功能清单结构

| 一级模块 | 二级模块 | 功能项 | 优先级（P0/P1/P2） | MVP 范围 | 完整版范围 | 备注（对齐 US / 高层编号） |
| --- | --- | --- | --- | --- | --- | --- |
| 牛肉产业数据采集 | 多国数据源采集 | US/CA/NZ/MX/BR/AR/EU 等多源 adapter/collector 接入 | P0 | ✅ | ✅ | US-1 / US-6，F1 |
| 牛肉产业数据采集 | 调度与断点续采 | APScheduler 定时 + checkpoint 断点 + 限流重试 | P0 | ✅ | ✅ | US-1，F2 |
| 牛肉产业数据采集 | 采集控制台 | 手动触发 / 日志 / 状态 / PID 管理 | P0 | ✅ | ✅ | US-2，F3 |
| 全球供需平衡 | PSD 拉取与存储 | USDA FAS PSD 拉取 → psd_raw（11 国） | P0 | ✅ | ✅ | US-3，F4 |
| 全球供需平衡 | 平衡表查询展示 | balance-sheet 系列 + 中国成本效益（4 段公式） | P0 | ✅ | ✅ | US-4，F5 |
| 量化研究 | 因子研究与分析 | builtin/alpha101/alpha191/custom + Alphalens | P0 | ✅ | ✅ | US-7，F6 |
| 量化研究 | 回测与收益分析 | Backtrader 回测/指标/收益分析 | P0 | ✅ | ✅ | US-8，F7 |
| 量化研究 | 模拟交易与告警 | paper trade + 6 种运算符告警（邮件/企微已实现；SMS 预留未实现） | P0 | ✅ | ✅ | US-9，F8 |
| 市场行情与期货 | 行情与期货升贴水 | 行情数据 + 期货升贴水 + 宏观关联指标 | P0 | ✅ | ✅ | US-10，F9 |
| 宏观分析 | CPI 预测与全球宏观 | SARIMAX 优先 + HW 兜底 hybrid + 全球宏观 | P0 | ✅ | ✅ | US-11，F10 |
| 平台治理 | 身份/权限/调度/监控 | IAM + 字段权限 + APScheduler + 健康检查 | P0 | ✅ | ✅ | US-12，F11 |
| 治理与合规 | 双轨架构冻结 | 以 ADR-028 权威分类冻结 Legacy 8 子包 / DDD 19 域边界 | P0 | ✅ | ✅ | US-14，N1 |
| 治理与合规 | 数据源来源标注与许可清单化 | 核心数据源许可/来源标注清单化 | P0 | ✅ | ✅ | US-13，N2 |
| 平台治理 | 前端性能优化落地 | 组件拆分 + web-vitals 基线 + INP 优化 | P1 | ❌ | ✅ | 完整版，F12 |
| 平台治理 | 分布式追踪与告警 | OTel 追踪 + Grafana 告警（自托管 LGTM） | P1 | ❌ | ✅ | 完整版，F13 |
| 数据治理 | market DDD 分层与循环解耦 | market_insight/api 抽层 + 循环依赖解耦 | P2 | ❌ | ✅ | 完整版，F14 |

> **MVP 范围说明**：F1~F11 全部 P0 且 MVP ✅，N1/N2 为治理/合规类需求一并纳入 MVP（对齐高层架构 §6.1）。F12~F14 为完整版范围，本期不展开为 UserStory。

---

## 4. 角色与场景

### 4.1 角色清单

> 对齐高层架构 §2.1 核心角色关注点（5 角色）+ §2.2 痛点 P1 中出现的「架构治理者」。

| 角色 | 业务身份 | 主要操作 | 核心关注点 |
| --- | --- | --- | --- |
| 甲方决策者 | 平台所有者 / 研究主管 | 产业全景大屏审阅、趋势判断、宏观研判结论复核 | 产业洞察结论的可信度与数据来源可追溯 |
| 量化研究员 | 最终用户 A（量化研究员 / 策略分析师） | 因子研究、回测、模拟交易、告警配置 | 因子/回测结果可信、研究效率 |
| 产业数据分析师 | 最终用户 B（产业数据分析师） | 牛肉数据钻取、PSD 平衡表、宏观图表、期货升贴水 | 数据完整性、跨源对比、图表交互体验 |
| 运维 SRE | 受影响方（平台运维） | 爬虫调度、断点续采、监控告警、健康检查 | 采集稳定性、可观测、异常快速定位 |
| 数据合规责任人 | 受影响方（合规/数据来源方） | 数据源许可审查、来源标注核对 | 数据许可边界、数据主权（USDA/yfinance） |
| 架构治理者 | 后端研发 / 架构治理 | 双轨端点计数复查、跨模块门禁治理、ADR 分类表维护 | 双轨架构不漂移、技术债只减不增 |

### 4.2 关键场景清单

| 编号 | 角色 | 触发条件 | 期望结果 | 频率（日均 / QPS） |
| --- | --- | --- | --- | --- |
| SC-1 | 运维 SRE | 定时任务或手动触发多国牛肉数据采集 | 各源数据成功采集入库，断点续采生效，失败源不影响其他源 | 每日定时 + 按需手动 |
| SC-2 | 运维 SRE | 采集异常或需查看采集状态 | 控制台展示任务状态/日志/PID，可手动触发 fetch-all | 低频（按需） |
| SC-3 | 运维 SRE | USDA PSD 数据更新周期到达 | psd_raw 拉取 11 国数据并记录拉取日志 | 每日/每周定时 |
| SC-4 | 产业数据分析师 | 查看某国供需平衡表 / 中国成本效益 | 平衡表 11 国切换展示，中国 4 段公式表呈现，来源标注 | 查询类（中频） |
| SC-5 | 甲方决策者 | 打开产业全景大屏审阅四大维度 | 一屏呈现供需/价格/进口/宏观，每指标来源可追溯，降级 `--` 不阻塞 | 低频（审阅） |
| SC-6 | 产业数据分析师 | 钻取单源时间序列 / 多源对比 | 单源时间序列 + 图表四件套（放大/PNG/CSV/切换），多源对比看板 | 查询类（中频） |
| SC-7 | 量化研究员 | 研究因子（builtin/alpha101/alpha191/custom） | 因子流水线 + Alphalens 分析（IC/分层收益/Tear Sheet） | 中频（研究） |
| SC-8 | 量化研究员 | 运行策略回测 | Backtrader 回测报告 + 收益分析 | 中频（研究） |
| SC-9 | 量化研究员 | 配置模拟交易与告警 | paper trade 运行 + 6 种运算符告警触发通知 | 中频（模拟交易） |
| SC-10 | 产业数据分析师 | 查看行情与期货升贴水 | 行情数据 + 期货升贴水 + 宏观关联指标展示 | 查询类（中频） |
| SC-11 | 产业数据分析师 / 决策者 | 运行 CPI 预测与全球宏观分析 | hybrid 预测结果 + 对比基准 + 差异预警 | 每周刷新 |
| SC-12 | 运维 SRE / 管理员 | 配置 IAM / 字段权限 / 调度 / 健康检查 | 角色权限生效、调度运行、健康检查通过 | 低频（管理） |
| SC-13 | 数据合规责任人 | 核对数据源许可与来源标注 | 核心数据源许可/来源标注 100% 清单化，来源标注在 UI 可见 | 每季复查 |
| SC-14 | 架构治理者 | 季度复查端点计数变化 | 双轨分类表更新，计数偏差 >10% 告警，门禁 0 FAIL / WARN 不增 | 每季 |

---

## 5. 用户旅程（UserStory）

> 14 条 UserStory，覆盖 G3 冻结的 MVP 范围（F1~F11 + N1/N2）。每条按 7 小节（业务场景 / 业务流程 / UE 原型 / 业务逻辑 / 数据描述 / 验收标准 / 外部集成接口）展开。

### 5.1 US-1：多源牛肉数据采集与断点续采

> 对应功能项：F1（多国数据源采集）+ F2（调度与断点续采）｜主角色：运维 SRE

#### 5.1.1 业务场景

- **视角**：运维 SRE
- **描述逻辑**：运维 SRE 需要持续获取 US/CA/NZ/MX/BR/AR/EU 等多国牛肉产业链数据（14 源 280+ 表）作为平衡表、量化与宏观分析的数据底座。数据源更新周期各异（日/周），部分大表（如 usa nass_cattle_data 42 万行、brazil cepea_precos 3.5 万行）拉取耗时长、易中断。运维依赖系统定时调度自动采集，并在中断/限流（HTTP 429）时通过 checkpoint 断点续采，确保数据不丢、不重复。

#### 5.1.2 业务流程

- **视角**：用户
- **描述方式**（Given / When / Then）：
  - **Given** 采集任务已按 APScheduler 配置定时注册，目标数据源 adapter/collector 已就绪
  - **When** 到达调度时间或运维手动触发采集
  - **Then** 系统逐源执行采集，成功的源数据写入对应业务库；遇到 HTTP 429 限流时按 `nextAccessTime` 退避重试；遇到中断时记录 checkpoint，下次从断点继续；采集成功后发布 CRAWL_COMPLETED 事件驱动归一化与读模型刷新

#### 5.1.3 UE 原型

- 采集执行无独立前端页面，运维通过「采集控制台」（见 US-2）观察；US-1 侧重系统侧采集与续采行为。核心可观测点为控制台数据源卡片的「定时/手动触发、目标 DB、限流提示」与日志区。

#### 5.1.4 业务逻辑

- **视角**：业务系统
- **描述方式**（时序）：
  1. 调度器（APScheduler）触发或运维触发采集任务；
  2. BaseCollector 调用对应 adapter 拉取外部数据源；
  3. adapter 内统一限流重试（429→nextAccessTime 退避）与幂等去重；
  4. 每次成功写入后更新 checkpoint 表（fetch_state）；
  5. 单个源失败 try/except 静默，不影响其他 adapter；
  6. 采集成功后防御性 publish(CRAWL_COMPLETED)，由 crawler/events.py::handle_crawl_completed 消费（试点阶段仅日志+指标）。

#### 5.1.5 数据描述

- 核心数据流转：外部数据源 → adapter（分页/限流/去重）→ collector.\_fetch_external → 对应业务库（cattle_usa.db / cattle_brazil.db / cattle_europe.db / cattle_climate.db 等）→ checkpoint（crawl_checkpoint / fetch_state）→ 发布 CRAWL_COMPLETED 事件。
- 关键数据实体：采集任务、数据源配置、checkpoint 进度、采集日志、CRAWL_COMPLETED 事件。

#### 5.1.6 验收标准 AC

- **AC-1（正常路径）**：Given 数据源已配置且网络可达，When 定时任务触发采集，Then 目标数据源数据成功写入对应业务库，采集日志记录 pulled_at/status/records_count。
- **AC-2（限流重试）**：Given 数据源返回 HTTP 429 且响应含 nextAccessTime，When 采集执行，Then 系统按 nextAccessTime 退避后自动重试，重试成功后数据入库。
- **AC-3（断点续采）**：Given 某大表采集过程中断，When 下次采集启动，Then 系统从 checkpoint 记录位置续采，不重复拉取已完成数据。
- **AC-4（单源失败隔离）**：Given 多源并行采集中某一源异常，When 该源失败，Then 其余源采集不受影响，失败源记录错误日志并可下次重试。
- **AC-5（事件发布）**：Given 采集成功，When 采集完成，Then 系统发布 CRAWL_COMPLETED 事件，事件总线计数指标（Prometheus）增加。
- **AC-6（幂等去重）**：Given 数据源存在重复数据，When 采集执行，Then 通过 UNIQUE 约束 + INSERT OR REPLACE / ON CONFLICT 去重，不产生重复行。

#### 5.1.7 外部集成接口

- **USDA FAS PSD API / Agridata API / yfinance / StatCan / SIAP / Eurostat**：多国数据源，HTTPS REST 或 Python SDK 同步拉取，需处理限流（429）、断点续采、代理与本地存储。
- **APScheduler**：定时调度，主调度（爬虫/健康检查/数据清理/日报/备份/量化告警）。
- **core/events 事件总线**：CRAWL_COMPLETED 事件发布（ADR-025/026）。

---

### 5.2 US-2：采集控制台管理

> 对应功能项：F3（采集控制台）｜主角色：运维 SRE

#### 5.2.1 业务场景

- **视角**：运维 SRE
- **描述逻辑**：运维 SRE 需要统一查看多国采集任务、手动触发采集、排查异常。当某源数据缺失或需要即时刷新时，运维打开爬虫控制台，查看各数据源卡片（定时/手动触发、目标 DB、限流提示），手动触发 fetch-all，并通过日志/状态/PID 管理爬虫进程。

#### 5.2.2 业务流程

- **视角**：用户
- **描述方式**（Given / When / Then）：
  - **Given** 运维已登录管理运维端，爬虫控制台已加载数据源卡片列表
  - **When** 运维点击某数据源卡片的手动触发按钮（或触发 fetch-all）
  - **Then** 系统调用对应采集端点执行采集，控制台实时展示任务状态与日志；运维可查看爬虫进程 PID，并可停止/查看状态

#### 5.2.3 UE 原型

- 爬虫控制台页面：数据源卡片（分源展示，如 Agridata / B3 / CFTC COT 等，含定时+手动触发、目标 DB、限流提示）；任务状态/日志区；PID 管理操作（启动/停止/状态）。

#### 5.2.4 业务逻辑

- **视角**：业务系统
- **描述方式**（时序）：
  1. 控制台加载数据源卡片（复用 CATTLE_GLOBAL_CARDS 注册表，含 targetDb、source_name、order）；
  2. 运维触发 fetch-all / 单源触发 → 后端调用对应 fetch 端点；
  3. collector 执行采集（见 US-1），返回状态；
  4. 控制台通过日志接口/状态接口轮询展示进度；
  5. PID 管理通过 beef_crawler CLI / 爬虫进程管理完成（--start/--stop/--status）。

#### 5.2.5 数据描述

- 核心数据流转：控制台触发 → `POST /api/v1/cattle-global/fetch/{source}` → collector 执行 → 业务库 + checkpoint + 日志 → 控制台状态展示。
- 关键数据实体：数据源卡片配置、采集任务状态、采集日志、PID。

#### 5.2.6 验收标准 AC

- **AC-1（正常路径）**：Given 运维打开爬虫控制台，When 点击某数据源手动触发，Then 该源采集执行，控制台展示运行状态与日志。
- **AC-2（fetch-all）**：Given 多个数据源已配置，When 运维触发 fetch-all，Then 所有已配置源依次执行，失败源记录错误且不影响其余源。
- **AC-3（状态查询）**：Given 爬虫进程正在运行，When 运维查询状态，Then 系统返回进程 PID 与运行状态。
- **AC-4（异常路径）**：Given 数据源采集失败，When 运维查看日志，Then 日志展示失败原因（含限流/网络/数据异常），且控制台不崩溃。
- **AC-5（权限）**：Given 非授权用户访问控制台，When 发起触发请求，Then 系统拒绝（需运维/管理员权限，见 US-12）。

#### 5.2.7 外部集成接口

- **采集 fetch 端点**：`POST /api/v1/cattle-global/fetch/{source}`（DDD crawler/cattle_global）。
- **beef_crawler CLI**：PID 管理（--start/--stop/--status）。
- **Supabase BaaS**：身份认证与权限校验。

---

### 5.3 US-3：USDA PSD 拉取与存储

> 对应功能项：F4（PSD 拉取与存储）｜主角色：运维 SRE

#### 5.3.1 业务场景

- **视角**：运维 SRE
- **描述逻辑**：运维需定期从 USDA FAS PSD API 拉取全球供需平衡原始数据（11 国，psd_raw），作为 PSD v2 平衡表的数据基础。数据按 market_year 周期性更新，拉取后需记录拉取日志（pulled_at/status/records_count/error_message），便于追溯与排查。

#### 5.3.2 业务流程

- **视角**：用户
- **描述方式**（Given / When / Then）：
  - **Given** USDA PSD 数据源与目标数据库（global_psd.db）已配置
  - **When** 定时任务触发或运维手动触发 PSD 拉取
  - **Then** 系统拉取 11 国 PSD 原始数据写入 psd_raw，并记录拉取日志（成功/失败状态与记录数）

#### 5.3.3 UE 原型

- 拉取无独立前端页面，通过「采集控制台」的数据源卡片（USDA PSD）触发；拉取结果通过 psd_pull_log 日志接口在控制台展示。

#### 5.3.4 业务逻辑

- **视角**：业务系统
- **描述方式**（时序）：
  1. 调度/手动触发 PSD 拉取；
  2. 调用 USDA FAS PSD API 拉取 11 国数据（country_code US/BR/AR/UY/AU/NZ/EU/IN/MX/RU/CH，见 psd_countries 表）；
  3. 数据写入 psd_raw（3,927 行原始数据）；
  4. 写 psd_pull_log（pulled_at/status/records_count/error_message）；
  5. 解析+派生后供 balance-sheet API 使用（见 US-4）。

#### 5.3.5 数据描述

- 核心数据流转：USDA FAS PSD API → psd_raw（原始）→ 解析+派生 → balance-sheet API → 前端平衡表。
- 关键数据实体：psd_raw（country_code/commodity_code/market_year/attribute/value/unit）、psd_pull_log、psd_countries（11 国）、psd_commodities（牛肉/猪肉）。

#### 5.3.6 验收标准 AC

- **AC-1（正常路径）**：Given USDA PSD API 可访问，When 触发拉取，Then psd_raw 写入 11 国数据，psd_pull_log 记录成功状态与 records_count。
- **AC-2（拉取日志）**：Given 拉取完成，When 查看日志，Then psd_pull_log 含 pulled_at/status/records_count 字段，可追溯每次拉取。
- **AC-3（异常路径）**：Given USDA API 失败或超时，When 拉取执行，Then psd_pull_log 记录 error_message，已存在的历史数据不被覆盖/污染。
- **AC-4（断点续采）**：Given 拉取中断，When 下次拉取，Then 复用 checkpoint 机制续采，避免重复。

#### 5.3.7 外部集成接口

- **USDA FAS PSD API**（apps.fas.usda.gov/psdonline/）：同步拉取，许可条款待核（U-01），断点续采 checkpoint。
- **global_psd.db**（SQLite 5 表）：psd_raw / psd_countries / psd_commodities / psd_pull_log / china_beef_cost_benefit。

---

### 5.4 US-4：11 国供需平衡表查询与展示

> 对应功能项：F5（平衡表查询展示）｜主角色：产业数据分析师

#### 5.4.1 业务场景

- **视角**：产业数据分析师
- **描述逻辑**：分析师需要查看 11 个主要牛肉生产/消费国的供需平衡表（Production/Imports/Exports/Consumption/Ending Stocks），以及中国牛肉成本效益（4 段公式法）。分析师在「全球供需平衡页」切换国别、查看 dataZoom 窗口、读取中国 4 段公式表，用于产业链判断。

#### 5.4.2 业务流程

- **视角**：用户
- **描述方式**（Given / When / Then）：
  - **Given** psd_raw 已拉取并派生完成，分析师进入全球供需平衡页
  - **When** 分析师切换国别 / 查看中国成本效益
  - **Then** 系统展示该国平衡表（五项属性）与中国 4 段公式表，数据标注来源（USDA / 独立计算），图表支持 dataZoom 窗口缩放

#### 5.4.3 UE 原型

- 全球供需平衡页：11 国切换（国家列表）；平衡表（Production/Imports/Exports/Consumption/Ending Stocks 五列）；dataZoom 窗口；中国成本效益区（4 段公式表，独立计算标注）；来源标注。

#### 5.4.4 业务逻辑

- **视角**：业务系统
- **描述方式**（时序）：
  1. 前端调用 balance-sheet 系列端点（11 国列表/单国数据/单国概览）；
  2. 后端从 psd_raw 读取并派生平衡表数据；
  3. 中国独立走 4 段公式 → china_beef_cost_benefit → /china/\* 端点（years/table-data/kpi）；
  4. 返回前端渲染平衡表 + 中国成本效益，标注来源。

#### 5.4.5 数据描述

- 核心数据流转：psd_raw → balance-sheet API（11 国列表/单国数据/状态/日志/单国概览）→ 前端平衡表；中国 4 段公式 → china_beef_cost_benefit → /china/\* → 前端中国成本效益。
- 关键数据实体：psd_raw、psd_countries、china_beef_cost_benefit。

#### 5.4.6 验收标准 AC

- **AC-1（正常路径）**：Given 11 国数据已入库，When 分析师查看某国平衡表，Then 展示该国五项属性（Production/Imports/Exports/Consumption/Ending Stocks）。
- **AC-2（国别切换）**：Given 分析师切换国别，When 选择另一国，Then 平衡表数据随国别切换刷新，来源标注正确。
- **AC-3（中国成本效益）**：Given 中国 4 段公式数据已计算，When 查看中国成本效益，Then 展示 years/table-data/kpi，标注「独立计算，不依赖 USDA」。
- **AC-4（dataZoom）**：Given 时间序列较长，When 拖拽 dataZoom 窗口，Then 图表按窗口缩放展示。
- **AC-5（异常路径）**：Given 某国 psd_raw 无数据，When 查看该国，Then 系统优雅降级（展示空态/降级 `--`），不崩溃、不误导。

#### 5.4.7 外部集成接口

- **balance-sheet 系列端点 + china 系列端点**（后端内部，消费 psd_raw）。
- **USDA FAS PSD API**（数据上游，见 US-3）。

---

### 5.5 US-5：产业全景大屏审阅

> 对应功能项：F5/F9/F10 的聚合呈现（§6.4 页面）｜主角色：甲方决策者

#### 5.5.1 业务场景

- **视角**：甲方决策者（平台所有者 / 研究主管）
- **描述逻辑**：决策者需要在一屏内快速掌握全球牛肉产业链四大维度（全球供需平衡、活牛价格指数、中国进口分析、宏观关联指标），并据此做趋势判断。所有卡片/图表/气泡可点击跳转，每个指标必须标注数据来源（USDA/牧集/海关），同指标不同来源不可混用。

#### 5.5.2 业务流程

- **视角**：用户
- **描述方式**（Given / When / Then）：
  - **Given** 决策者进入 `/dashboard/console` 首页
  - **When** 大屏加载各维度数据
  - **Then** 一屏呈现四大维度（KPI 指标条 5 卡 + 主视觉三图 + 详情区），每指标标注来源；点击卡片/图表跳转到对应详情页；任一 KPI 失败时该卡显示降级 `--` 不影响其他卡

#### 5.5.3 UE 原型

- 产业全景大屏（3 行布局）：Row1 KPI 指标条 5 卡（产量/贸易/进口/CPI 预测/价格，各含来源+同比+跳转）；Row2 主视觉（左 22% 价格走势 5 国折线、中 50% 全球产业地图 15 国气泡[大小=产量、颜色=涨跌]、右 22% 宏观三指标 BDI/CME/CPI）；Row3 详情（供需平衡摘要 Top6 产消国 / 中国进口分析 / 快捷导航）。页面高约 720px 不滚动。

#### 5.5.4 业务逻辑

- **视角**：业务系统
- **描述方式**（时序）：
  1. 前端懒加载各维度图表；
  2. KPI 分别调用 `GET /cattle-global/wasde/data`、`/balance-sheet/countries`、`/market-data/macro`、`/macro-analysis/report`、牧集；
  3. 地图调用 `GET /api/v1/dashboard/console-summary`（15 国气泡）；
  4. 任一 KPI 失败 → 该卡降级 `--`，不影响其他卡渲染。

#### 5.5.5 数据描述

- 核心数据流转：多后端摘要 API（balance-sheet / cattle-global / market-data / macro-analysis / dashboard/console-summary）→ 前端懒加载图表 → 大屏呈现。
- 关键数据实体：KPI 指标卡（含来源/同比/跳转）、15 国气泡（iso_code/production/price_trend_pct/lat/lng）。

#### 5.5.6 验收标准 AC

- **AC-1（正常路径）**：Given 决策者进入大屏，When 各数据源正常，Then 四大维度一屏呈现（720px 不滚动），每指标标注来源。
- **AC-2（来源标注）**：Given 同指标存在多来源，When 大屏展示，Then 该指标标注唯一来源（USDA/牧集/海关），同指标不同来源不混用。
- **AC-3（点击跳转）**：Given 卡片/图表/气泡可点击，When 决策者点击，Then 跳转到对应详情页。
- **AC-4（降级）**：Given 某 KPI 数据源失败，When 大屏加载，Then 该卡显示 `--`，其余卡正常展示。
- **AC-5（异常路径）**：Given 地图接口超时，When 大屏加载，Then 地图区降级展示，不影响 Row1/Row3 渲染。

#### 5.5.7 外部集成接口

- **后端摘要 API**：`GET /cattle-global/wasde/data`、`/balance-sheet/countries`、`/market-data/macro`、`/macro-analysis/report`、`GET /api/v1/dashboard/console-summary`。
- **牧集**（第三方数据，KPI 之一，来源标注）。

---

### 5.6 US-6：牛肉数据钻取与多源对比

> 对应功能项：F1（数据消费端）｜主角色：产业数据分析师

#### 5.6.1 业务场景

- **视角**：产业数据分析师
- **描述逻辑**：分析师需要钻取 14 个 Cattle Global 数据源中的单源时间序列，并与多源核心指标并排对比。分析师在「牛肉数据钻取页」选择数据源与表，查看时间序列，并使用图表四件套（放大 85%、PNG 下载、CSV 下载、图表↔表格切换）。

#### 5.6.2 业务流程

- **视角**：用户
- **描述方式**（Given / When / Then）：
  - **Given** 分析师进入牛肉数据钻取页
  - **When** 选择数据源 → 表 → 查看时间序列 / 打开多源对比看板
  - **Then** 系统渲染单源时间序列（复用 LazyChart）或多源对比看板，支持图表四件套交互

#### 5.6.3 UE 原型

- 牛肉数据钻取页：源选择（分组筛选）；表选择；单源时间序列图（LazyChart）；图表交互四件套（放大弹窗 85%、PNG、CSV、图表表格切换）；多源对比看板（14 源核心指标并排）。

#### 5.6.4 业务逻辑

- **视角**：业务系统
- **描述方式**（时序）：
  1. 前端点源 → tables 接口 → schema 接口；
  2. 前端识别 date/time + numeric 列；
  3. data 接口（pageSize=500）返回数据；
  4. 组装 ECharts option → LazyChart 渲染；
  5. 图表四件套：放大弹窗（85%）、PNG/CSV 导出、图表↔表格切换。

#### 5.6.5 数据描述

- 核心数据流转：点源 → `GET /api/v1/cattle-global/data/{source}/{table}` + `/schema` → 前端识别列 → data 接口（pageSize=500）→ ECharts option → LazyChart。
- 关键数据实体：数据源（14 源 280+ 表）、表 schema、时间序列数据。

#### 5.6.6 验收标准 AC

- **AC-1（正常路径）**：Given 分析师选择数据源与表，When 请求数据，Then 单源时间序列渲染成功。
- **AC-2（四件套）**：Given 图表已渲染，When 用户操作，Then 放大弹窗（85%）、PNG 下载、CSV 下载、图表↔表格切换均可用。
- **AC-3（多源对比）**：Given 多源核心指标已抽象，When 打开对比看板，Then 14 源核心指标并排展示。
- **AC-4（性能）**：Given 单源钻取请求，When 数据返回，Then 响应 P99 ≤ 500ms（对齐 V3）。
- **AC-5（异常路径）**：Given 大表（如 nass_cattle_data 42 万行）查询，When 请求超限，Then 走服务端聚合/分页（pageSize=500），前端不卡死。
- **AC-6（空态）**：Given 某源无数据，When 查看，Then 展示空态骨架，不崩溃。

#### 5.6.7 外部集成接口

- **API**：`GET /api/v1/cattle-global/data/{source}/{table}` + `/schema`（双轨：DDD + Legacy 混调，ADR-029）。
- **ECharts / LazyChart**：前端图表渲染。

---

### 5.7 US-7：量化因子研究与 Alphalens 分析

> 对应功能项：F6（因子研究与分析）｜主角色：量化研究员

#### 5.7.1 业务场景

- **视角**：量化研究员
- **描述逻辑**：研究员需要研究量化因子（builtin/alpha101/alpha191/custom），并对因子进行 Alphalens 分析（IC、分层收益、Tear Sheet）以评估因子有效性。研究员在「量化研究页」搭建因子流水线，运行分析，查看报告。

#### 5.7.2 业务流程

- **视角**：用户
- **描述方式**（Given / When / Then）：
  - **Given** 研究员进入量化研究页，因子数据源已就绪
  - **When** 选择因子（builtin/alpha101/alpha191/custom）并运行 Alphalens 分析
  - **Then** 系统生成因子序列并输出 Alphalens 报告（IC/分层收益/Tear Sheet），可导出 PDF

#### 5.7.3 UE 原型

- 量化研究页：因子流水线（因子选择 + 参数）；Alphalens 分析结果（IC 图、分层收益、Tear Sheet）；PDF 导出按钮。

#### 5.7.4 业务逻辑

- **视角**：业务系统
- **描述方式**（时序）：
  1. 研究员选择因子类型与参数；
  2. FactorService 运行因子流水线（real_factor_series / tear_sheet / multi_factor / correlation）；
  3. Alphalens 引擎计算 IC / 分层收益 / Tear Sheet；
  4. 返回分析结果，支持 PDF 导出。

#### 5.7.5 数据描述

- 核心数据流转：因子参数 → FactorService → Alphalens 引擎 → 因子序列 + 分析报告 → 前端展示。
- 关键数据实体：因子定义（builtin/alpha101/alpha191/custom）、因子序列、IC/分层收益/Tear Sheet 结果。

#### 5.7.6 验收标准 AC

- **AC-1（正常路径）**：Given 研究员选择 builtin 因子并运行，When 分析完成，Then 展示 IC/分层收益/Tear Sheet 报告。
- **AC-2（因子类型）**：Given 选择 alpha101/alpha191/custom 因子，When 运行，Then 对应因子流水线正确执行。
- **AC-3（PDF 导出）**：Given 分析报告已生成，When 点击导出，Then 生成 PDF 文件。
- **AC-4（异常路径）**：Given 因子数据不足或计算失败，When 运行，Then 系统返回结构化错误（BizError→ErrorResponse），不崩溃。
- **AC-5（性能）**：Given 因子分析请求，When 执行，Then 核心查询接口 P95 ≤ 500ms（长耗时计算允许异步/进度提示）。

#### 5.7.7 外部集成接口

- **Alphalens 引擎**（开源）：IC/分层收益/Tear Sheet。
- **数据源**：xtquant/akshare/tushare（EasyXT 统一接口）。

---

### 5.8 US-8：回测与收益分析

> 对应功能项：F7（回测与收益分析）｜主角色：量化研究员

#### 5.8.1 业务场景

- **视角**：量化研究员
- **描述逻辑**：研究员需要对策略进行历史回测，评估收益与风险。研究员在「量化研究页」配置回测参数（标的、周期、策略），运行 Backtrader 回测，查看回测报告与收益分析。

#### 5.8.2 业务流程

- **视角**：用户
- **描述方式**（Given / When / Then）：
  - **Given** 研究员进入量化研究页，策略与数据源已就绪
  - **When** 配置回测参数并运行回测
  - **Then** 系统执行 Backtrader 回测，输出回测报告（收益曲线/指标/交易明细）与收益分析

#### 5.8.3 UE 原型

- 量化研究页 - 回测区：回测参数表单（标的/周期/策略/资金）；回测报告（收益曲线、指标、交易明细）；收益分析（年化/回撤/夏普等）。

#### 5.8.4 业务逻辑

- **视角**：业务系统
- **描述方式**（时序）：
  1. 研究员配置回测参数；
  2. Backtrader 引擎加载数据，执行回测；
  3. 计算收益指标（年化收益/最大回撤/夏普比率等）；
  4. 结果持久化（quant_backtests），返回回测报告。

#### 5.8.5 数据描述

- 核心数据流转：回测参数 → Backtrader 引擎 → 回测结果 → quant_backtests（ORM）→ 前端回测报告。
- 关键数据实体：quant_strategies、quant_backtests、回测指标、交易明细。

#### 5.8.6 验收标准 AC

- **AC-1（正常路径）**：Given 研究员配置回测参数并运行，When 回测完成，Then 展示回测报告（收益曲线/指标/交易明细）。
- **AC-2（收益分析）**：Given 回测完成，When 查看收益分析，Then 展示年化收益/最大回撤/夏普比率等指标。
- **AC-3（持久化）**：Given 回测完成，When 刷新页面，Then 回测记录可从 quant_backtests 加载，不丢失。
- **AC-4（异常路径）**：Given 数据不足或参数非法，When 运行回测，Then 返回结构化错误提示，不崩溃。
- **AC-5（性能）**：Given 长时间回测，When 执行，Then 允许异步执行与进度提示，不阻塞前端。

#### 5.8.7 外部集成接口

- **Backtrader 引擎**（开源）：回测/指标/收益分析。
- **数据源**：xtquant/akshare/tushare（EasyXT）。

---

### 5.9 US-9：模拟交易与告警

> 对应功能项：F8（模拟交易与告警）｜主角色：量化研究员

#### 5.9.1 业务场景

- **视角**：量化研究员
- **描述逻辑**：研究员需要对策略进行模拟交易（paper trade），并配置告警规则（6 种运算符），当条件满足时通过邮件/企业微信/SMS（预留）接收通知，用于验证策略与及时响应市场变化。

#### 5.9.2 业务流程

- **视角**：用户
- **描述方式**（Given / When / Then）：
  - **Given** 研究员进入量化研究页 - 模拟交易区
  - **When** 启动 paper trade 并配置告警（运算符 + 阈值 + 通知渠道）
  - **Then** 系统运行模拟交易，当行情满足告警条件时触发通知（邮件/企业微信/SMS 预留）

#### 5.9.3 UE 原型

- 量化研究页 - 模拟交易区：paper trade 启动/状态；告警配置表单（指标 + 6 种运算符 + 阈值 + 渠道）；告警记录列表。

#### 5.9.4 业务逻辑

- **视角**：业务系统
- **描述方式**（时序）：
  1. 研究员启动 paper trade；
  2. AlertService（8 方法）注册告警规则（6 种运算符）；
  3. 定时/事件检查行情是否满足告警条件；
  4. 命中则通过通知渠道（邮件/企业微信/SMS 预留）发送通知；
  5. 告警记录持久化（quant_alerts）。

#### 5.9.5 数据描述

- 核心数据流转：告警配置 → AlertService → 行情检查 → 通知渠道 → quant_alerts 记录。
- 关键数据实体：paper_trade、quant_alerts、告警规则（6 种运算符）、通知渠道（邮件/企业微信/SMS 预留）。

#### 5.9.6 验收标准 AC

- **AC-1（正常路径）**：Given 研究员启动 paper trade，When 运行，Then 模拟交易正常执行，持仓/成交可见。
- **AC-2（告警配置）**：Given 配置 6 种运算符告警，When 行情满足条件，Then 触发通知（邮件/企业微信/SMS 预留）。
- **AC-3（告警持久化）**：Given 告警触发，When 查看告警记录，Then quant_alerts 记录完整（时间/条件/结果）。
- **AC-4（异常路径）**：Given 通知渠道不可用，When 告警触发，Then 系统记录失败日志，不中断模拟交易。
- **AC-5（权限）**：Given 非授权用户操作告警，When 请求，Then 拒绝（需研究员权限，见 US-12）。

#### 5.9.7 外部集成接口

- **AlertService**（后端）：6 种运算符，邮件/企业微信/SMS（预留）。
- **EasyXT TradeAPI**：模拟交易接口（买卖/撤单/持仓）。
- **通知渠道**：邮件 / 企业微信 / SMS（预留）。

---

### 5.10 US-10：市场行情与期货升贴水

> 对应功能项：F9（行情与期货升贴水）｜主角色：产业数据分析师（兼量化研究员）

#### 5.10.1 业务场景

- **视角**：产业数据分析师 / 量化研究员
- **描述逻辑**：分析师需要查看市场行情数据、期货升贴水及宏观关联指标，用于判断现货与期货价差、市场情绪。分析师在「市场行情」模块查看行情数据与期货升贴水，并结合宏观关联指标分析。

#### 5.10.2 业务流程

- **视角**：用户
- **描述方式**（Given / When / Then）：
  - **Given** 分析师进入市场行情模块
  - **When** 查看行情数据 / 期货升贴水 / 宏观关联指标
  - **Then** 系统展示对应数据与图表，支持时间范围选择与 dataZoom

#### 5.10.3 UE 原型

- 市场行情页：行情数据图表；期货升贴水图（现货 vs 期货价差）；宏观关联指标（BDI/CME/CPI 等）；时间范围选择 + dataZoom。

#### 5.10.4 业务逻辑

- **视角**：业务系统
- **描述方式**（时序）：
  1. 前端调用行情/期货升贴水/宏观关联端点（双轨：DDD `/market-data/prices` 与 Legacy `/market-data` 混调，ADR-029）；
  2. 后端返回行情数据、升贴水计算值、宏观关联指标；
  3. 前端渲染图表（涨跌配色：红涨绿跌）。

#### 5.10.5 数据描述

- 核心数据流转：行情端点 → 行情数据 / 期货升贴水 / 宏观关联指标 → 前端图表。
- 关键数据实体：行情数据、期货升贴水、宏观关联指标（BDI/CME/CPI）。

#### 5.10.6 验收标准 AC

- **AC-1（正常路径）**：Given 分析师查看行情数据，When 请求，Then 展示行情时间序列。
- **AC-2（升贴水）**：Given 现货与期货数据就绪，When 查看升贴水，Then 展示升贴水（现货-期货）走势。
- **AC-3（宏观关联）**：Given 宏观关联指标可获取，When 查看，Then 展示 BDI/CME/CPI 等关联指标。
- **AC-4（涨跌配色）**：Given 展示涨跌，When 渲染，Then 红涨（up→error）绿跌（down→success）全站统一。
- **AC-5（异常路径）**：Given 某指标无数据，When 查看，Then 降级 `--`，不崩溃。

#### 5.10.7 外部集成接口

- **双轨行情端点**：DDD `/api/v1/market-data/prices` + Legacy `/api/v1/market-data`（ADR-029 混调）。
- **量化引擎（EasyXT）**：行情数据源。

---

### 5.11 US-11：宏观分析（CPI 预测 hybrid + 全球宏观）

> 对应功能项：F10（CPI 预测与全球宏观）｜主角色：产业数据分析师 / 甲方决策者

#### 5.11.1 业务场景

- **视角**：产业数据分析师 / 甲方决策者
- **描述逻辑**：分析师/决策者需要 CPI 预测（hybrid 模式：逐子项先 SARIMAX，收敛失败→Holt-Winters 兜底）与全球宏观分析，用于通胀与宏观研判。分析师在「宏观分析页」运行预测，查看 hybrid 结果、对比基准与差异预警。

#### 5.11.2 业务流程

- **视角**：用户
- **描述方式**（Given / When / Then）：
  - **Given** 分析师进入宏观分析页，CPI 数据已就绪
  - **When** 运行 CPI 预测（hybrid 模式）
  - **Then** 系统逐子项先 SARIMAX、失败项 HW 兜底，输出预测结果，展示对比基准与差异预警（差异 >10% 警告）

#### 5.11.3 UE 原型

- 宏观分析页：CPI 预测区（hybrid 模式结果 + 模型类型标注）；对比基准（加总 vs 基准）；差异预警（≤5% 绿 / 5~10% 黄 / >10% 橙红+⚠️）；全球宏观图表。

#### 5.11.4 业务逻辑

- **视角**：业务系统
- **描述方式**（时序）：
  1. 分析师触发 CPI 预测；
  2. 引擎逐子项执行 SARIMAX，收敛失败→Holt-Winters 兜底（train_sub_models_hybrid 返回 models + model_types）；
  3. 加权合成统一走 sub_synthesis_forecast()；
  4. 输出预测结果 + 对比基准（topDownTotalForecast vs bottomUp），计算 diff/diff%；
  5. 差异 >10% 展示警告样式。

#### 5.11.5 数据描述

- 核心数据流转：CPI 数据 → hybrid 引擎（SARIMAX 优先 + HW 兜底）→ 预测结果 + 对比基准 → 前端展示（差异预警）。
- 关键数据实体：sub_synthesis/sub_exog/staged、model_types 字典、topDownTotalForecast/bottomUp、差异阈值（10%）。

#### 5.11.6 验收标准 AC

- **AC-1（正常路径）**：Given CPI 数据就绪，When 运行 hybrid 预测，Then 输出预测结果，SARIMAX 可收敛子项优先、失败项 HW 兜底。
- **AC-2（对比基准）**：Given 预测完成，When 查看对比，Then 展示「加总 vs 基准」两独立值及 diff/diff%。
- **AC-3（差异预警）**：Given 差异超阈值，When 渲染，Then 差异 >10% 展示橙红+⚠️ 警告样式（≤5% 绿 / 5~10% 黄）。
- **AC-4（异常路径）**：Given 某子项 SARIMAX 收敛失败且 HW 也失败，When 预测，Then 记录错误并跳过该项，不影响整体预测（可降级）。
- **AC-5（性能）**：Given CPI 预测计算耗时较长，When 执行，Then 允许异步执行与进度提示，不阻塞前端。

#### 5.11.7 外部集成接口

- **宏观分析引擎**（后端）：SARIMAX + Holt-Winters hybrid（train_sub_models_hybrid / sub_synthesis_forecast）。
- **市场数据/宏观指标**：CPI、BDI、CME 等数据源。

---

### 5.12 US-12：平台治理（IAM / 字段权限 / 调度 / 监控）

> 对应功能项：F11（身份/权限/调度/监控）｜主角色：运维 SRE / 管理员

#### 5.12.1 业务场景

- **视角**：运维 SRE / 管理员
- **描述逻辑**：管理员需要配置用户/角色/字段权限（IAM）、管理 APScheduler 调度任务、查看系统健康检查与慢请求告警。管理员在「系统管理」页配置角色与字段权限，在「监控面板」查看健康检查与 Prometheus 指标。

#### 5.12.2 业务流程

- **视角**：用户
- **描述方式**（Given / When / Then）：
  - **Given** 管理员进入系统管理 / 监控面板
  - **When** 配置角色权限、字段权限、调度任务，或查看健康检查
  - **Then** 系统生效对应权限（字段级隔离）、调度任务运行、健康检查通过，慢请求（>1s/5s/10s）触发告警

#### 5.12.3 UE 原型

- 系统管理页：IAM 用户/角色配置；字段权限配置；APScheduler 调度管理。
- 监控面板：健康检查（实时刷新）；Prometheus 指标；慢请求告警（>1s/5s/10s）。

#### 5.12.4 业务逻辑

- **视角**：业务系统
- **描述方式**（时序）：
  1. 管理员配置角色与字段权限 → IAM 域（DDD）持久化；
  2. 认证请求经 AuthMiddleware（Supabase，三层降级 HS256→ES256→Admin API）；
  3. 字段权限在数据返回时做字段级隔离（useFieldPerm）；
  4. APScheduler 管理定时任务（爬虫/健康检查/数据清理/日报/备份/量化告警）；
  5. Prometheus 采集指标，慢请求告警（>1s/5s/10s）。

#### 5.12.5 数据描述

- 核心数据流转：权限配置 → IAM（Supabase）→ 字段级隔离 → 数据返回；调度任务 → APScheduler → 任务执行；指标 → Prometheus → 监控面板。
- 关键数据实体：用户/角色/字段权限、调度任务、健康检查结果、Prometheus 指标。

#### 5.12.6 验收标准 AC

- **AC-1（正常路径）**：Given 管理员配置角色与字段权限，When 生效，Then 对应用户只能访问授权字段（字段级隔离）。
- **AC-2（认证降级）**：Given Supabase 认证异常，When 请求，Then 按三层降级（HS256→ES256→Admin API）处理，降级过程不泄露敏感信息。
- **AC-3（调度管理）**：Given 管理员配置调度任务，When 到点，Then APScheduler 触发任务并记录日志。
- **AC-4（健康检查）**：Given 系统运行，When 查看健康检查，Then 展示各服务健康状态，异常可定位。
- **AC-5（慢请求告警）**：Given 请求耗时 >1s/5s/10s，When 发生，Then 触发慢请求告警（Prometheus 指标）。
- **AC-6（异常路径）**：Given 非授权用户越权访问，When 请求，Then 拒绝并返回结构化错误（BizError→ErrorResponse）。

#### 5.12.7 外部集成接口

- **Supabase BaaS**：认证/用户/字段权限（JWT，三层降级）。
- **APScheduler**：主调度。
- **Prometheus**：指标采集（补 Grafana 告警属完整版 F13）。

---

### 5.13 US-13：数据源来源标注与许可边界清单化

> 对应功能项：N2（数据源来源标注与许可边界清单化）｜主角色：数据合规责任人

#### 5.13.1 业务场景

- **视角**：数据合规责任人
- **描述逻辑**：合规责任人需确保核心数据源（USDA/yfinance/Agridata/StatCan 等）的许可边界与来源标注 100% 可追溯。合规责任人核对各源许可条款（U-01/U-02 待核），维护来源标注清单，确保 UI 上每个指标标注来源（USDA/牧集/海关）。

#### 5.13.2 业务流程

- **视角**：用户
- **描述方式**（Given / When / Then）：
  - **Given** 合规责任人进入数据源清单管理
  - **When** 核对各源许可条款并维护来源标注清单
  - **Then** 核心数据源许可/来源标注 100% 清单化，前端展示的每个指标均标注来源，同指标不同来源不混用

#### 5.13.3 UE 原型

- 数据源清单管理页：数据源列表（来源/许可状态/标注口径/待核项 U-01/U-02）；来源标注配置；前端来源标注展示（各页面指标来源标注）。

#### 5.13.4 业务逻辑

- **视角**：业务系统
- **描述方式**（时序）：
  1. 合规责任人盘点 14 源 280+ 表，核对许可条款；
  2. 维护来源标注清单（USDA/牧集/海关等）；
  3. 前端各页面指标渲染时读取来源标注；
  4. 每季复查许可边界（U-01/U-02）。

#### 5.13.5 数据描述

- 核心数据流转：数据源许可条款 → 来源标注清单 → 前端指标来源标注 → 季度复查。
- 关键数据实体：数据源清单（来源/许可状态/标注口径）、待核项（U-01 USDA、U-02 yfinance）。

#### 5.13.6 验收标准 AC

- **AC-1（正常路径）**：Given 核心数据源已盘点，When 维护来源标注清单，Then 覆盖率达到 100%（对齐 V2）。
- **AC-2（来源标注）**：Given 前端展示某指标，When 渲染，Then 标注来源（USDA/牧集/海关），同指标不同来源不混用。
- **AC-3（待核项）**：Given USDA/yfinance 许可待核，When 清单化，Then 明确标注 U-01/U-02 待核状态，不视为已合规。
- **AC-4（异常路径）**：Given 某源许可不明，When 采集，Then 该源标注「待核」，不用于对外承诺/再分发。

#### 5.13.7 外部集成接口

- **USDA / yfinance / Agridata / StatCan / Eurostat**：许可条款核对（U-01/U-02）。
- **security-architect**：正式法律审查/商用再分发边界（O3，安全设计阶段承接）。

---

### 5.14 US-14：双轨架构治理与端点计数冻结

> 对应功能项：N1（模块化单体双轨架构冻结）｜主角色：架构治理者

#### 5.14.1 业务场景

- **视角**：架构治理者（后端研发 / 架构治理）
- **描述逻辑**：架构治理者需以 ADR-028 权威分类冻结 Legacy 8 子包（814 端点）与 DDD 19 域（4810 端点）边界，防止双轨文档与代码漂移，并按季度复查端点计数变化（偏差 >10% 告警），维持跨模块门禁 0 FAIL / WARN 不增。

#### 5.14.2 业务流程

- **视角**：用户
- **描述方式**（Given / When / Then）：
  - **Given** ADR-028 权威分类表已建立
  - **When** 架构治理者执行季度复查端点计数
  - **Then** 分类表更新，端点计数偏差 ≤10% 不告警，跨模块门禁维持 0 FAIL / 5 WARN 不增，永久保留域（beef/sktime）不进迁移清单

#### 5.14.3 UE 原型

- 架构治理无独立前端页面，通过 CI 门禁 + 架构检查工具（architecture_check --cross-module）输出 + ADR-028 分类表维护。

#### 5.14.4 业务逻辑

- **视角**：业务系统
- **描述方式**（时序）：
  1. 建立 ADR-028 权威分类（永久保留：beef 145、sktime 55；冻结按需迁移：market 158 优先、monitoring 28 次之等）；
  2. 跨模块门禁 architecture_check --cross-module 执行（0 FAIL / 5 WARN）；
  3. 季度复查端点计数（AST 实测），偏差 >10% 告警；
  4. 迁移采用触发式（实质性变更时顺手迁，单端点单 PR）。

#### 5.14.5 数据描述

- 核心数据流转：ADR-028 分类表 → 架构检查门禁 → 端点计数复查 → 分类表更新（>10% 告警）。
- 关键数据实体：Legacy 8 子包（814 端点）、DDD 19 域（4810 端点）、分类表、门禁 WARN 清单（5 条）。

#### 5.14.6 验收标准 AC

- **AC-1（正常路径）**：Given ADR-028 分类表已建立，When 执行架构检查，Then 跨模块门禁 0 FAIL / 5 WARN。
- **AC-2（端点计数冻结）**：Given 季度复查，When 端点计数偏差 ≤10%，Then 不告警，分类表记录复查结果。
- **AC-3（漂移告警）**：Given 端点计数偏差 >10%，When 复查，Then 触发告警并更新分类表（对齐 V1）。
- **AC-4（永久域）**：Given beef/sktime 永久保留域，When 迁移评估，Then 该域不进迁移清单（标记 `# legacy: permanent`）。
- **AC-5（异常路径）**：Given 新越界依赖出现，When 门禁执行，Then 越界 FAIL 被拦截（不新增 WARN）。

#### 5.14.7 外部集成接口

- **architecture_check --cross-module**（门禁工具）。
- **CI（GitHub Actions）**：lint/type/build/test/门禁自动化。
- **ADR-028 分类表**：唯一权威基准。

---

## 6. 非功能性需求

### 6.1 易用性需求

- **操作便利性**：图表交互四件套（放大 85% / PNG / CSV / 图表↔表格切换）一键可达；采集控制台手动触发 fetch-all 一键完成；产业大屏卡片/图表/气泡可点击跳转。
- **UI 一致性**：全站遵循 DESIGN.md v2.1.0 设计系统（暗色优先、4px 基数间距、Tailwind 布局 + SCSS 主题）；涨跌配色全站统一（A 股习惯红涨绿跌）；数据表格行等宽数字 + 涨跌色。
- **引导提示**：空态骨架（无数据时展示占位）；预测/回测长耗时任务提供进度提示；降级策略（任一 KPI 失败显示 `--`）明确可见。
- **错误反馈**：后端统一结构化错误（BizError→ErrorResponse：code/message/detail/request_id）；前端错误提示友好、可定位（request_id）。
- **无障碍支持**：交互元素必须 focus-visible；触摸目标 ≥44px；中文最小字号 12px；数据/代码使用 JetBrains Mono + tabular-nums 等宽对齐。

### 6.2 性能响应需求

> 沿用高层架构 §1.3 价值主张与 D15 已冻结目标值，本阶段不自定新 SLA 承诺。

| 指标 | 目标值 | 说明 |
| --- | --- | --- |
| API P95 时延 | ≤ 500ms（MVP 上线） | 核心数据查询与分析接口 |
| 单源图表钻取响应 | P99 ≤ 500ms | 对齐 V3（高层架构 §6.4 关键交互约束） |
| DB 查询 | P95 < 100ms | 引用 D15 性能目标 |
| 前端 FCP / LCP / INP | ≤1.5s / ≤2.5s / ≤200ms | 完整版上线（F12，MVP 不覆盖） |
| 后端测试覆盖率 | 80%（当前 ~48%） | 完整版上线（V4） |
| SLA | ≥ 99.9% | 引用 D15 |
| 慢请求告警阈值 | >1s / 5s / 10s | 已有（Prometheus 指标） |
| 并发/吞吐 | 单实例 + Supabase 多用户多角色，<5 人团队规模 | 无新增吞吐承诺，沿用现状 |

> **待澄清**：P50/P90 分位值、具体 QPS/TPS 并发上限、数据规模上限未在上游冻结文档中给出基线，本阶段不自行设定，交由 platform-architect / system-architect 在部署与系统设计阶段实测后回填。

### 6.3 操作与环境需求

- **浏览器兼容性**：前端 Vue 3 + Vite，面向现代浏览器（Chromium / Safari / Firefox 近期版本）；暗色主题依赖 `.dark` 选择器。
- **网络环境**：数据采集需访问多国外部数据源（USDA/Agridata/StatCan/Eurostat 等），需代理支持；本地存储优先（金融数据本地化诉求），核心数据不依赖外部订阅。
- **设备规格**：桌面端为主（数据大屏/盯盘场景，暗色优先）；响应式断点 xs~2xl + sidebar-collapse 1180px；移动端表格卡片化。
- **运行环境约束**：Node ≥20.19.0、pnpm ≥8.8.0、Python ≥3.10、Git LFS；FastAPI 8002 + Flask 5000（爬虫独立进程）+ Supabase BaaS；SQLite（开发）/ PostgreSQL（生产）。

### 6.4 安全性需求

> 满足相关安全标准（本节为业务侧安全需求约束，具体安全设计与策略由 security-architect 在安全设计阶段承接）。

#### 6.4.1 安全密码设置

- 账号密码需满足以下强度：**8 位以上大小写字母 + 数字 + 特殊字符**（由 Supabase Auth 认证策略承载，管理员/研究员账号遵循此强度）。

#### 6.4.2 安全软件架构

- 应保证自身结构中各模块的通信安全（模块化单体进程内通信 + 独立部署模式 HTTP 通信均需安全）。
- 应保证组件、用户、资源的认证与访问控制（Supabase JWT 认证 + 字段级权限隔离，三层降级 HS256→ES256→Admin API）。
- 与外部系统交互时应保证接口安全：限制未经许可的接口访问（JWT + IP 限流 120/min）；使用适当的加密与认证手段；限制外部系统可获取的内容；使用安全通讯协议（HTTPS）。

#### 6.4.3 安全设计

- 应提供认证授权功能（Supabase Auth + AuthMiddleware 依赖注入 + 白名单 /health /docs /metrics；字段级权限 useFieldPerm）。

#### 6.4.4 安全开发

- 应对函数入口参数的合法性和准确性进行检查（Pydantic Settings v2 + 请求参数校验）。
- 应进行输入边界检查，限制输入的正确长度和格式（采集日期、回测参数、告警阈值等）。
- 应保证不因代码编写导致高危漏洞（禁提交 .env 与本地 .db；SQLAlchemy 参数化查询防注入）。
- 应在输入输出模块中适当过滤，防范恶意指令与内部信息泄露（统一错误处理不泄露堆栈）。
- 禁止使用未经授权和验证的代码（量化引擎/数据源 SDK 需纳入依赖审计，npm audit）。
- 应保证不存在可绕行安全机制的行为或遗留后门（开发跳过鉴权开关仅限开发环境，生产禁用）。

#### 6.4.5 安全测试和部署

- 应进行安全扫描测试（npm audit、依赖漏洞扫描）。
- 应进行安全配置基线检查（.env 环境变量、JWT 密钥管理、CORS_ORIGINS 白名单）。
- 应进行安全功能的测试（认证/授权/字段权限/限流测试）。
- 系统上线前应不存在高危风险（对齐 CODE_WIKI §13 评审报告安全评分 7 分，高危项 JWT 密钥管理待 security-architect 处理）。

#### 6.4.6 数据安全

- **数据存储和传输加密**：用户密码、身份鉴别信息（JWT、Supabase 密钥）等重要数据在存储、传输过程进行适当加密，保障信息不被泄露；数据源本地化存储（金融数据主权）；敏感字段字段级权限隔离。

---

## 附录 A：中间确认自检报告（反向验证 3 问）

> 依据《阶段内中间确认协议》§2.4，在 §3 / §4 / §5 / §6 四个关键章节产出后各执行一次自检（先 §2.1 判定，再 §2.3 反向验证）。**本阶段结论：四个自检点均未命中 §2.1/§2.2，未发起 `[中间确认]`**。

| 自检点 | §2.1 方案分歧判定 | §2.2 不可逆/跨界感知判定 | 结论 |
| --- | --- | --- | --- |
| §3 功能清单 | 未命中：功能清单严格对齐高层架构 §6.3（F1~F14 全量保留，MVP=F1~F11），无优先级调整、无增删功能项 | 未命中：属「记录已冻结事实」，不改变系统行为 | 不发起 |
| §4 角色与场景 | 未命中：6 角色均来自高层架构 §2.1（5 角色）+ §2.2 痛点 P1（架构治理者），未做子角色细分 | 未命中：角色清单与已冻结关注点一致，不改变下游功能归属 | 不发起 |
| §5 US 拆分粒度 | 未命中（详见下方反向验证）：虽存在粗/细粒度多种方案，但 §2.1 三条不全部成立——US 拆分不直接改变功能清单/业务边界/接口契约，下游 system-architect 依据功能清单而非 US 编号 | 未命中：见下方反向验证 3 问 | 不发起 |
| §6 非功能性目标值 | 未命中：性能/SLA 目标值全部沿用上游已冻结值（API P95≤500ms、FCP/LCP/INP、覆盖率 80%、SLA≥99.9%），未自定新承诺 | 未命中：未新增 SLA/合同/监管承诺 | 不发起 |

**反向验证 3 问（针对最关键决策：US 拆分粒度 = 14 条 US 对齐 F1~F11 + N1/N2）：**

| 问题 | 答案与证据 |
| --- | --- |
| Q1：该决策若 3 个月后被推翻，工程返工成本可控吗？ | 可控。返工范围 = 本文档 §5 全部 14 条 US 七段式重写 + §4.2 关键场景清单调整；切换成本 ≈ 14 条 US 七段式重写（2~4 人日）+ 下游 system-architect 若需同步调整模块拆分（1~2 人日），合计约 0.15~0.3 人月，远低于「≥30% 产物」或「≥1 人月」阈值。且 §3 功能清单、§1/§2/§6 不受影响，不会推倒重来。未命中 §2.2(1)。 |
| Q2：该决策结果用户 / 客户 / 监管能感知到吗？ | 感知不到。US 拆分粒度是内部产品文档表述方式，不改变系统对外行为、不改变功能清单（F1~F11+N1/N2）、不新增 SLA/合同/监管承诺；用户可感知点（功能提供、数据合规、性能）由功能清单与已冻结目标值决定，与 US 拆分无关。未命中 §2.2(2)。 |
| Q3：该决策与用户原始诉求显式提及的能力是否一致？ | 一致。用户诉求原文：「含牛肉价格爬虫（cattle_global）、全球供需平衡表（PSD v2）、量化分析、宏观分析」四大场景。本文档 14 条 US 完整覆盖 F1~F11（四大核心域）+ N1/N2（治理/合规），无增删功能项，US-5（产业全景大屏）为 §6.4 已列 MVP 页面（F5/F9/F10 聚合呈现），非新增功能。未命中 §2.2(3)。 |

**结论**：三个反向验证问题均未命中 §2.2，且 §2.1 判定均未命中（§5 拆分粒度三条不全成立），本阶段无需发起 `[中间确认]`，可按 G3 冻结边界完成 UserStory 并推进下游。

---

## 附录 B：模板覆盖情况与待澄清项

### B.1 模板覆盖情况

| 模板章节 | 覆盖情况 |
| --- | --- |
| §1 业务背景与价值（1.1~1.4） | ✅ 全部覆盖，术语清单沿用 ART/GStack/cattle_global/PSD v2/DDD/双轨路由 |
| §2 范围与边界（2.1~2.3） | ✅ 全部覆盖，In/Out-Scope 对齐高层架构 §6.1，外部依赖对齐 §5.2 |
| §3 功能清单 | ✅ 三层结构 + 优先级 + MVP/完整版 + 备注，与高层架构 §6.3 互查一致 |
| §4 角色与场景（4.1~4.2） | ✅ 6 角色 + 14 关键场景，对齐高层架构 §2.1 |
| §5 用户旅程（七段式） | ✅ 14 条 US 均按 7 小节完整展开，无空节 |
| §6 非功能需求（6.1~6.4.6） | ✅ 易用性/性能/环境/安全四节全子节覆盖 |
| 全文占位符 | ✅ 无 `<...>`、`YYYY-MM-DD`、`<n>`、`示例：` 残留 |

### B.2 待人工确认项

| 编号 | 待确认项 | 说明 | 关联 |
| --- | --- | --- | --- |
| T-1 | P50/P90 分位值、QPS/TPS 并发上限、数据规模上限 | 上游未给基线，本阶段不自定，交由 platform/system-architect 实测后回填 | §6.2 |
| T-2 | USDA/yfinance 许可条款（U-01/U-02） | 数据合规边界待核，由 security-architect 承接正式审查 | §5.13 / O3 |
| T-3 | 前端性能实测当前值（FCP/LCP/INP） | 待建 web-vitals + Lighthouse CI 基线后实测，完整版 F12 承接 | §6.2 / F12 |
| T-4 | US 拆分粒度（14 条）是否被产品/研发接受 | 本阶段自检判定无需中间确认，但粒度偏好可由人工审核时反馈调整 | §5 |

---

> **decision**: UserStory 冻结，可进入部署与安全设计
