# AICoding 架构设计 · 资料摘要

> 本文档做一件事：**精读主理人转交的全部原始资料，逐份、逐章节做出摘要**——后面任何人拿到这份摘要，都能通过章节号快速定位回原始文件的对应位置。

> 上游输入：主理人转交的全部原始资料（Data-analysis 项目 Markdown 文档为主）；产出者：`knowledge-ingest-engineer`（知识摄入工程师 - 闻资料），经 G1 校验与人工审核通过后交付。

---

## 模版使用说明（必读）

> 本文件为真实摘要，非模版。项目原始资料以 Markdown 为主（无 docx/pdf/pptx/xlsx），§1 类型列按实际类型 `md` 标注。

---

## 0. 元信息

```yaml
标题: ART 数据分析平台（Data-analysis） - 资料摘要 v0.1
版本: v0.1
状态: Draft
创建日期: 2026-09-11（以最新原始资料日期为基准）
整理人: knowledge-ingest-engineer（闻资料）
审核人:
  - team-lead（主理人）

原始资料清单:
  - README.md: 项目概览/技术栈/双轨架构入口（根目录）
  - DESIGN.md: ART 前端设计系统 v2.1.0（色彩/排版/组件/响应式）
  - CODE_WIKI.md: ART Supabase Pro 代码 Wiki v1.2（后端/前端/测试/评审报告）
  - docs/README.md: docs/ 文档中心导航 + ADR 索引
  - docs/system_design.md: cattle-global dataZoom「数据周期→x轴窗口」机制设计（Bob/Architect）
  - docs/database/global_psd.md: Global PSD 数据库 Schema（11 国供需平衡表）
  - docs/PRD/（11 篇）: 产品需求文档与方案
  - b3-beef-stocks-implementation_20260803.md: B3 牛肉上市企业股价端到端实现记录
  - CHANGELOG.md: 项目能力演进（Unreleased 汇总 140 commits）
  - docs/ADR/ADR-005/025/026/027/028/029: 本轮指定重点 ADR
  - docs/architecture/SYSTEM_ARCHITECTURE.md: 系统架构文档 v3.0.1
  - docs/architecture/architecture-design.md: 整体架构设计文档 v3.0.1
  - docs/architecture/EXECUTION-SUMMARY-2026-09-11.md: 架构一致性审计执行总结
```

| 版本 | 日期       | 作者                      | 变更内容                         |
| ---- | ---------- | ------------------------- | -------------------------------- |
| v0.1 | 2026-09-11 | knowledge-ingest-engineer | 初稿：覆盖 P0 全部 + P1 指定篇目 |

---

## 1. 资料清单

> 列出全部原始资料，每份标注解析状态。解析失败或跳过的必须注明原因。

| 编号 | 文件名 | 类型 | 来源 | 解析状态 | 说明 |
| --- | --- | --- | --- | --- | --- |
| D1 | `README.md` | md | 项目根目录 | 已解析 | 项目概览、环境、技术栈、双轨架构（P0） |
| D2 | `DESIGN.md` | md | 项目根目录 | 已解析 | 前端设计系统（P0） |
| D3 | `CODE_WIKI.md` | md | 项目根目录 | 已解析 | 代码 Wiki + 评审报告（P0） |
| D4 | `docs/README.md` | md | docs/ | 已解析 | 文档中心导航 + ADR 索引（P0） |
| D5 | `docs/system_design.md` | md | docs/ | 已解析 | 实为 cattle-global dataZoom 机制设计文档（P0，见 §2 D5 定位说明） |
| D6 | `docs/database/global_psd.md` | md | docs/database/ | 已解析 | PSD v2 数据库 Schema（P0 补读，覆盖 PSD 11 国事实） |
| D7 | `docs/PRD/PRD-cattle-global-charts.md` | md | docs/PRD/ | 已解析 | 全球肉牛图表可视化 PRD |
| D8 | `docs/PRD/PRD-strategy-workbench.md` | md | docs/PRD/ | 已解析 | 策略工作台 PRD |
| D9 | `docs/PRD/PRD-dashboard-console.md` | md | docs/PRD/ | 已解析 | 首页产业全景数据大屏方案 |
| D10 | `docs/PRD/PRD-cpi-hybrid-mode.md` | md | docs/PRD/ | 已解析 | CPI 预测 SARIMAX+HW 混合模式增量 PRD |
| D11 | `docs/PRD/PRD-agridata-eu.md` | md | docs/PRD/ | 已解析 | Agridata API 接入 EU Tab PRD |
| D12 | `docs/PRD/PRD-climate-tab-restructure.md` | md | docs/PRD/ | 已解析 | 气候 Tab 重组 PRD v2.0 |
| D13 | `docs/PRD/globalcattle_data_integration_plan.md` | md | docs/PRD/ | 已解析 | GlobalCattle 10 模块数据接入方案 |
| D14 | `docs/PRD/china_beef_usda_migration_design.md` | md | docs/PRD/ | 已解析 | 中国牛肉平衡表 USDA PSD 混合数据源改造 |
| D15 | `docs/PRD/performance-optimization-plan.md` | md | docs/PRD/ | 已解析 | 性能优化方案（框架草案，大量 TODO 未填充） |
| D16 | `docs/PRD/prd_insight_persistence_fix.md` | md | docs/PRD/ | 已解析 | Insight 训练结果持久化修复 PRD |
| D17 | `docs/PRD/prd_total_forecast_benchmark.md` | md | docs/PRD/ | 已解析 | 总量预测基准对比 PRD |
| D18 | `b3-beef-stocks-implementation_20260803.md` | md | 项目根目录 | 已解析 | B3 牛肉企业股价端到端实现（P0） |
| D19 | `CHANGELOG.md` | md | 项目根目录 | 已解析 | 近期能力演进（精读 Unreleased 段，2026-07-05 汇总） |
| D20 | `docs/ADR/ADR-005-dual-track-routing.md` | md | docs/ADR/ | 已解析 | 双轨路由原始决策 + 2026-09-11 Supplement |
| D21 | `docs/ADR/ADR-025-backend-async-eventbus.md` | md | docs/ADR/ | 已解析 | 后端异步事件总线落地 |
| D22 | `docs/ADR/ADR-026-backend-eventbus-unification.md` | md | docs/ADR/ | 已解析 | 后端事件总线统一（core/events 单一真相源） |
| D23 | `docs/ADR/ADR-027-governed-cross-module-debt.md` | md | docs/ADR/ | 已解析 | 跨模块依赖技术债治理（5 条 WARN） |
| D24 | `docs/ADR/ADR-028-dual-track-convergence-schedule.md` | md | docs/ADR/ | 已解析 | 双轨路由收敛排期与治理 |
| D25 | `docs/ADR/ADR-029-market-dualtrack-premise-correction.md` | md | docs/ADR/ | 已解析 | Market 双轨收敛前提纠正 |
| D26 | `docs/architecture/SYSTEM_ARCHITECTURE.md` | md | docs/architecture/ | 已解析 | 系统架构文档 v3.0.1（精读全文） |
| D27 | `docs/architecture/architecture-design.md` | md | docs/architecture/ | 已解析 | 整体架构设计 v3.0.1（精读 §1-2 概览与领域划分） |
| D28 | `docs/architecture/EXECUTION-SUMMARY-2026-09-11.md` | md | docs/architecture/ | 已解析 | 架构一致性审计执行总结（ADR-025~027 配套事实） |
| — | `docs/ADR/ADR-001~004、006~024`（其余 23 篇） | md | docs/ADR/ | 跳过 | 非本轮指定重点篇目；其结论已通过 D4 索引、D20/D24 的关联引用与 D26 §9 决策摘要间接覆盖 |
| — | `docs/architecture/` 其余 7 篇（PHASE0-conformance-audit、architecture-rules、各专项架构等） | md | docs/architecture/ | 跳过 | 非全局架构核心；PHASE0 审计关键事实已经 D23/D28 转述覆盖 |
| — | `docs/design/`（8 篇）、`docs/api/`、`docs/database/` 其余篇目 | md | docs/ | 跳过 | UI/样式与局部 API/DB 细节，与全局五份架构文档关联度低 |
| — | `deliverables/`（216 篇）与 `docs/deliverables-migrated/` | md | 项目内 | 跳过 | 按主理人指示仅按需补读；本轮 P0/P1 已覆盖「业务背景 / 数据链路（cattle_global、PSD v2）/ 量化模块」三类信息，未触发补读条件 |

**类型枚举说明**：原始资料全部为 Markdown（`md`），无 docx/pdf/pptx/xlsx，故类型列按实际类型标注。

---

## 2. 资料内容摘要

> 逐份文档按自身章节结构做摘要。每条摘要标注章节号（`D编号，§章节`），后面任何人想核实某个点，直接定位回原文对应位置即可。

### D1：`README.md`（项目根）

> 项目总入口：ART 数据分析平台的功能全景、技术栈、双轨架构与运行方式 — 来源：项目根目录

| 章节 | 内容摘要 |
| --- | --- |
| §项目概述 | 平台 = 现代化数据量化分析平台，含量化分析（因子 builtin/alpha101/alpha191/custom、回测、模拟交易、Alphalens）、市场数据、牛肉信息系统（文章/爬取/翻译/全球牛肉数据）、宏观分析、期货升贴水、LLM 集成（Ollama）、系统管理（IAM/APScheduler） |
| §技术架构 | 混合后端：FastAPI(8002) + Flask(5000) + Supabase BaaS；前端 Vue 3 + TS + Element Plus + Pinia；SQLite(开发)/PostgreSQL(生产)，统一 DB `database/data/unified.db` + 21 个业务 DB；量化引擎 Backtrader + Alphalens + EasyXT；架构模式 = Legacy + DDD 双轨制 |
| §快速开始 | Node ≥20.19.0、pnpm ≥8.8.0、Python ≥3.10、Git LFS；`pnpm dev:portable` 拉起前端 5173 + 后端 8002；Flask 5000 |
| §环境配置 | 生产必填 SUPABASE_URL / ANON_KEY / SERVICE_ROLE_KEY，可选 JWT_SECRET、DATABASE_URL、REDIS_URL、CORS_ORIGINS；禁止提交 .env 与本地 .db |
| §项目架构 | 后端：core（router_registry 双轨统一注册、多级缓存 L1 内存+L2 Redis、熔断、SSE）、db、services（Legacy）、modules（量化引擎 6 个）、factors、routers（Legacy：beef 59 端点永久保留、sktime 21 端点永久保留、quant/market/performance/monitoring/gateway/system）、src/apps（DDD 18 个应用，含 crawler 子模块 cattle_global）；DDD 四层 api→application→domain→infrastructure + CQRS（13 standard + 1 service-only） |
| §核心功能 | 7 大块：量化分析 / 市场数据 / 牛肉信息系统 / 系统管理 / 宏观分析（含 cattle_global 多源数据集成）/ 期货升贴水 / LLM 集成 |
| §数据库路径规范 | 22 个 SQLite：database/data/ 主业务、data/cattle_global/ 全球牛肉、data/crawler/、data/scheduler/、data/ers_downloads/ 等；核心清单见 docs/database/db-inventory.md |
| §部署 | Docker Compose（生产/开发/监控栈三套 compose）；CI 为 GitHub Actions（lint/type/build/test/npm audit/Lighthouse 基线） |

### D2：`DESIGN.md`

> ART 前端设计系统 v2.1.0，唯一真相源为 `src/assets/styles/core/tailwind.css :root` — 来源：项目根目录

| 章节 | 内容摘要 |
| --- | --- |
| §1 视觉主题 | 设计哲学：数据驱动、精确克制、专业可信；暗色优先（数据大屏/盯盘场景）；暗色统一 `.dark` 选择器，禁止自定义 `.theme-dark` |
| §2 色彩 | 主色 `--art-primary` ≈ #5B8DEF（oklch）；语义色：Success #22C55E / Warning #F59E0B / Error #EF4444 / Danger #DC2626；涨跌规则 A 股习惯：红涨（up→--art-error）绿跌（down→--art-success）；8 色图表调色板 $chart-1~8 |
| §3 排版 | Inter + PingFang SC 中文混排；数据/代码 JetBrains Mono；数据字号固定 px + `tabular-nums`（Data-XL 24px ~ Data-XS 12px）；中文最小字号 12px |
| §4 组件 | art-btn/quant-btn（半透明量化专用）、art-card（圆角 12px）、glass-card（暗色毛玻璃）、art-input、sidebar（220px/64px 折叠）、badge、modal、数据表格行（等宽数字 + 涨跌色） |
| §5 布局 | 4px 基数间距系统（space-1~16）；12 列网格；内容最大宽 1440px；禁止手动 margin，统一 Tailwind gap |
| §6 深度 | 5 级阴影（xs~xl）+ 暗色加深版；glow 效果暗色专属；z-index 梯度 1000~1070 |
| §7 Do/Don't | 禁硬编码色值、必须 CSS 变量、Tailwind 做布局 SCSS 做主题、交互元素必须 focus-visible、触摸目标 ≥44px 等 20 条 |
| §8 响应式 | 断点 xs~2xl + sidebar-collapse 1180px；移动端表格卡片化；动画统一 150/300/500ms 且仅 transform+opacity |
| §9 Agent Prompt Guide | 面向 AI 编程代理的令牌速查 + 6 个组件生成 Prompt（卡片/主按钮/数据表格行/Hero/搜索框/通知徽章） |

### D3：`CODE_WIKI.md`

> 后端/前端核心模块代码级 Wiki，附项目评审报告 — 来源：项目根目录

| 章节 | 内容摘要 |
| --- | --- |
| §1 项目概述 | 混合架构：FastAPI 核心业务 + Supabase BaaS（认证/用户/实时）；技术栈表：Vue 3.5.21 / TS 5.6.3 / Element Plus 2.11.2 / Python 3.10+ / Vite 7.1.5；实时推送 SSE |
| §2 架构 | 整体架构图（前端层→API Gateway→FastAPI Services + Supabase BaaS→数据层）；数据流 3 条：业务请求、认证请求（FastAPI→Supabase Auth→JWT）、实时订阅（Supabase Realtime） |
| §3.1 Core | config.py（Pydantic Settings v2，.env.local > .env > 系统环境变量）；app_factory 中间件顺序（CORS 最外→鉴权→追踪→计时→日志）；auth.py（依赖注入 + AuthMiddleware + 三层降级 HS256→ES256→Admin API；白名单 /health /docs /metrics 等；开发跳过开关） |
| §3.1.4/3.1.5 | router_registry 域分组（Health/System/Market/Quant/Beef/IAM/Crawler 7 前缀）；统一错误处理 BizError→结构化 ErrorResponse（code/message/detail/request_id） |
| §3.2 数据库 | SQLAlchemy 引擎：PostgreSQL 池（pool 10 / max_overflow 20 / timeout 30s / recycle 3600s）；SQLite WAL + 64MB 缓存；核心 ORM 模型 quant_strategies / quant_backtests / quant_alerts / paper_trade / market_insight |
| §3.3 服务层 | AlertService（8 方法，运算符 6 种，通知渠道邮件/企业微信/SMS 预留）；FactorService（Alphalens 全流程：real_factor_series / tear_sheet / multi_factor / correlation / PDF 导出） |
| §3.4/3.5 量化 | Backtrader 引擎（回测/指标/收益分析）、Alphalens 引擎（IC/分层收益/Tear Sheet）；EasyXT 统一接口（DataAPI kline/quote/download，TradeAPI 买卖/撤单/持仓，AdvancedTradeAPI 止盈止损/追踪止损/条件单；数据源 xtquant/akshare/tushare） |
| §3.6 爬虫 | beef_crawler CLI（--stop/--status/--add-sample/--build-frontend，PID 管理） |
| §3.7 DDD | 「共 12 个域」表格实际列 14 行（article/backtest/business/code_generator/crawler/crm/datacenter/iam/inventory/market_data/monitor/scheduler/strategies/trading）；四层结构 + CQRS（Commands/Queries） |
| §4 前端 | main.ts 初始化 8 步；路由守卫前后置；api.config 同源代理（/api/\* → Vite 代理）；核心 hooks（useAuth 权限优先级 4 层/useTable/useChart/useTheme/useFieldPerm）；Pinia 核心\_store 5 个 |
| §5 测试 | 后端 pytest（DDD 应用测试 + 核心模块测试清单）；前端 Vitest（5 个测试文件） |
| §9 关键设计决策 | 双轨制路由（Legacy 保留：beef 59 端点 / sktime 21 端点；DDD 12 个域激活；理由：Legacy 架构健康、渐进迁移降风险）；认证三层降级；数据库双轨（SQLite NullPool / PostgreSQL 池化） |
| §13 评审报告 | 综合评分 8/10：架构 8、代码组织 8、安全 7（风险点：开发跳过鉴权中危、JWT 密钥管理高危、CSRF 待确认、缺限流）、可维护性 8、性能 7（慢请求告警 >1s/>5s/>10s 已有；建议索引/异步/CDN）；改进建议：补 ADR、明确 FastAPI/Supabase 边界、密钥管理、API 限流、监控告警 |

### D4：`docs/README.md`

> docs/ 文档中心唯一权威入口，含场景化导航与 ADR 索引 — 来源：docs/

| 章节 | 内容摘要 |
| --- | --- |
| §快速导航 | 新手路径（project-handbook → requirements → development-rules）；写代码路径（API 规范/架构设计规范/前端规范/UI 设计系统）；技术决策路径（ADR 索引 + 架构检查指南）；部署运维路径（deployment / slo-sla / ops-runbook） |
| §目录结构 | ADR 19 篇、architecture 9、api 4、database 6、design 4、runbooks 11、PRD 10、guides 7、standards 3、project 3、archive |
| §ADR 索引 | ADR-001~019 清单（001 Supabase Auth、002 DDD 模块化单体、003 EventBus、004 Repository、005 双轨路由、006 多级缓存、007 统一 SQLite→被 012 取代、008 独立部署、009 因子双引擎、010 数据 API 降级链、011 响应格式标准化、012 数据库清理去重、013 异常处理、014 print→logger、015 混合架构、016 DDD 编排豁免、017 统一后端目录、018 爬虫服务整合、019 前端数据访问层标准化）；新增 ADR 编号递增规则 |
| §核心标准 | 必读 6 篇：开发规则 / 架构设计规范（季度更新）/ 代码审查标准 / 前端规范 / API 规范 / UI 设计系统 |
| §其他入口 | artifacts/（历史归档只读）与 deliverables/（迭代临时产出，完成后迁 docs/）；「CODE_WIKI.md 和 DESIGN.md 内容已融入 docs/，后续可考虑废弃」 |
| §维护规则 | 必须更新文档的 5 种情况；状态标签 Draft/Active/Deprecated/Needs Cleanup |

### D5：`docs/system_design.md`

> ⚠️ 定位说明：文件名为 system_design，实际内容是「cattle-global 全站 dataZoom 现状排查 + 数据周期→x轴窗口统一机制设计」，作者 Bob（Architect），非全站系统设计文档 — 来源：docs/

| 章节 | 内容摘要 |
| --- | --- |
| 头部范围 | 覆盖 cattle-global 全部 18 个 tab，**硬约束排除** GLOBAL（全球供需平衡表）tab |
| §A.1 数据流现状 | 「数据周期」当前是**数据过滤**语义：store（displayDateStart/End）→ loader → aggregator 把周期传后端 SQL date 过滤（country-aggregator / usa-extended-aggregator start_year/end_year）+ 客户端 filterByDateRange 二次裁剪；用户要求语义是「数据全量 + dataZoom 轴窗口」 |
| §A.2 工具函数 | createDataZoom(dates)（common.ts:138）硬编码最近 10 年窗口；line/bar/dual-axis builder 仅 isMultiYear>24 才加 dataZoom；use-futures-chats 昨日新增的 dateRange 过滤需回退 |
| §A.3 后端确认 | `/ers-feed-grains/` 后端（crawler/cattle_global DDD api + handler）确实按 start_year/end_year 过滤 → 数据非全量 |
| §A.4 全站排查 | 42 个图表逐一点位（文件:行号）：US 22 个、巴西 6、阿根廷 4、澳洲 2、通用国家 2、气候牧区 4、海运 2；P0 必改=ErsFeedGrains（点名）+ Futures 回退 |
| §B.1~B.5 机制设计 | 核心纯函数 computePeriodZoomPercent（周期→dataZoom start/end 百分比，无交集回退默认 10 年）；createDataZoom(dates, range?) 向后兼容扩展；共享 builder 可选尾参 periodRange；usePeriodZoom composable 读 store |
| §B.6 回退方案 | FuturesSection 恢复全量拉取 + 固定 10 年 dataZoom，删除 dateRange 参数与 watch，同步删测试用例 |
| §B.7 不改清单 | 4 个 US 组件保持数据过滤；B3 牛肉企业股价 K 线不修；GLOBAL tab 完全排除 |
| §Part C 任务清单 | T01 基础设施（P0）→T02 ERS/NASS 四图修复（P0）→T03 Futures 回退（P0）→T04 builder 支持 periodRange（P1）→T05 回归验证（P1）；无新增第三方依赖 |
| §Part D 共享约定 | 周期恒为 YYYY-MM-DD、默认最近 5 年不为空；日期解析统一 parseDateValue（兼容 YYYY/YYYY-MM/YYYY-QN/YYYY-MM-DD/葡萄牙语季度） |
| §Part E 待明确 | NassCattleOnFeed 是否全量待确认；🔶 图表全站统一需另立专项；ForageSection Europe 分支除外；测试命令确认 |

### D6：`docs/database/global_psd.md`

> PSD v2 全球供需平衡表数据库 Schema（SQLite，5 表） — 来源：docs/database/

| 章节 | 内容摘要 |
| --- | --- |
| 概述 | 路径 `data/app/global_psd.db`，SQLite，5 表；存储 USDA PSD 全球供需平衡表数据，覆盖 11 个主要牛肉生产/消费国 + 中国牛肉成本效益分析 |
| §psd_raw | USDA PSD 原始数据 3,927 行；列：country_code（AR/AU/BR/CA/CN/EU/IN/JP/MX/RU/US）、commodity_code、market_year、attribute（Production/Imports/Exports/Consumption/Ending Stocks）、value（千吨）、unit |
| §psd_countries | 11 国：AR 阿根廷、AU 澳大利亚、BR 巴西、CA 加拿大、CN 中国（独立公式计算）、EU 欧盟、IN 印度、JP 日本、MX 墨西哥、RU 俄罗斯、US 美国 |
| §psd_commodities | 商品 2 类：牛肉（Beef and Veal）、猪肉（Pork） |
| §psd_pull_log | 拉取日志（pulled_at/status/records_count/error_message） |
| §china_beef_cost_benefit | 中国牛肉成本效益（独立计算，非 USDA 来源），当前 0 行 |
| §API 端点 | balance-sheet 系列 6 端点（11 国列表/单国数据/手动拉取/状态/日志/单国概览）+ china 系列 3 端点（years/table-data/kpi，中国 4 段公式表） |
| §数据流 | USDA FAS API → psd_raw（原始）→ 解析+派生 → balance-sheet API → 前端 11 国平衡表；中国独立走 4 段公式 → china_beef_cost_benefit → /china/\* 端点 |
| §依赖 | USDA FAS PSD API（apps.fas.usda.gov/psdonline/）；「中国牛肉供需平衡表为独立计算（4 段公式法），不依赖 USDA」 |

### D7：`docs/PRD/PRD-cattle-global-charts.md`

> 为 14 个 Cattle Global 数据源增加可视化的简单 PRD — 来源：docs/PRD/

| 章节 | 内容摘要 |
| --- | --- |
| §1 项目信息 | 技术栈 Vite + Vue 3 + ECharts + Element Plus + Tailwind（复用现有）；原始需求：单源钻取 + 多源对比看板 |
| §2.2 用户故事 | 数据分析师（单源时间序列+下载 PNG/CSV）、研究主管（14 源核心指标并排对比）、运营（图表↔表格切换） |
| §3.1 需求池 | P0 五项：单源钻取页 / 时间序列渲染（复用 LazyChart）/ 图表交互四件套（放大弹窗 85%、PNG、CSV、图表表格切换）/ 多源对比看板 / API 对接 `/api/v1/cattle-global/data/{source}/{table}` + `/schema` |
| §3.1 P1/P2 | P1：源筛选分组、时间范围选择（默认 12 个月）、图表类型切换、空态骨架、菜单入口；P2：收藏固定、同比环比、PDF 导出、异常标注 |
| §3.3 数据流 | 点源 → tables 接口 → schema 接口 → 前端识别 date/time + numeric 列 → data 接口(pageSize=500) → ECharts option → LazyChart |
| §3.4 待确认 | 14 源 280+ 表哪些适合做图；跨源可比指标抽象；时间粒度不一；大表（brazil cepea_precos 35,500 行、usa nass_cattle_data 423,560 行）是否服务端聚合；路由归属；与 CattleGlobalPanel 替换还是并行 |

### D8：`docs/PRD/PRD-strategy-workbench.md`

> 量化研究统一工作台 PRD（工作流编排 + 实验管理） — 来源：docs/PRD/

| 章节 | 内容摘要 |
| --- | --- |
| §产品目标 | 一个页面完成「搭流程→跑实验→对比结果」全链路；现状为占位页（2 个 Tab 显示功能开发中） |
| §用户故事 | US1~6：工作流列表/状态、点击开编辑器、实验列表/状态、跳结果对比（P0）；最近活动快捷入口、发起新建（P1） |
| §需求池 | P0：工作流列表 Tab（从 workflow 模块 API）、实验列表 Tab（experiment 模块 API）、空态（QuantEmptyState）、行点击跳转；P1：最近活动横条、筛选、快速新建对话框；P2：协作分享/AI 辅助 |
| §组件拆分原则 | 防巨石：index.vue ≤100 行、Panel ≤200 行、composable 取数、行组件 ≤100 行、复用 art-table-card |
| §待确认 | 分页策略（建议 20/页前端分页）、Pinia vs 局部 composable、新建按钮时机、是否显示运行状态 |

### D9：`docs/PRD/PRD-dashboard-console.md`

> 首页 `/dashboard/console` 升级为全球肉牛产业全景大屏方案 — 来源：docs/PRD/

| 章节 | 内容摘要 |
| --- | --- |
| §1 项目信息 | 方案 C 混合（后端轻量摘要 API + 前端懒加载图表）；面向管理层 |
| §2.1 产品目标 | 四大维度一屏呈现：全球供需平衡、活牛价格指数、中国进口分析、宏观关联指标；所有卡片/图表/气泡可点击跳转 |
| §2.3 设计约束 | 页面高约 720px 不滚动；明暗双主题；每个指标必须标注数据来源（USDA/牧集/海关），同指标不同来源不可混用；同图表不混用单位 |
| §3 布局 | 3 行：Row1 KPI 指标条 5 卡（产量/贸易/进口/CPI 预测/价格，各卡含来源+同比+跳转）；Row2 主视觉（左 22% 价格走势 5 国折线、中 50% 全球产业地图 15 国气泡[大小=产量、颜色=涨跌]、右 22% 宏观三指标 BDI/CME/CPI）；Row3 详情（供需平衡摘要 Top6 产消国 / 中国进口分析 / 快捷导航） |
| §4.1 数据源 | KPI 分别来自 `GET /cattle-global/wasde/data`、`/balance-sheet/countries`、`/market-data/macro`、`/macro-analysis/report`、牧集；降级策略：任一 KPI 失败显示 `--` 不影响其他卡 |
| §4.2 地图 | 后端新 API `GET /api/v1/dashboard/console-summary`；15 国（与 COUNTRY_IDS 对齐）；气泡数据结构含 iso_code/production/price_trend_pct/lat/lng |

### D10：`docs/PRD/PRD-cpi-hybrid-mode.md`

> CPI 预测引擎增量 PRD：SARIMAX 优先 + Holt-Winters 兜底的 hybrid 模式 — 来源：docs/PRD/（2026-06-24，待审查）

| 章节 | 内容摘要 |
| --- | --- |
| §1 修正原因 | 上一版 hw_synthesis 全量替换 SARIMAX 属过度替换：SARIMAX 约 60% 子项可正常收敛且能利用外生变量（春节因子、蔬菜价、猪肉价），与东吴证券研报方法论一致；HW 仅应作收敛失败兜底 |
| §2 模式定义 | 新增 `"hybrid"`：逐子项先 SARIMAX，失败→HW；sub_synthesis/sub_exog/staged 不变；hw_synthesis 保留但标记 deprecated；默认值 food_sub_mode 由 hw_synthesis → hybrid（entities.py:64、engine.py:77） |
| §3 流程变更 | train_long_model / forecast_long_cpi / eval_sub_items / get_prediction 各新增 hybrid 分支；新增 train_sub_models_hybrid()（返回 models + model_types 字典）；加权合成统一走 sub_synthesis_forecast() 接口不变 |
| §4 冲突分析 | 保留 hw_subitem.py 5 函数、config 网格、verify_hw.py、sarimax.py 现有函数；需改 engine.py 6 处 / entities.py / sarimax.py / forecaster.py |

### D11：`docs/PRD/PRD-agridata-eu.md`

> Agridata API（欧盟农业价格公开数据）接入 EU Tab PRD v1.0 — 来源：docs/PRD/（2026-07-20）

| 章节 | 内容摘要 |
| --- | --- |
| §一 项目信息 | 目标数据库 `cattle_europe.db`（与 Eurostat 共存）；原始需求：后端采集 6 类品种（牛肉/猪肉/羊肉/乳制品/原奶/海关），前端 EU Tab 仅展示牛肉价格 + 饲料/谷物 |
| §2.1 目标 | EU Tab S2 养殖段展示牛肉胴体周度价格（€/100Kg）替代 EmptyState；爬虫控制台新增 Agridata 卡片（手动+定时）；按 BaseCollector 规范接入 |
| §2.2 用户故事 | US1 研究员看价格趋势；US2 运维手动触发+看日志；US3 管理员每周一凌晨自动执行、断点续采 |
| §3.1 需求池 | P0 八项：agridata_adapter（限流重试 429→nextAccessTime、日期转换）/ collector（source_name=agridata）/ registry 注册 / 控制台卡片（order=3.5）/ CountryUpstreamSection 改 v-if / extractAgridataPrice 提取器 / 后端端点 `/api/v1/cattle-global/data/europe/agridata_beef_prices` / 清洗规则（dd/mm/yyyy→ISO、滤 null、"European Union"→"EU"）；P1 猪/羊+每周一 2:00 调度；P2 原奶/乳制品/海关 |
| §3.2 数据流 | Agridata API → Adapter（分页/限流/去重 member*state_code+begin_date+category）→ Collector.\_fetch_external → INSERT OR REPLACE → cattle_europe.db 5 张 agridata*\* 表 → API → extractAgridataPrice → ECharts 折线 → S2 养殖段 |
| §3.2 关键决策 | 默认只拉 EU 聚合（可切 27 成员国）；首次全量 2010 至今、后续增量 30 天；断点复用 crawl_checkpoint 表；不新建独立库 |

### D12：`docs/PRD/PRD-climate-tab-restructure.md`

> 气候 Tab 从 8 个 Section 重组为 6 个（v2.0） — 来源：docs/PRD/（2026-01-20，待评审）

| 章节 | 内容摘要 |
| --- | --- |
| §1.1 原始需求 | 建立「分析流程」主线纯气候诊断框架；不照搬 NOAA/BOM 报告结构；**零数据丢失**：现有 8 Section 共 27 图 + 4 诊断卡全部保留 |
| §2.2 分析流程 | 6 步诊断法：Overview 现状 → Tropical 主驱动（ENSO+IOD）→ Decadal 调制（PDO/AMO+变暖）→ Teleconnection 传导 → Monitor 高频脉冲（MJO/OLR）→ Analog 历史相似年 |
| §2.3 诊断问题 | 每 Section 一个诊断问题与关键判断输出（如 Tropical：ONI 趋势 + SOI/MEI 交叉验证 + DMI + Niño 各区 SST） |
| §2.4 用户故事 | US-01 30 秒掌握全局（4 诊断卡+一句话综合判断）；US-02 ENSO/IOD 同 Section（共享 Walker 环流）；US-03 PDO/AMO+温度趋势；US-04 遥相关+大西洋 SST；US-05 MJO/OLR 独立高频 |
| §3.2 架构变更 | 旧 8→新 6 映射：Background 拆解、Enso+Iod 合并为 Tropical、Amplifier 重构为 Decadal、Regional 7 图拆分为 Teleconnection/Decadal、Monitor 调整 |

### D13：`docs/PRD/globalcattle_data_integration_plan.md`

> GlobalCattle 牛肉产业链数据接入方案（10 模块，基于 13 源 DB + 35 个 adapter/collector 审计） — 来源：docs/PRD/（2026-07-17）

| 章节 | 内容摘要 |
| --- | --- |
| §1.1 三层分级 | L1 直接激活（adapter+collector 已完成，仅需调度+前端暴露）：CFTC COT、Grain/Cattle Futures、NASS 三件套、ERS 双件、MARS，2-3 天/模块；L2 补齐 collector：USDA WASDE，3-5 天；L3 全新建设：汇率/运费/GDP/ASF，5-8 天 |
| §1.2 数据库分布 | 现有：cattle_usa.db（36 表 186MB）、cattle_climate.db（42 表 28MB）、cattle_brazil.db（14 表 9MB）、cattle_europe.db（3 表 50MB）；新增表分配：usa +6（DDL 已建）、climate +2、cattle_global.db +4（exchange_rates/reefer_freight/global_gdp/asf_outbreaks 新建） |
| §2 模块一 CFTC | 活牛(057)/育肥牛(061)，周度，2006 至今，cattle_usa.db.cftc_cot；字段 14 个 + UNIQUE(report_date, commodity_code)；派生指标 5 个（基金净持仓/产业净套保/投机压力指数/情绪 zscore/多空比）前端实时计算；API `POST /api/v1/cattle-global/fetch/cftc_cot`、`GET /sources/cftc_cot` |
| §3~11 模块二~十 | CBOT/CME 谷物活畜期货、NASS 冷库/牧草/干旱、ERS 饲料谷物+畜牧展望、USDA WASDE、EU MARS 作物监测、汇率（BRL/ARS）、海运冷藏运费、全球 GDP/人均收入、ASF 疫情（本次精读以模块一为代表，其余模块同构：数据源/频率/存储/字段/派生/API） |
| §12~13 | 前端集成方案 + 实施路线图（目录占位，L1 先行） |

### D14：`docs/PRD/china_beef_usda_migration_design.md`

> 中国牛肉供需平衡表：硬编码 → USDA PSD 混合数据源，系统设计 + 任务分解 — 来源：docs/PRD/（Bob，2026-07-14）

| 章节 | 内容摘要 |
| --- | --- |
| §1.1 改造策略 | 现状：china_beef_inputs.py（16 字段×9 年硬编码）→ calculator（公式引擎）→ china_beef.py（API）→ 前端 ChinaBeefSection.vue；改造：USDA PSD API（Imports attr57/Exports attr88/Total Domestic Consumption attr86）→ psd_raw(SQLite, CH) → china_usda_bridge 适配 → 覆盖 YearInput 中 3 字段，13 字段硬编码保留；公式引擎/API/前端全不变 |
| §1.2 技术挑战 | CH 已在 usda_psd_puller.py TARGET_COUNTRIES（:111）但需确认 DB 实际数据；单位一致（千吨）；国内消费口径差异：**保留硬编码为主（中国模型更精确），USDA 仅参考对比**；优雅降级：psd_raw 无 CH 数据回退硬编码 |
| §1.3 选型 | 复用 GlobalPsdRepository.get_raw_by_country()；新增 china_usda_bridge.py（轻量适配）；校验为独立脚本；无新增依赖 |
| §1.4 架构模式 | DDD 模块化单体风格：infrastructure/db+services、adapters、api、scripts 分层；新建 3 文件（bridge/validate/scripts**init**）+ 修改 china_beef_inputs 与 china_beef API 路由 |
| §2 文件清单 | 新建 china_usda_bridge.py、china_usda_validate.py（三层校验：进出口精确对比、消费口径对比、趋势一致性）；修改对应路由 |

### D15：`docs/PRD/performance-optimization-plan.md`

> 全流程性能优化方案（PERF-2025-001，v0.1.0 框架草案，大量 TODO 未填充） — 来源：docs/PRD/

| 章节 | 内容摘要 |
| --- | --- |
| §1.1 背景 | 平台 = 量化分析 + 牛肉信息系统一体，技术栈 Vue 3 + FastAPI + PostgreSQL/SQLite；数据量与用户规模增长导致全链路性能退化 |
| §1.2 核心问题 | P0~P3 问题域全部为 TODO 未定义 |
| §1.3 优化目标 | 目标值：FCP <1.5s、LCP <2.5s、INP <200ms、API P95 <500ms、DB 查询 P95 <100ms、SLA ≥99.9%；当前值全部 TODO |
| §2 术语 | 前端性能术语表（FCP/LCP/TBT/TTI/INP/CLS/SpeedIndex/TTFB/Bundle <500KB gzip 等）+ 后端术语 |
| 定位 | 该文档为框架/术语基线，未含可执行事实；下游引用时注意其「待填充」状态 |

### D16：`docs/PRD/prd_insight_persistence_fix.md`

> Insight 模块训练结果持久化修复 PRD — 来源：docs/PRD/

| 章节 | 内容摘要 |
| --- | --- |
| §2.1 目标 | 单一数据源（训练结果统一持久化 DB，消除 JSON 文件+内存缓存多头写入）；数据可靠（事务写入，支持历史回溯）；前端体验不变（/user-state 秒开、WebSocket 推送不受影响） |
| §2.2 用户故事 | US1~5：训练结果不丢失、历史版本对比（上周 vs 本周）、JSON 损坏可从 DB 恢复、事务保证防并发覆盖、API 结构不变 |
| §3.1 P0 | P0-1 主存储迁移 DB（modelResults/modelDetailMap/forecastTimelineRows/countryStructureRows/seasonalDecompositionMap/reconciliationResults），JSON 降级为仅缓存 UI 状态；P0-2 预测版本快照写入 `market_insight_forecast_versions`（当前 0 rows）；P0-3 `/user-state` 读取顺序改为 内存→DB→JSON 兜底；P0-4 同一事务写入（用户状态+预测版本+性能日志） |
| §3.1 P1/P2 | P1：历史版本查询 API（GET /forecast-versions）、JSON 容错降级+自动回填、完整性校验、model_performance_log 补全；P2：旧 JSON 自动迁移、过期清理、前端版本对比 UI |
| §3.2 数据流 | 前端 POST /report → orchestrator.calculate() → 生成 result dict → 事务写 DB → /user-state 读 DB |

### D17：`docs/PRD/prd_total_forecast_benchmark.md`

> 进口总量预测基准对比 PRD v1.0 — 来源：docs/PRD/（2025-07-10）

| 章节 | 内容摘要 |
| --- | --- |
| §原始需求 | 现状 Bottom-Up：9 国各跑 15 个模型按滚动 CV MAPE 选优后加总；新增：对 total_import 列独立跑 15 模型选优，作为**基准参照系**，仅对比展示，不参与分配、不影响主预测路径 |
| §2.1 目标 | 可对比（聚合值 vs 独立预测并排）、可追溯（模型选择理由+CV MAPE 可查）、可预警（差异超阈值提示） |
| §3.1 需求池 | P0 R1~R4：后端 choose_total_model（滚动 CV）、返回 topDownTotalForecast/topDownTotalTimeline 与 bottomUp 并存、前端对比行改用两独立值算 diff/diff%、差异 >10% 警告样式；P1 R5~R7：诊断 Tab 总量模型卡片、独立预测虚线叠加、模型选择日志写诊断数据；P2 R8~R10：差异历史趋势、归因分析、可配置阈值（默认 10%） |
| §3.2 UI | 对比行文案「加总」vs「基准」；颜色规则 ≤5% 绿 / 5~10% 黄 / >10% 橙红+⚠️ |

### D18：`b3-beef-stocks-implementation_20260803.md`

> B3 交易所牛肉上市企业股价端到端实现记录 — 来源：项目根（2026-08-03 23:54）

| 章节 | 内容摘要 |
| --- | --- |
| §目标 | 巴西 tab S2 养殖段加入 B3 牛肉企业股价 K 线图，纳入 cattle_brazil.db，支持爬虫控制台一键采集 |
| §1 后端 adapter | 新建 `backend/src/apps/crawler/cattle_global/infrastructure/adapters/b3_beef_stocks_adapter.py`；数据源 yfinance；标的 JBSS3.SA(JBS)/MRFG3.SA(Marfrig)/BEEF3.SA(Minerva)；输出表 cattle_brazil.db.b3_beef_stocks（date,symbol,symbol_name,open,high,low,close,volume,market_cap）；增量（从 MAX(date)）或全量（full_refresh 从 2020-01-01）；UNIQUE(date,symbol)+ON CONFLICT DO UPDATE；checkpoint 写 fetch_state |
| §2 collector | brazil_collector.py `_TABLES` 新增 b3_beef_stocks，`_fetch_external()` 新增调用（IPEA 之前）；失败 try/except 静默不影响其他 adapter |
| §3~4 控制台与 API | 复用 CATTLE_GLOBAL_CARDS brazil 卡片（targetDb=cattle_brazil.db）触发 fetch-all；前端 `getTableData('brazil','b3_beef_stocks',1,50000)` 直接可用（不在 SKIP_TABLES） |
| §5 前端组件 | BrazilLiveCattleSection.vue 新增 D7 K 线图（品种选择器+收盘虚线+成交量柱）与 D8 三股收盘价对比折线（统一 BRL Y 轴+dataZoom）；chartCount 3→5 |
| §数据流 | 控制台 → `POST /api/v1/cattle-global/fetch/brazil` → BrazilCollector.\_fetch_external → yfinance → INSERT ON CONFLICT → checkpoint；前端 onMounted → getTableData LIMIT 50000 → K 线+对比图 |

### D19：`CHANGELOG.md`（Unreleased 段）

> 近期能力演进（git log 自动提取 140 commits，2026-06-23 ~ 2026-07-04） — 来源：项目根

| 章节 | 内容摘要 |
| --- | --- |
| Added·Insight | 9 国自下而上预测+进度条；分国模型参数 model_params+optimize 网格搜索；CountryModelConfigPopover；训练 feature plan preview；多模型诊断 15 模型叠加 |
| Added·因子流水线 | Batch1~7：ADF 平稳性检验 → VIF/Lasso 特征筛选 → 统一回测口径（滚动预测）→ 滚动 CV 选型 → factor_bridge 反哺预测并集成 orchestrator → Rolling CV 定阶 → 残差修正（连续 N 期检测+指数平滑）；CPI 预测优化 |
| Added·宏观分析 | 牛部位价差套利图表（BeefSetArbitrageChart）及系列增强（spread bar/quantile/筛选器持久化）；海外活牛+CME/Cepea 指数 |
| Added·市场数据/API | Beef-Crawler 三层架构（API/Repository/Store）；统一 market/beef/business 域 API 双轨制到 createRawApi；量化 Store 适配 Repository 模式 |
| Added·工程化 | Alembic 初始迁移（31 表）；TimescaleDB hypertable+压缩+保留策略；Prometheus 指标；Dependabot+deploy.yml 持续部署 |
| Changed·架构 | **Insight 移除 Top-Down，只保留 Bottom-Up 自下而上预测**；移除数据源配置面板（后端预测逻辑写死不依赖配置）；删除 lucide/crypto-js 静态依赖（主 chunk -79KB） |
| Changed·Insight 重构 | 巨石组件拆分（useDiagnosticCharts/useInsightCharts/index.vue/InsightSettingsPanel→9 子组件）；接口抽象 IFuturesDiscount\* |
| Fixed·Insight | 训练 500 修复、data leakage P0-P3、historyWindow 前端过滤+持久化、dataZoom 初始窗口硬编码修复、bias_correction O(n²)→O(n)、CV maxiter 500→200 等 |
| Fixed·其他 | Supabase auth token lock contention、双 `/v1/v1/` 路径、爬虫增量写入与去重、全代码库 Emoji 替换（Windows GBK 报错） |

### D20：`docs/ADR/ADR-005-dual-track-routing.md`

> Legacy + DDD 双轨制路由原始决策（2026-05-20，updated 2026-05-31 prefix 统一）— 来源：docs/ADR/

| 章节 | 内容摘要 |
| --- | --- |
| Context | 引入 DDD（Phase 2）时已有大量 Legacy 路由（当时口径：80+ 端点、Beef 59、Sktime 21）；一次性迁移风险高、团队资源有限 |
| Decision | 双轨制 4 原则：① Legacy 路由**永久保留**（Beef/Sktime 不迁移）；② 新功能一律 DDD（backend/src/apps 四层）；③ 共享 router_registry/JWT/CacheManager/Prometheus；④ 渐进迁移不强制。路由归属表：Legacy=Backtrader/Performance/Sktime/Beef（薄路由+Service），DDD=14 个域 |
| Consequences | 正面：零业务中断、新功能享受 DDD/CQRS/架构检查、前端无感知；负面：两套架构并存、长期不收敛可能「永久双轨」、测试策略分裂。缓解：`# legacy: permanent` 标记、季度评估 |
| Supplement 2026-05-31 | DDD 模块 prefix 统一为「/api/v1/ + 域名」格式（crawler/scheduler/code-gen 三个非标模块改齐）；Vite proxy 11→8 条，/api/v1 规则加 ws:true |
| Supplement 2026-09-11 | Legacy 域清单与计数修正（引自 ADR-028）：权威清单 8 个（quant 247/market 158/beef 145/system 145/sktime 55/monitoring 28/performance 19/gateway 17，合计 814 端点装饰器 AST 实测）；永久保留=beef+sktime（已加标记）；冻结按需迁移=market/monitoring/quant/performance/system；shipping_freight 不再是独立 Legacy 域（已并入 crawler/cattle_global DDD）；本 ADR 原 4 域表述以 ADR-028 分类表为准 |

### D21：`docs/ADR/ADR-025-backend-async-eventbus.md`

> 后端异步事件总线落地：采集→归一化→分析解耦（2026-09-11，Accepted）— 来源：docs/ADR/

| 章节 | 内容摘要 |
| --- | --- |
| Context | ADR-002 §3 规定「同步走 Repository、异步走 EventBus」，但后端从未落地：core/events/event_bus.py（233 行，同步 publish+异步 apublish、线程/协程安全、自动注入 request_id、4 个 Prometheus 指标、handler 异常隔离）与 EventType 枚举（quant/monitor/market/system 前缀）齐备，CRAWL_COMPLETED 已预留，但 `src/apps/**` 对 event_bus 引用数为 0；症状：market_data↔market_insight 跨域引用 12 条、跨域副作用靠直接 import（见 PHASE0 审计）；ADR-003 的 EventBus 仅覆盖前端 mitt |
| Decision | ① 采用 core/events/event_bus.py 为后端跨域异步解耦授权机制；② 进程内优先，rabbitmq 仅作 ADR-008 独立部署逃生舱；③ 试点链路：crawler 采集完成 → publish(CRAWL_COMPLETED) → 归一化订阅并 publish(market.normalized) → 分析/读模型订阅刷新；④ 事件类型按 `{域}.{动作}` 扩展不另起炉灶；⑤ 只承载跨域副作用不承载同步读路径（读路径走 ADR-004/019）；⑥ 订阅在启动期统一注册；⑦ core/events 与 src/shared/events 两套不兼容实现并存，试点只用前者，统一留待 ADR-026 |
| 决策确认 | 启动期订阅自检开启（crawler/events.py::assert_required_subscriptions 于 core/lifespan.py 调用；EVENTBUS_STRICT=1 升级为启动中止，默认非严格）；EventType 补 market.normalized 与 analytics.read_model_stale |
| 试点落地 | models.py 增 NORMALIZED/READ_MODEL_STALE；生产者 base_collector.collect() 成功后防御性 publish(CRAWL_COMPLETED)；消费者 crawler/events.py::handle_crawl_completed（试点仅日志+指标）；归一化/分析 handler 为后续接入点 |

### D22：`docs/ADR/ADR-026-backend-eventbus-unification.md`

> 后端事件总线统一：core/events 单一真相源（2026-09-11，Accepted）— 来源：docs/ADR/

| 章节 | 内容摘要 |
| --- | --- |
| Context | 两套不兼容总线：core/events（枚举键、指标/request_id/异步）vs src/shared/events（类名字符串键、无指标无异步）；shared 唯一生产消费者是 strategies/application/factor_strategy_bridge.py（仅 subscribe FactorCalculated）；冲突点：键类型不兼容致跨总线订阅静默失效、能力不对称、新代码无统一指引 |
| Decision | ① 采用 core/events 单一真相源；② shared 降级为防腐适配层；③ 迁移 factor_strategy_bridge（FactorCalculated 改继承 core DomainEvent、EventType.FACTOR_CALCULATED="strategies.factor_calculated"、handler 改读 payload 字典——唯一真实签名变更）；④ 测试重定向；⑤ src/shared/events 最终整体删除（2026-09-11 已删，备份至桌面 shared_events_backup_20260911/） |
| Options | A（采用）：core 真相源+适配层；B：保留双轨划界；C：直接废弃全量迁移。选 A 因可逆、低中断（1 个生产 importer） |
| 落地回填 | EventType.FACTOR_CAL新增；FactorCalculated 继承 core.DomainEvent 且 **post_init** 镜像 factor_id 等进 payload；strategies 其余 5 个事件类仅内存收集不经总线、不迁移；bridge 订阅改 core 并以 getattr 回退兼容，当前无生产发布点（休眠态） |
| 与原 Decision 偏差 | 原设想的 shared 薄封装 core 未做——因键类型根本不兼容且测试钉死旧语义，改为「收敛唯一生产消费者+冻结遗留总线」，同样达成单一真相源且可逆 |
| 回归 | 新增 test_factor_eventbus_core_wiring.py（3 用例）；4 个相关测试文件定向 pytest 全绿 |

### D23：`docs/ADR/ADR-027-governed-cross-module-debt.md`

> 跨模块依赖技术债治理：5 条已知 WARN（Accepted）— 来源：docs/ADR/

| 章节 | 内容摘要 |
| --- | --- |
| Context | architecture_check.py --cross-module 门禁实跑 0 FAIL / 5 WARN（2026-09-11）；0 FAIL 表示新越界依赖已被白名单门禁挡住，5 条 WARN 为历史已有依赖处于「漂移状态」 |
| 5 条事实（AST 实测） | ①~④ market_data.infrastructure.market_insight_service → market_insight.domain（config/constants/registry，模块顶层）及 beef_service → crawler.domain.services.CrawlerProcessService（beef_service.py:668,674 惰性 import）——均 infra→domain；⑤ **循环依赖**：market_data.infrastructure.market_sktime.forecast → backtest.infrastructure.finance_metrics（forecast.py:16）+ backtest.infrastructure.regime_service → market_data.infrastructure.easyxt.core.data_api（regime_service.py:16），两条各自在白名单、合起来成环，为真正设计债 |
| Decision | ① 正式认领 5 条 WARN 为受治理技术债（本 ADR 唯一归属记录）；② 门禁维持 WARN 不升 FAIL——技术债只减不增；③ 第 1~4 条低风险观察态不强制重路由，若触发重路由须目标模块先暴露 application/shared seam；④ 第 5 条列为后续有界上下文设计决策，候选拆解二选一：抽共享内核（下沉到 backend.src.shared 或 \_shared_metrics）或单向反转（backtest→market_data 改经 ADR-025 事件总线异步取行情），须配套回归测试后单独排期；⑤ PHASE0 审计文档的「Phase 0」是临时审计代号、非路线图 Phase 0 |
| Consequences | 正面：依赖从漂移变受管控可审计、门禁只减不增、为 Phase 9 云-native 扫清透明度障碍；代价：CI 保留 5 WARN 非全绿、循环债只治理不消灭 |

### D24：`docs/ADR/ADR-028-dual-track-convergence-schedule.md`

> 双轨路由收敛排期与治理（2026-09-11，Accepted）— 来源：docs/ADR/

| 章节 | 内容摘要 |
| --- | --- |
| Context·实测 | AST 扫描：Legacy 轨 8 子包共 **814** 端点装饰器（quant 247/market 158/beef 145/system 145/sktime 55/monitoring 28/performance 19/gateway 17）；DDD 轨 18 域共 **4810** 端点装饰器 |
| Context·文档漂移 5 条 | ① ADR-005 只枚举 4 个 Legacy 域而实际注册 8 个；② router_registry 头部注释自相矛盾（sktime 同时在「冻结」与「永久」两列）；③ 端点计数全 stale（Beef 59/Sktime 21/“87 条路由” vs 实测 145/55/814）；④ ADR-002 状态更新误列 shipping_freight 为永久 Legacy 域（实际已并入 crawler/cattle_global DDD）；⑤ SYSTEM_ARCHITECTURE §1.1/§2.1 同样误列 |
| Decision·权威分类 | 永久保留（不迁移 DDD）：beef(145)、sktime(55)，标记 `# legacy: permanent`；冻结·按需迁移（strangler-fig）：market(158) 优先、monitoring(28) 次之、quant(247)/performance(19) 仅迁移确需变更端点、system(145) 基础设施保留+easyxt 评估、gateway(17) 保留；shipping_freight 已并入 DDD（文档修正非迁移） |
| Decision·治理规则 | 不强制全量迁移（<5 人团队不担 800+ 端点 big-bang）；触发式迁移（实质性变更时顺手迁）；每端点四步（DDD 新增 controller→registry 移除→前端 proxy 更新→回归测试）；永久域永不进迁移清单 |
| Decision·文档纠正 | ADR-005 加 Supplement、ADR-002 状态更新、router_registry 注释改引用本 ADR、SYSTEM_ARCHITECTURE 修正、beef/sktime 路由文件加永久标记 |
| Consequences | 正面：终结三年分类与计数冲突、标记可被 IDE/CI 识别、strangler-fig 可控可逆；market 曾被视为 pilot 候选——**但 ADR-029 已纠正该前提**（端点非冗余/路径不对齐/DDD 未分层），执行前需端点级领域映射+抽干净 api 层且逐批次单独授权。缓解：分类表为唯一基准、迁移 PR 标注 ADR-028、季度复查（计数变化 >10% 告警） |

### D25：`docs/ADR/ADR-029-market-dualtrack-premise-correction.md`

> Market 双轨收敛前提纠正（Accepted）— 来源：docs/ADR/

| 章节 | 内容摘要 |
| --- | --- |
| Context·前提被推翻 | ADR-028 起草时假设 legacy market 与 DDD market_data/market_insight 是「同功能新旧两版」可简单重定向收敛；2026-09-11 端点级审计（AST+handler 逐行比对）证伪 |
| 事实 1 路径不对齐 | legacy `/api/v1/market-data`（market_data_v2_router.py:58）vs DDD `/api/v1/market-data/prices`（market_price_controller.py:33）：同名 /products 全路径不同 URL，删 legacy 不会自然收敛 |
| 事实 2 端点非冗余 | legacy GET /products 参数（factoryNumber/warehouse/quantityMin/priceMin/location/category）走 ProductService 产品主数据；DDD GET /products 参数（dataSource/skuCode/origin/feedingMode/productCategory）走 market_price_service.query_products——过滤维度/底层服务/响应结构均不同，等价性未验证，改指会破坏活跃产品目录功能 |
| 事实 3 DDD 未分层 | market_data 796 端点散布 63 个文件、api/ 仅 3 个干净控制器；market_insight 555 端点全在 domain/config.py 与 infrastructure/\*，`market_insight/api/` 目录**为空（零控制器）**——strangler-fig 依赖的「干净目标层」不存在 |
| 事实 4 前端混调 | market-data.ts:86,134 仍打 legacy /products；market-price.ts→/prices、macro-data.ts→/macro 已切 DDD；products/export/statistics 仍走 legacy |
| Decision | ① 不做「删 legacy 即收敛」假设，每端点先做领域映射（URL/参数/响应 schema 三方比对）；② 先治本：把 market_insight 555 端点及 market_data 散布端点抽进干净 api/ 层（单独排期，非 pilot 级）；③ 端点迁移受控：建等价 handler→回归→撤 legacy，单端点单 PR；④ 仅当确认无调用且 DDD 有等价物才可删 |
| Consequences | ADR-028「market 天然 pilot」降级；market_insight/api 抽层为收敛前置；短期双轨继续并存、门禁维持 0 FAIL/5 WARN 不强行收敛；长期按「先 DDD 分层→再端点级映射→单端点受控迁移」推进 |

### D26：`docs/architecture/SYSTEM_ARCHITECTURE.md`

> ART 量化分析系统架构文档 v3.0.1（2026-07-26，Phase 0-8 全部完成）— 来源：docs/architecture/

| 章节 | 内容摘要 |
| --- | --- |
| §1.1 架构定性 | 模块化单体（非 true 微服务、无进程隔离/独立连接池/故障域隔离）；部署=单体默认+独立部署服务可选（Docker Compose）；代码组织=共享 router_registry，18 个 DDD 域 + 8 个 Legacy 子包（永久保留 beef/sktime，详见 ADR-028）；通信=进程内直接调用（单体）/HTTP（独立部署） |
| §2 系统分层 | Presentation（API Controllers/Pydantic/依赖注入）→ Application（Commands/Queries/UseCase）→ Domain（Entities/VO/Domain Services/Repositories）→ Infrastructure（ORM/缓存/外部 API/调度器） |
| §2.1 双轨制 | Legacy（backend/routers/，8 子包 quant/market/beef/system/sktime/monitoring/performance/gateway，薄路由+Service）与 DDD（backend/src/apps/，19 域 = 18 standard + 1 service-only）；Beef(145)/Sktime(55) 永久保留，其余 6 子包按需 strangler-fig（详见 ADR-028） |
| §3.1 DDD 19 模块清单 | backtest/market_data/trading/monitor/strategies/iam/crawler（含 cattle_global 子模块）/dashboard/futures_discount/llm_settings/macro_analysis/ollama/article/business/crm/datacenter/inventory/code_generator 为 standard，scheduler 为 service-only；另有 shipping_freight（海运运价 CICFI/XSI-C/FBX 三指数）已并入 crawler/cattle_global DDD，非独立 Legacy 包 |
| §3.2/3.3 | standard 模块结构（domain/entities+repositories+services、application/commands+queries、infrastructure、api/controllers+schemas）；Legacy 侧 services/modules/routers/core（lifespan 管理 APScheduler、app_state、safe_api、scheduler_init 遗留爬虫调度） |
| §4 独立部署 | API Gateway 8001（JWT/IP 限流 120 per min/路由转发）→ Quant 8003 / Market 8004 / System 8005 → IAM 8006；服务路由映射表；单体模式 `docker compose up --build`，微服务模式叠 加 docker-compose.microservices.yml |
| §5 前端架构 | 设计令牌 variables.scss、quant 模块 6 子 Store+Facade quant-store、useTable(912 行)/useChart(763 行)/useMultiChart/useFieldPerm、api/createApi 封装 |
| §6 数据架构 | Supabase PostgreSQL 主库（IAM/策略/回测/告警）；unified.db（ORM 业务：backtest/paper_trade/alert/sktime/insight）；logs_db（155 表）/dict_db（478 表）/profit·break_even/21 个业务库/shipping_freight.db；cattle_global 18 个 DB（Brazil/USA/Argentina/Australia/Canada/Climate/Comtrade/EU/FAO/India/Japan/Korea/Mexico/MLA/New_Zealand/UK/Uruguay + 主库）；ORM 16 张表（backtest 族 9 + market_sktime 6 + market_insight forecast_versions 1） |
| §6.3 缓存 | CacheManager L1 内存 LRU + L2 Redis/Valkey（read-through 优雅降级）；SktimeStore L1+L2 SQLite 写穿透 |
| §7 基础设施 | APScheduler 主调度（爬虫/健康检查/数据清理/日报/备份/量化告警，遗留爬虫独立 start_legacy_schedulers；AlertScheduler 已清理）；FastAPI 8001/8002 + Flask 5000 爬虫独立进程；JWT+IP 限流 120/min+开发绕过开关；Prometheus；Redis/Valkey、Backtrader、Playwright（爬虫浏览器自动化） |
| §8 质量门禁 | pytest 6327 passed/0 failed/516 skipped；vitest 1095 passed；vue-tsc 349 errors（目标 0）；ruff 0 新增；后端覆盖率 ~48%（目标 80%）；架构检查 19 模块 0 错 0 警 |
| §9 ADR 摘要 | 表列 ADR-001~008 摘要（注意：其编号-标题映射与 docs/README ADR 索引不一致，见 §3 冲突 X4） |
| §10 演进路线 | Phase 0~8 全部完成（0 设计系统、1 字段权限、2 代码生成器、3 三项目融合、4 性能优化、5 独立部署、6 质量加固、7 前端深化、8 数据整合[SQLAlchemy 2.0+Alembic+TimescaleDB+DatabaseRegistry+Cattle Global 18 DB+shipping_freight.db]）；待推进：覆盖率 48%→80%、Phase 3-5 前端（定时任务 UI/监控大屏）、低优先真正微服务 |

### D27：`docs/architecture/architecture-design.md`

> 整体架构设计文档 v3.0.1（2026-07-26）— 来源：docs/architecture/（精读 §1 概览与领域划分）

| 章节 | 内容摘要 |
| --- | --- |
| §1.1 系统定位 | 面向金融量化交易的数据分析平台：市场数据分析、量化策略管理、因子研究、牛肉产业信息（市场价格监测与爬虫数据）、告警监控 |
| §1.2 技术栈 | 前端 Vue 3+TS+Pinia+Router+Element Plus+Tailwind+ECharts+Monaco+Socket.io；后端 FastAPI(8001)+Flask(5000)+SQLAlchemy+Redis+Supabase+Backtrader+sktime+akshare+APScheduler+Playwright；存储 SQLite(本地)+Redis(缓存)+Supabase(认证) |
| §1.3 业务领域划分 | 8 个 Legacy 域分组（System/Market/Quant/Performance/Monitoring/Gateway/Beef/Sktime）+ DDD 19 模块网格（Article/Backtest/Business/CodeGenerator/Crawler[含牛全球]/CRM/Dashboard/Datacenter/FuturesDiscount/IAM/LLMSettings/MacroAnalysis/MarketData/Monitor/Ollama/Scheduler[svc-only]/Strategies/Trading） |

### D28：`docs/architecture/EXECUTION-SUMMARY-2026-09-11.md`

> 架构一致性审计 + 落地执行总结（全部基于 AST/运行时/git 事实）— 来源：docs/architecture/

| 章节 | 内容摘要 |
| --- | --- |
| 已完成 1 | 跨模块 import 门禁：architecture_check.py 新增 --cross-module，基于 AST 实测基线（11 对跨 app 依赖）建 ALLOWED_CROSS_APP_DEPS 白名单；越界 FAIL、app 级循环/跨层 WARN；实测 0 FAIL / 5 WARN（4 条 infra→domain + 1 条 market_data↔backtest 循环）；不破坏 --all（18 模块 0 错 0 警） |
| 已完成 2 | ADR-016 文档补齐：豁免清单补 market_insight_service.py facade、dashboard_aggregate.py、循环依赖说明、跨模块门禁引用 |
| 已完成 3 | 事件下游接线：语义诚实修正——原草稿让 crawler 直接发 NORMALIZED（假装采集=归一化）已回退；正确做法 crawler 只发 CRAWL_COMPLETED，handle_crawl_completed 作为事件链起点驱动发布 NORMALIZED，handle_normalized_refresh_read_models 订阅刷新读模型（当前仅日志不臆测写库）；补 2 个回归测试 |
| 已完成 4 | ADR-026 双事件总线统一（**该总结记录其状态为 Proposed**，与 ADR-026 文件自身的 Accepted/已落地表述不一致，见 §3 冲突 X5） |
| 验证与提交 | ruff 全过、事件接线测试 6 passed、跨模块门禁 0 FAIL；commit 46a92f07（develop，5 文件） |
| 未解决技术债 | market_data↔backtest 循环依赖（WARN 待解耦）、4 条 infra→domain（WARN）、双事件总线合并（ADR-026 待拍板后实施——同样与 ADR-026 文件状态冲突） |
| 关联交付物 | ADR-025（Accepted 试点落地）、ADR-026（Proposed）、ADR-016、PHASE0-conformance-audit.md、architecture_check.py |

---

## 3. 冲突记录

> 不同资料对同一事实描述矛盾时，**并列保留两个版本**，不做裁决。

| 编号 | 冲突主题 | 版本 A | 出处 A | 版本 B | 出处 B | 差异说明 |
| --- | --- | --- | --- | --- | --- | --- |
| X1 | Legacy 端点计数（Beef/Sktime/Legacy 合计） | Beef 59 / Sktime 21，Legacy「80+ 端点」 | D20，§Context；D3，§9.1；D1，§routers 注释 | Beef 145 / Sktime 55 / Legacy 合计 814 端点装饰器（AST 实测） | D24，§Context；D20，§Supplement 2026-09-11；D26，§2.1 | D24 已宣布为权威计数并指认 D20/D3/D26 旧值为 stale；下游五文档建议采用 ADR-028 实测值，保留旧值仅作历史沿革 |
| X2 | DDD 域数量 | 「共 12 个域」（表格实列 14 行） | D3，§3.7 | 18 个域（4810 端点） | D24，§Context | D1 另表述「13 standard + 1 service-only」「src/apps 列 18 个应用」；D26 表述 19 域（18 standard + 1 service-only）。三处口径不一，需下游核实代码取数 |
| X3 | FastAPI 端口 | FastAPI 主服务 8002（API Gateway 独立部署模式才是 8001） | D1，§技术架构/快速开始；D3，§12.2 | FastAPI (8001) | D27，§1.2；D26，§7.2「8001/8002」 | 疑似单体模式与独立部署模式口径混用，未裁决 |
| X4 | ADR 编号-标题映射 | SYSTEM_ARCHITECTURE §9 表：ADR-004=双轨路由、ADR-005=多级缓存、ADR-006=独立部署、ADR-007=APScheduler、ADR-008=架构模式变体声明 | D26，§9 | docs/README 索引：ADR-004=Repository 层、ADR-005=双轨路由、ADR-006=多级缓存、ADR-007=统一 SQLite（被 012 取代）、ADR-008=独立部署 | D4，§ADR 索引 | 两处 ADR 摘要表编号错位（±1），且 D26 §9 亦自称「ADR-001 前后端分离」与 D4「ADR-001 Supabase Auth」不同；下游引用 ADR 编号必须回源核对文件本体 |
| X5 | ADR-026 状态 | Proposed，「双事件总线合并待拍板后实施」（未解决技术债清单） | D28，§已完成 4、§未解决 | Accepted，2026-09-11 已落地：shared/events 已整体删除、bridge 已迁移、定向测试全绿 | D22，§Status/§落地回填/§回归 | D28 为执行过程快照，D22 文件含落地回填章节；以文件本体为更新版本的可能性高，但保留并列 |
| X6 | 中国牛肉平衡表数据源 | 中国为独立计算（4 段公式法），**不依赖 USDA**；china_beef_cost_benefit 独立于 psd_raw | D6，§数据流/§依赖/§china_beef_cost_benefit | USDA PSD 混合改造：psd_raw(CH) 的 Imports/Exports/Consumption 可**覆盖**硬编码 3 字段（硬编码为主、USDA 参考对比） | D14，§1.1/§1.2 | D14 为「改造方案」（含优雅降级：psd_raw 无数据回退硬编码），D6 为现状 Schema 文档；两者时间点与口径不同，未裁决 |
| X7 | 数据库总数口径 | 22 个 SQLite（统一 DB + 21 个业务 DB） | D1，§数据库路径规范 | unified + logs + dict + profit/break_even + 21 业务库 + shipping_freight + cattle_global 18 个 DB（远超 22） | D26，§6.1 | 统计口径不同（是否含 cattle_global/log/dict/shipping 等），未裁决 |
| X8 | shipping_freight 归属 | ADR-002 状态更新称「3 个 Legacy 域（beef/sktime/shipping_freight）永久保留」 | D24，§Context·文档漂移 4 | shipping_freight 不存在独立 Legacy 包，已并入 crawler/cattle_global（DDD） | D24，§Decision·权威分类；D26，§3.1 | D24 已将其列为必须纠正的文档漂移；保留 ADR-002 旧表述仅作历史记录 |
| X9 | 文档入口自身时效 | docs/README 称 ADR 共 19 篇 | D4，§目录结构/§ADR 索引 | docs/ADR/ 实存 29 个 ADR 文件（ADR-001~029，含 020~024 数据治理系列） | 本次盘点（Glob 实测） | D4 索引未更新 020~029；ADR-025~029 在 D4 中无索引条目 |
| X10 | 「数据周期」语义（功能现状 vs 目标） | 现状：数据周期=数据过滤语义（后端 SQL+前端裁剪） | D5，§A.1 | 目标：数据周期=仅控制 dataZoom 轴窗口，数据全量显示 | D5，§Part B/§Part D | 同一文档内新旧语义并存，属「现状→目标」而非真冲突；下游实现时以 Part B 目标语义 + B.7 不改清单为边界 |
| X11 | 事件归一化发布点 | 原草稿：crawler 采集完成直接发 NORMALIZED | D28，§已完成 3（已回退） | 修正：crawler 只发 CRAWL_COMPLETED，由 handle_crawl_completed 链式驱动发布 NORMALIZED | D28，§已完成 3；D21，§Decision ② | D28 已自我修正并回退，属演进记录而非现役冲突；保留以防下游读到旧版设计 |

---

## 4. 硬指标清单

| 章节 | 硬指标 | 状态 |
| --- | --- | --- |
| §1 | 每份资料有解析状态，失败/跳过注明原因 | ✅ 28 份已解析（D1~D28）+ 4 组跳过条目均注明原因（非重点篇目/补读条件未触发） |
| §2 | 每份文档按章节逐条摘要，每条标注了 `D编号，§章节` | ✅ 28 份逐份按文档自身章节结构摘要，出处可定位到章节/小节/文件行号 |
| §3 | 冲突信息并列保留，不做裁决 | ✅ 11 组冲突（X1~X11）并列保留双版本并标注出处，未裁决 |
| 全文 | 无模板占位符、无填写参考前缀、无事实缺口标记残留 | ✅ |
| 术语 | 沿用主理人启动基线术语（ART/GStack/cattle_global/PSD v2/DDD/双轨路由） | ✅ |

---

## 附录 A：生成流程

### 流程总览

| 步骤 | 动作 | 落入章节 |
| --- | --- | --- |
| Step0 | 读取模板 + 全部原始资料（P0 全量精读，P1 按主理人指定篇目精读，并按三类信息覆盖性检查决定是否补读 deliverables/） | — |
| Step1 | 盘点资料清单，标注解析状态与跳过原因 | §1 |
| Step2 | 逐份打开资料，按自身章节结构逐条摘要并标注出处 | §2 |
| Step3 | 交叉比对不同资料，发现并记录矛盾（含 legacy 与 DDD 路由现状等主理人点名冲突点） | §3 |
| Step4 | 逐项核验硬指标 | §4 |

```mermaid
flowchart LR
    S0[读取模板与资料] --> S1[盘点资料清单]
    S1 --> S2[逐份精读逐章节摘要]
    S2 --> S3[交叉比对记录冲突]
    S3 --> S4[硬指标自检]
```

### 整理原则

1. **逐份精读，不跨文档归并**：摘要按文档自身章节结构组织，不做跨文档的主题重组（那是下游的事）
2. **出处即章节号**：每条摘要标注 `D编号，§章节`，直接映射回原文位置
3. **冲突保留**：矛盾信息并列保留两个版本，不擅自裁决
4. **事实驱动**：以原始资料中的事实为准，不添加主观推断

---

## 附录 B：解析 Skill

- `docx`：Word 类产品/业务文档（本轮未涉及）
- `pdf`：PDF 类规范、手册、报告（本轮未涉及）
- `pptx`：PPT 类方案/汇报（本轮未涉及）
- `xlsx`：Excel 类数据清单、指标表（本轮未涉及）
- 实际解析方式：本项目原始资料全部为 Markdown 文本，直接以文件读取方式精读，无需 office 文档解析链路
