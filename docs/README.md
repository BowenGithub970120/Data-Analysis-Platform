# 数据分析平台 — 文档中心

> **docs/** 是本项目唯一的权威文档入口。所有技术文档、规范、指南均在此维护。

---

## 快速导航

### 我是新手，从哪开始？

1. [项目手册](project/project-handbook.md) — 了解项目迭代节奏、风险、交付流程
2. [需求文档](project/requirements.md) — 了解功能全景和优先级
3. [开发规则](guides/development-rules.md) — 了解任务分级、AI 协作边界、分支规范

### 我要写代码

| 场景 | 先看 |
| --- | --- |
| 新增后端接口 | [开发规则](guides/development-rules.md) → [API 规范](api/api-conventions.md) → [架构设计规范](standards/architecture-design-standards.md) |
| 新增前端页面 | [开发规则](guides/development-rules.md) → [前端规范](guides/frontend-conventions.md) → [UI 设计系统](design/UI_DESIGN_SYSTEM.md) |
| 修改架构 | [架构设计规范](standards/architecture-design-standards.md) → [系统架构](architecture/SYSTEM_ARCHITECTURE.md) → 必要时写 ADR |
| 提交 PR | [代码审查标准](standards/code-review-standards.md) → [分支策略](standards/branch-strategy.md) |
| 排查故障 | [故障排查](runbooks/troubleshooting.md) → 对应 Runbook |

### 我要做技术决策

| 场景 | 先看 |
| --- | --- |
| 选型/重大变更 | [ADR 索引](#adr-架构决策记录) → 新增 ADR 到 `ADR/` |
| 架构评审 | [架构检查指南](guides/architecture-check-guide.md) → [架构设计规范](standards/architecture-design-standards.md) |

### 我要部署/运维

| 场景     | 先看                                                                 |
| -------- | -------------------------------------------------------------------- |
| 部署     | [部署指南](runbooks/deployment.md)                                   |
| 监控     | [SLO/SLA](runbooks/slo-sla.md) → [运维手册](runbooks/ops-runbook.md) |
| 爬虫故障 | [对应 Runbook](runbooks/)                                            |

---

## 目录结构

| 目录                           | 用途                         | 文档数 |
| ------------------------------ | ---------------------------- | ------ |
| [ADR/](ADR/)                   | 架构决策记录                 | 45     |
| [architecture/](architecture/) | 系统架构设计文档             | 9      |
| [api/](api/)                   | API 规范与接口文档           | 4      |
| [database/](database/)         | 数据库设计文档               | 6      |
| [design/](design/)             | 设计规范（UI/UX/样式）       | 4      |
| [runbooks/](runbooks/)         | 运维手册与故障排查           | 11     |
| [PRD/](PRD/)                   | 产品需求文档与方案           | 10     |
| [guides/](guides/)             | 开发指南与最佳实践           | 7      |
| [standards/](standards/)       | 编码规范与审查标准           | 3      |
| [project/](project/)           | 项目管理（需求/路线图/手册） | 3      |
| [archive/](archive/)           | 已废弃的历史文档             | —      |

---

## ADR（架构决策记录）

| 编号    | 标题                        | 决策日期 | 状态                     |
| ------- | --------------------------- | -------- | ------------------------ |
| ADR-001 | Supabase Auth 选型          | —        | ✅ Accepted              |
| ADR-002 | DDD 模块化单体架构          | —        | ✅ Accepted              |
| ADR-003 | EventBus 解耦模式           | —        | ✅ Accepted              |
| ADR-004 | Repository 层引入           | —        | ✅ Accepted              |
| ADR-005 | Legacy + DDD 双轨制路由     | —        | ✅ Accepted              |
| ADR-006 | L1/L2 多级缓存架构          | —        | ✅ Accepted              |
| ADR-007 | SQLite 统一数据库           | —        | ⚠️ Superseded by ADR-012 |
| ADR-008 | 独立部署服务划分            | —        | ✅ Accepted              |
| ADR-009 | 因子双引擎架构              | —        | ✅ Accepted              |
| ADR-010 | 数据 API 降级链             | —        | ✅ Accepted              |
| ADR-011 | 响应格式标准化              | —        | ✅ Accepted              |
| ADR-012 | 数据库清理去重              | —        | ✅ Accepted              |
| ADR-013 | 异常处理标准化              | —        | ✅ Accepted              |
| ADR-014 | print → logger 迁移         | —        | ✅ Accepted              |
| ADR-015 | FastAPI + Supabase 混合架构 | —        | ✅ Accepted              |
| ADR-016 | DDD 跨域编排豁免规则        | —        | ✅ Accepted              |
| ADR-017 | 统一后端目录结构            | —        | ✅ Accepted              |
| ADR-018 | 爬虫服务整合                | —        | ✅ Accepted              |
| ADR-019 | 前端数据访问层标准化        | —        | ✅ Accepted              |

> **新增 ADR 规范**：编号递增（ADR-015+），文件命名 `ADR-NNN-description.md`，放入 `docs/ADR/`。
>
> **索引维护说明（2026-11-10）**：上表自 2026-07-26 起停更在 ADR-019，ADR-020~056 未登记（既有欠账，本批不扩面补齐）；**最新 ADR 清单以 `docs/ADR/` 目录为准**。本次新增 `ADR-057`（回测 DDD 仓储与单一写者收敛，`Proposed`），并据此把上表文档数刷新为 45。

---

## 核心标准（必读）

| 文档 | 说明 | 更新频率 |
| --- | --- | --- |
| [开发规则](guides/development-rules.md) | 任务分级、AI 协作边界、分支/提交规则 | 按需 |
| [架构设计规范](standards/architecture-design-standards.md) | 架构规则主文档，新增工作的架构准则 | 季度 |
| [代码审查标准](standards/code-review-standards.md) | 审查流程、质量门禁、检查清单 | 按需 |
| [前端规范](guides/frontend-conventions.md) | Vue/TypeScript/Store/组件规范 | 按需 |
| [API 规范](api/api-conventions.md) | API 路由、契约、分页、错误码规范 | 按需 |
| [UI 设计系统](design/UI_DESIGN_SYSTEM.md) | 界面与组件设计一致性规范 | 按需 |

---

## 其他文档入口

### 已废弃：artifacts/ 和 deliverables/

本项目曾有三个文档目录，现已统一为 `docs/` 单一入口：

| 旧目录          | 新定位                 | 说明                                             |
| --------------- | ---------------------- | ------------------------------------------------ |
| `artifacts/`    | **历史归档（只读）**   | 保留早期文档快照，不再维护，仅供考古参考         |
| `deliverables/` | **迭代交付物（临时）** | 当前迭代的产出暂存区，完成后精华内容迁移到 docs/ |

> 根目录的 `CHANGELOG.md`、`CONTRIBUTING.md` 保留，作为项目级元文档。 `CODE_WIKI.md` 和 `DESIGN.md` 内容已融入 docs/，后续可考虑废弃。

---

## 文档维护规则

### 必须更新文档的情况

- 新增/修改 API 路径或认证方式
- 新增环境变量或部署步骤
- 新增/修改架构约束
- 引入新依赖或服务
- 新增开发流程或规范

### 文档状态标签

| 状态              | 含义                           |
| ----------------- | ------------------------------ |
| **Draft**         | 起草中，尚未生效               |
| **Active**        | 生效中，以此为准则             |
| **Deprecated**    | 已废弃，移至 archive/          |
| **Needs Cleanup** | 内容有效但需修复（乱码、格式） |

### 贡献文档

1. 新文档放入对应子目录
2. 更新本 README 的目录结构和索引
3. 文档头部标注版本、日期、状态、负责人

---

> **最后更新**: 2026-11-10（ADR 文档数与索引说明） | **主体更新**: 2026-07-26 | **维护者**: 工程保障团队
