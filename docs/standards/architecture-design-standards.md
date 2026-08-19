# 架构设计规范

版本：v1.1  
日期：2026-07-25  
适用范围：`Data-analysis` 当前 Vue 3 + TypeScript + FastAPI + Flask + Supabase + SQLite/PostgreSQL + 量化/爬虫模块。

## 1. 目标

本规范用于约束后续功能开发、重构和代码评审，目标是让系统在功能继续增长时仍保持：

- 模块边界清晰。
- API 路径稳定。
- 鉴权和数据访问可审计。
- 前后端契约一致。
- 部署行为与开发行为尽量一致。
- 量化、爬虫、数据中心、IAM 等高复杂域可以渐进演进，而不是互相缠绕。

## 2. 总体架构原则

### 2.1 当前架构定位

当前系统按“模块化单体为主，局部独立部署为辅”设计。

- 默认运行形态：单个 FastAPI 后端承载业务 API。
- 前端：Vue 3 SPA，通过同源代理或后端 API 调用服务。
- 数据层：SQLite 用于本地/轻量业务数据，Supabase PostgreSQL 用于生产级数据能力。
- 量化与爬虫：允许保留领域特化实现，但必须通过明确 API、Service 或 Repository 边界对外暴露。

### 2.2 核心设计原则

必须遵守：

- 上层依赖下层，下层不反向依赖上层。
- API 层只做协议适配，不承载复杂业务逻辑。
- 业务规则放在 Service、Application 或 Domain 层，不写进 Vue 页面或 FastAPI 路由函数。
- 数据访问必须经 Repository、数据服务或明确封装的客户端，不在控制器和组件中散落 SQL/表名。
- 新增功能默认使用 `/api/v1/{domain}` 前缀。
- 新增敏感能力默认需要鉴权、审计和最小权限。

禁止：

- 在前端页面组件中直接拼接复杂业务规则。
- 在路由函数中直接写大段数据库查询、文件处理、模型训练或爬虫流程。
- 新增无鉴权的写接口。
- 在代码中硬编码真实密钥、账号、Cookie、Token、生产 URL。
- 把本地数据库、模型文件、上传原始文件作为代码资产提交。

建议：

- 新模块优先走 DDD/CQRS 四层结构。
- 老模块保持稳定，不为了形式统一做无收益搬迁。
- 高风险改动先写 ADR，再落代码。
- 当前 DDD 模块共 19 个（18 standard + 1 service-only），见 `backend/src/apps/` 目录。
- Legacy 域（Beef, Sktime, shipping_freight 等）永久保留，不迁移 DDD。

## 3. 后端分层规范

### 3.1 推荐分层

新业务模块优先采用以下结构：

```text
backend/src/apps/{domain}/
  api/
    controllers.py
    schemas.py
  application/
    commands.py
    command_handlers.py
    queries.py
    query_handlers.py
  domain/
    entities.py
    value_objects.py
    services.py
    repositories.py
  infrastructure/
    repositories.py
    external_clients.py
```

职责划分：

- `api`：HTTP 输入输出、依赖注入、状态码、Pydantic schema。
- `application`：用例编排、事务边界、Command/Query 调度。
- `domain`：实体、值对象、领域规则、领域服务、仓储接口。
- `infrastructure`：数据库实现、外部 API、缓存、文件系统、第三方 SDK。

### 3.2 Legacy 模块规范

现有 `backend/routers/`、`backend/services/`、`backend/repositories/` 中的 Legacy 模块可以继续存在。

允许保留：

- Beef 爬虫域。
- Sktime/Backtrader 等量化引擎域。
- shipping_freight（运价）等业务特殊域。
- 已稳定运行、迁移成本高但边界清楚的模块。

新增代码要求：

- 不得继续扩大“路由直接写业务”的模式。
- Legacy 路由新增复杂逻辑时，至少下沉到 `backend/services/{domain}_service.py`。
- 数据访问至少下沉到 `backend/repositories/` 或领域内 repository。
- 新增公共工具必须放在 `backend/core/` 或 `backend/utils/`，并避免依赖具体业务域。

## 4. API 与路由规范

### 4.1 路径规范

新接口必须使用：

```text
/api/v1/{domain}/{resource}
```

示例：

```text
/api/v1/market-data/products
/api/v1/backtest/runs
/api/v1/iam/users
/api/v1/monitor/alerts
```

例外：

- 健康检查：`/health`、`/api/monitor/health` 可以保留。
- WebSocket：允许使用 `/ws/{domain}`。
- 历史兼容接口可以保留原路径，但不得作为新功能入口。

### 4.2 路由注册

必须通过 `backend/core/router_registry.py` 统一注册后端路由。

新增路由时必须同步：

- router 对象。
- `_EXPECTED_PREFIXES` 中的预期前缀。
- `_ROUTER_GROUPS` 中的注册项。
- 必要的路由契约测试或最小 smoke test。

禁止：

- 在 `main.py`、`app_factory.py` 或业务模块中绕过 registry 私自注册主业务路由。
- 同一资源同时暴露两个不兼容路径。

### 4.3 请求与响应

必须：

- 请求体使用 Pydantic schema。
- 响应结构稳定，字段命名与前端约定一致。
- 列表接口支持分页或显式限制最大行数。
- 错误响应包含可读 `message` 和机器可识别 `code`。

建议响应格式：

```json
{
  "code": 0,
  "message": "ok",
  "data": {},
  "requestId": "..."
}
```

### 4.4 鉴权规则

默认规则：

- 读接口默认需要登录，除非明确列入公开白名单。
- 写接口、导入接口、导出敏感数据接口、任务触发接口必须登录。
- 管理接口必须校验角色或权限。
- 公开接口必须在代码中注明公开原因。

禁止：

- 新增 `POST`、`PUT`、`DELETE` 到公开白名单，除非有单独安全评审。
- 使用前端按钮权限代替后端权限校验。

## 5. 前端架构规范

### 5.1 目录职责

推荐职责：

```text
src/api/          API client 与后端契约
src/store/        Pinia 状态管理
src/views/        页面级容器
src/components/   可复用展示与交互组件
src/composables/  可复用业务组合逻辑
src/hooks/        框架/基础能力 hook
src/utils/        无业务状态工具函数
src/types/        类型定义
```

### 5.2 页面与组件边界

页面组件负责：

- 页面布局。
- 调用 store/composable。
- 处理路由参数。
- 组合业务组件。

页面组件禁止：

- 直接写复杂请求重试逻辑。
- 直接拼接权限规则。
- 直接处理大段数据清洗、模型结果转换、图表数据构造。

复杂逻辑应下沉：

- API 调用：`src/api/{domain}`。
- 跨组件业务状态：`src/store/modules/{domain}`。
- 页面内复用流程：`src/composables/{domain}`。
- 纯函数转换：`src/utils` 或领域 `formatters.ts`。

### 5.3 API client 规范

必须：

- 每个业务域使用独立 API 文件。
- 优先使用统一请求封装，自动携带认证头。
- API 路径与后端 `/api/v1/{domain}` 对齐。

禁止：

- 在 Vue 组件中裸写 `fetch`，除非是很小的局部例外，并有注释说明。
- 在多个文件重复拼同一个 endpoint。
- 将 Supabase service role key 暴露给前端。

### 5.4 状态管理规范

Pinia store 只保存：

- 用户会话摘要。
- 页面需要跨路由保留的状态。
- 业务缓存。
- UI 偏好。

禁止持久化：

- service role key。
- 第三方平台 Cookie。
- 长期有效 access token。
- 未脱敏的交易账号凭据。

如必须持久化用户偏好，应明确使用 localStorage 或 sessionStorage，并说明清理策略。

## 6. 数据访问规范

### 6.1 数据访问入口

后端数据访问必须经以下之一：

- Repository。
- Domain/Application Service。
- 明确封装的 Supabase client。
- 明确封装的 SQLite/PostgreSQL adapter。

禁止：

- 控制器中直接散落 SQL。
- 前端直接调用高权限 SQL 执行能力。
- 通用 SQL 执行接口默认开放。

### 6.2 SQLite 与 Supabase 边界

SQLite 适合：

- 本地开发。
- 缓存型数据。
- 轻量配置。
- 爬虫中间结果。
- 离线分析结果。

Supabase/PostgreSQL 适合：

- 生产主数据。
- 用户、权限、审计。
- 多用户共享数据。
- 需要 RLS 或 SQL 视图治理的数据。

跨库同步必须写清楚：

- 数据源。
- 目标表。
- 幂等策略。
- 失败重试。
- 数据校验方式。

### 6.3 数据资产治理

禁止提交：

- `.db`、`.db-wal`、`.db-shm`。
- `.pkl`、`.joblib`、模型产物。
- 真实业务 Excel 上传文件。
- 真实 Cookie、Token、认证 JSON。

需要保留样例数据时：

- 使用脱敏数据。
- 文件名标注 `sample` 或 `fixture`。
- 控制体积。
- 写明生成方式。

## 7. 安全规范

### 7.1 密钥与凭据

必须：

- 密钥只来自环境变量或密钥管理系统。
- `.env.example` 只放占位符。
- 日志中必须脱敏 password、token、secret、cookie、authorization 等字段。

禁止：

- 提交 `.env.local`、生产 `.env`。
- 在前端代码中出现 service role key。
- 在测试 fixture 中使用真实账号和 Cookie。

### 7.2 SQL 控制台与元数据接口

任何 SQL 控制台能力必须满足：

- 管理员鉴权。
- 只读白名单。
- 最大行数限制。
- 超时限制。
- 审计日志。
- 禁止绕过 RLS 的高权限默认执行。

### 7.3 用户自定义代码执行

用户策略、公式、脚本、爬虫插件等动态执行能力必须满足：

- 独立进程或容器隔离。
- CPU/内存/运行时长限制。
- 禁止任意文件系统和网络访问。
- 明确的 SDK 白名单。
- 记录执行审计。

## 8. 性能规范

### 8.1 后端

必须：

- 外部 API 调用设置超时。
- 大查询分页或限制行数。
- 长任务异步化或任务化。
- 高频接口考虑缓存。

建议：

- 市场数据、模型结果、报表结果使用缓存键。
- 训练、回测、爬虫任务写入任务状态表。
- 对慢查询和慢请求记录日志。

### 8.2 前端

必须：

- 大型组件按路由懒加载。
- Monaco、ECharts、xlsx、jspdf 等大依赖按需加载。
- 图表组件销毁时释放实例。
- 轮询和 WebSocket 在页面卸载时清理。

禁止：

- 页面加载时一次性请求无上限列表。
- 在 watch 中触发无节制请求。
- 在组件渲染路径中做大规模数据计算。

## 9. 部署与运维规范

### 9.1 环境一致性

必须：

- 开发代理和生产代理路径策略一致。
- Docker Compose 配置可通过 `docker compose config`。
- 生产必填环境变量在模板中声明。
- 部署后执行 smoke test。

### 9.2 健康检查

每个可部署服务必须提供：

- 进程健康：服务是否启动。
- 依赖健康：数据库、Redis、关键外部依赖是否可用。
- 只读健康接口不得触发昂贵计算。

### 9.3 日志与监控

必须：

- 请求有 request id。
- 错误日志带 domain、operation、request id。
- 任务类操作记录开始、结束、耗时、结果、失败原因。

建议：

- Prometheus 指标覆盖请求耗时、错误率、任务耗时、缓存命中率。
- 告警区分系统故障、数据源故障、业务阈值告警。

## 10. 测试规范

### 10.1 后端测试

新增后端功能至少覆盖：

- 正常路径。
- 参数校验失败。
- 鉴权失败。
- 核心业务规则。
- Repository 或 Service 的边界情况。

高风险模块必须增加：

- 权限测试。
- SQL 注入/越权测试。
- 任务幂等测试。
- 外部 API 失败降级测试。

### 10.2 前端测试

新增复杂前端逻辑至少覆盖：

- formatter/composable 纯逻辑。
- API client 路径构造。
- Store action 状态流转。
- 关键表单校验。

### 10.3 CI 门禁

CI 至少包含：

- 前端 lint。
- 前端 type-check。
- 前端 build。
- 后端 ruff check。
- 后端 ruff format check。
- 后端 pytest。
- 安全扫描。

覆盖率门槛可以渐进提升，但不得低到失去约束意义。

## 11. 架构决策记录

以下情况必须写 ADR：

- 新增部署形态。
- 引入新的数据库、消息队列、缓存、任务框架。
- 改认证、权限、会话模型。
- 改 API 前缀或路由体系。
- 引入动态代码执行能力。
- 新增跨域数据同步。
- 删除或迁移 Legacy 模块。

ADR 建议放在：

```text
docs/architecture/adr/YYYY-MM-DD-title.md
```

模板：

```text
# ADR: 标题

日期：
状态：提议中 / 已接受 / 已废弃

## 背景
## 决策
## 备选方案
## 影响
## 回滚方案
```

## 12. 代码评审架构清单

每个 PR 至少检查：

- 是否新增或改变 API 路径。
- 是否需要鉴权和权限校验。
- 是否绕过统一路由注册。
- 是否在控制器或组件里写了过多业务逻辑。
- 是否引入新的数据访问路径。
- 是否有硬编码密钥、真实数据或本地路径。
- 是否影响开发/生产代理一致性。
- 是否需要更新 `.env.example`、README 或 smoke test。
- 是否需要新增测试。
- 是否需要 ADR。

## 13. 渐进治理路线

### 13.1 立即执行

- 新增功能按本规范设计。
- 不再扩大无边界 Legacy 代码。
- 统一新增 API 到 `/api/v1/{domain}`。
- 高风险接口默认鉴权。

### 13.2 1-3 个月

- 收敛 Vite proxy 与生产 Nginx proxy 的路径策略。
- 为核心路由建立契约测试。
- 清理数据和模型产物入库风险。
- 补齐认证、SQL 控制台、动态策略执行的安全边界。

### 13.3 3-6 个月

- 明确 Legacy 模块长期保留与迁移清单。
- 将高复杂任务统一纳入任务状态与审计模型。
- 将生产数据资产迁移到数据库、对象存储或制品库。
- 建立正式 ADR 流程和架构评审节奏。

## 14. 附录：当前项目推荐边界

建议长期保留为领域特化模块：

- Beef 爬虫。
- Backtrader 策略与回测引擎。
- Sktime 时间序列分析。

建议逐步收敛为标准 DDD 模块：

- IAM。
- 数据中心。
- 库存/CRM/业务分析。
- 监控告警。
- 市场数据。

建议纳入统一基础设施层：

- 认证与权限。
- 缓存。
- 日志与 request id。
- 指标与健康检查。
- 数据库连接与迁移。
- 外部 API client。

---

> 最后更新: 2026-07-25
