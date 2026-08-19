# ADR-008: 独立部署服务划分

| 字段         | 值                                              |
| ------------ | ----------------------------------------------- |
| **Status**   | Accepted                                        |
| **Date**     | 2026-05-22                                      |
| **Deciders** | GStack Team                                     |
| **Tags**     | deployment, microservices, docker, architecture |

## Context

Phase 3 完成后，系统以单体模式运行在 `:8002` 端口。随着业务增长，出现以下需求：

- 量化回测（CPU 密集）与行情查询（I/O 密集）资源竞争
- 爬虫模块内存占用高，影响核心 API 稳定性
- 未来可能需要按业务域独立扩缩容
- 团队规模（≤5 人）无法承担全量微服务架构的运维复杂度

关键约束：

- **模块化单体代码已完成** — 14 个 DDD 模块 + Legacy 路由通过 `router_registry` 松耦合
- **不能重写** — 独立部署必须复用现有代码，不能创建代码副本
- **默认仍为单体** — 开发环境使用单体模式，独立部署为可选方案

### 考虑的方案

| 方案 | 优势 | 劣势 |
| --- | --- | --- |
| **继续单体** | 零运维成本 | 资源竞争无法隔离，扩缩容只能整体扩 |
| **全量微服务** | 完全隔离、独立扩缩 | 运维复杂度爆炸，小团队无法承受 |
| **模块化单体 + 可选独立部署** | 代码复用、按需隔离、渐进演进 | 需要维护 API Gateway 路由配置 |

## Decision

采用 **模块化单体 + 可选独立部署** 模式，通过 Docker Compose 编排。

核心设计：

1. **API Gateway（:8001）** — 统一入口
   - JWT 认证中间件（所有请求必经认证）
   - IP 限流（120 次/分钟）
   - 路由转发到后端服务
   - IAM 权限校验（角色 + 资源级别）

2. **后端服务划分**：

| 服务 | 端口 | 路由前缀 | 职责 |
| --- | --- | --- | --- |
| Quant Service | 8003 | `/api/v1/backtrader`, `/api/v1/strategy`, `/api/v1/factor` | 回测/策略/因子（CPU 密集） |
| Market Service | 8004 | `/api/v1/market-data`, `/api/v1/market-insight` | 行情/洞察（I/O 密集） |
| System Service | 8005 | `/api/v1/inventory`, `/api/v1/crawler`, `/api/v1/articles` | 库存/爬虫/文章 |
| IAM Service | 8006 | `/api/v1/iam/*` | 独立认证服务 |
| Flask Crawler (5000) | 5000 | 爬虫专用端点 | Selenium/Playwright 浏览器自动化爬虫服务，独立进程 |

3. **代码复用机制** — 所有服务共享同一代码库，通过环境变量选择加载哪些模块：

   ```bash
   # 单体模式
   python backend/start_simple.py 8002

   # 独立部署模式
   docker compose -f docker-compose.yml -f docker-compose.microservices.yml up --build
   ```

4. **进程隔离但非微服务** — 服务间通过 HTTP 通信，但共享数据库实例（无独立 DB 连接池），非真正的故障域隔离

## Consequences

### 正面

- 代码零重复，所有服务从同一代码库构建，维护成本最低
- 开发环境用单体（`start_simple.py 8002`），生产环境按需独立部署
- CPU 密集（回测）与 I/O 密集（行情）可独立扩缩容
- 爬虫模块内存异常不影响核心 API

### 负面

- **非真正微服务** — 共享 DB 实例意味着 DB 故障影响所有服务，无物理层故障隔离
- **API Gateway 单点** — Gateway 挂了全站不可用，需要高可用部署
- **路由配置维护** — 新增路由需要同步更新 Gateway 转发规则
- **服务间通信延迟** — 原本进程内调用变为 HTTP 调用，增加约 5-10ms 延迟

### 缓解措施

- API Gateway 部署 2+ 实例 + Nginx 负载均衡
- 服务间调用使用 CircuitBreaker 保护，防止级联故障
- 路由配置通过 `router_registry` 自动生成，减少人工维护
- 未来如需真正微服务，只需为每个服务配置独立 DB 连接池 + 故障域隔离

---

**状态更新 (2026-07-26)**: 本 ADR 已全面实施。Phase 5 独立部署服务已就绪（Docker Compose 双模式），Flask(5000) 爬虫服务已作为独立进程运行。当前 5 个服务（Gateway:8001 + Quant:8003 + Market:8004 + System:8005 + IAM:8006）通过 router_registry 共享代码库，属于模块化单体 + 独立部署模式，非真正微服务。开发环境默认使用单体模式（`start_simple.py 8002`）。
