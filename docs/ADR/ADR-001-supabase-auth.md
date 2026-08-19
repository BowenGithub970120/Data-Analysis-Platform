# ADR-001: Supabase Auth 选型决策

| 字段         | 值                       |
| ------------ | ------------------------ |
| **Status**   | Accepted                 |
| **Date**     | 2026-05-18               |
| **Deciders** | GStack Team              |
| **Tags**     | auth, supabase, security |

## Context

GStack 数据分析平台需要统一认证方案，覆盖前后端。评估阶段面临以下问题：

- 前端 Vue 3 SPA 需要无刷新 token 管理
- 后端 FastAPI 需要验证请求身份
- 需要 RBAC 权限模型支撑多角色场景
- 团队规模有限，无法投入大量精力自建认证

### 考虑的方案

| 方案 | 优势 | 劣势 |
| --- | --- | --- |
| **自建 JWT** | 完全可控、无外部依赖 | 需自实现 token 旋转/刷新/撤销、密码重置、MFA；安全风险高、维护成本大 |
| **Auth0** | 功能成熟、SaaS 免运维 | 闭源、费用随用户线性增长、数据出境合规风险、定制受限 |
| **Supabase Auth** | 开源可自托管、JWT 原生、与 Supabase 生态集成 | 锁定 Supabase 依赖、自托管需运维 PostgreSQL |

## Decision

选用 **Supabase Auth** 作为统一认证方案。

核心原因：

1. **生态一致性** — 项目已采用 Supabase 作为后端基础设施，Auth 是其原生模块，无额外集成成本
2. **JWT 原生支持** — Supabase Auth 签发 JWT，前端自动管理 token 生命周期（access_token + refresh_token 旋转），后端 FastAPI 通过 `supabase-jwt` 中间件直接验证
3. **开源可自托管** — 基于 PostgreSQL + GoTrue，可在私有化部署场景下完全自托管，避免数据出境
4. **安全能力开箱即用** — 密码重置、邮箱验证、MFA、SSO、Row Level Security (RLS) 均内置
5. **团队效率** — 相比自建 JWT 方案，预计节省 3-4 周开发 + 持续安全维护成本

实现方式：

- 前端：`@supabase/supabase-js` 的 `createClient` 初始化，`supabase.auth.onAuthStateChange` 监听状态
- 后端：FastAPI 中间件解析 Authorization header 中的 JWT，通过 `supabase.auth.get_user()` 验证
- EventBus 解耦：`authEventManager` 负责认证状态变更的事件广播

## Consequences

### 正面

- 认证代码量减少约 60%，无需自实现 token 旋转、刷新、撤销逻辑
- RLS 策略可直接基于 `auth.uid()` 实现，数据库层权限控制更安全
- SSO / OAuth 集成只需配置，无需开发
- 未来自托管迁移路径明确（Supabase 全栈可自托管）

### 负面

- **Supabase 依赖锁定** — 如果未来需要脱离 Supabase 生态，认证模块需要替换，预计 1-2 周迁移成本
- **JWT payload 限制** — Supabase Auth 的 JWT payload 固定结构，自定义 claim 需要通过 `auth.users` 表的 `raw_app_meta_data` 字段
- **自托管运维** — 若选择自托管，需维护 GoTrue + PostgreSQL 实例的高可用

### 缓解措施

- 通过 Repository 层封装 Supabase Auth 调用，降低替换时的改动范围
- 自定义 claim 通过 authEventManager 解耦，避免业务代码直接依赖 JWT 结构
