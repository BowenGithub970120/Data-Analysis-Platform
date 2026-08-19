# 开发规则方案

版本：v1.1  
日期：2026-07-25  
适用范围：本项目所有前端、后端、数据、量化、爬虫、部署、文档变更。

## 1. 总原则

本项目允许高效率 AI 协作开发，但必须有边界、有验证、有记录。

开发原则：

- 小步提交，避免一次性大范围改动。
- 先读代码，再改代码。
- 优先遵循现有架构和目录边界。
- 高风险变更先写方案，不直接改实现。
- 每个变更都要能说明影响范围和回滚方式。
- 能自动验证的必须自动验证；不能验证的必须说明原因。

## 2. 任务分级

### 2.1 A 类：低风险任务，可以快速开发

适合直接实现：

- 文档、README、规范、注释修复。
- `.gitignore`、示例环境变量、CI 路径修正。
- 前端 UI 文案、空状态、加载态、错误提示。
- 小型组件拆分。
- formatter、validator、类型定义整理。
- 测试补充。
- 不改变运行逻辑的 lint、format、导入路径修复。
- 独立脚本、smoke test、检查清单。

要求：

- 只改指定文件或指定目录。
- 不改变业务行为。
- 至少做格式或语法级校验。

### 2.2 B 类：中风险任务，需要先给简短方案

必须先说明方案和影响范围，再实现：

- 新增普通业务接口。
- 新增普通前端页面。
- Store 结构调整。
- API client 重构。
- Service/Repository 抽取。
- 普通数据库查询优化。
- 缓存策略调整。
- 非核心 Docker/CI 改动。

要求：

- 明确涉及模块。
- 明确是否影响 API 契约。
- 明确测试方式。
- 修改后至少跑对应模块测试或静态检查。

### 2.3 C 类：高风险任务，必须先写 ADR 或详细方案

禁止直接 vibe coding：

- 认证、JWT、权限、RBAC、Supabase RLS。
- 通用 SQL 执行、SQL 控制台、数据库元数据接口。
- 数据库 schema、迁移、生产数据同步。
- 用户策略动态执行、沙箱、回测执行引擎。
- 交易、账户、凭据、第三方 Cookie/Token。
- Nginx/Docker 生产代理路径。
- 路由体系大规模收敛。
- Legacy 到 DDD 的大规模迁移。
- 新增队列、缓存、数据库、任务框架。

要求：

- 先写 ADR 或设计方案。
- 说明背景、方案、备选方案、风险、验证、回滚。
- 至少一轮人工确认后再实现。
- 实现必须包含测试或 smoke test。

## 3. AI 协作规则

### 3.1 可以让 AI 直接做的事

- 根据现有代码补测试。
- 整理文档和规范。
- 生成 ADR 草稿。
- 抽取重复 formatter/helper。
- 修复明显路径、注释、配置问题。
- 生成 smoke test 清单。
- 做局部 UI 优化。

### 3.2 让 AI 做代码修改时必须给的约束

推荐提示模板：

```text
只修改以下范围：
- path/to/file1
- path/to/module/

不要修改：
- 认证/权限
- 数据库 schema
- Docker/Nginx 生产代理
- 路由前缀

要求：
- 先读取相关代码
- 遵循现有模式
- 修改后说明影响范围
- 运行可用校验
```

### 3.3 AI 产出的验收标准

必须检查：

- 是否改了超出范围的文件。
- 是否引入新依赖。
- 是否改变 API 路径。
- 是否改变鉴权行为。
- 是否改变数据库结构。
- 是否有硬编码密钥或本地路径。
- 是否跑了对应验证。

## 4. 分支与提交规则

建议分支命名：

```text
codex/docs-xxx
codex/fix-xxx
codex/feature-xxx
codex/refactor-xxx
codex/security-xxx
```

提交粒度：

- 一个提交只解决一个主题。
- 文档、配置、业务代码尽量分开提交。
- 高风险改动必须单独提交，便于回滚。

提交信息建议：

```text
docs: add development rules
fix(ci): correct backend test path
chore(env): clarify production variables
refactor(frontend): extract market formatter
test(backtest): cover invalid strategy params
```

## 5. 目录边界规则

### 5.1 后端

新增标准业务模块优先放在：

```text
backend/src/apps/{domain}/
```

现有 Legacy 模块允许继续维护：

```text
backend/routers/
backend/services/
backend/repositories/
```

规则：

- 新增复杂业务逻辑不得写在 router 函数里。
- Router 只处理 HTTP 协议、schema、依赖注入。
- Service 处理业务编排。
- Repository 处理数据访问。
- Core 只放跨领域基础设施。

### 5.2 前端

规则：

- 页面放 `src/views`。
- 可复用组件放 `src/components`。
- API client 放 `src/api/{domain}`。
- 跨页面状态放 `src/store/modules`。
- 可复用业务逻辑放 `src/composables`。
- 纯工具函数放 `src/utils`。

禁止：

- 页面组件直接写复杂 fetch 流程。
- 页面组件直接拼权限规则。
- 多处重复拼同一 API URL。

## 6. API 开发规则

新增 API 默认使用：

```text
/api/v1/{domain}/{resource}
```

必须：

- 在 `backend/core/router_registry.py` 注册。
- 明确是否需要鉴权。
- 请求和响应使用 schema。
- 列表接口有分页或最大数量限制。
- 前端 API client 与后端路径保持一致。

禁止：

- 新增无鉴权写接口。
- 新增通用高权限 SQL 执行入口。
- 为了前端方便绕过统一 API client。

## 7. 安全开发规则

必须：

- 密钥只放环境变量。
- 日志脱敏 token、cookie、password、secret、authorization。
- 管理接口做角色或权限校验。
- 文件上传检查类型、大小、路径。
- 动态执行能力必须隔离。

禁止：

- 提交 `.env.local`。
- 提交真实数据库、Cookie、Token、模型产物。
- 在前端暴露 service role key。
- 把前端按钮权限当作后端权限。

## 8. 数据与模型资产规则

禁止提交：

- `.db`
- `.db-wal`
- `.db-shm`
- `.pkl`
- `.joblib`
- 真实业务 Excel
- 真实认证 JSON

允许提交：

- 脱敏 seed 数据。
- 小体积 fixture。
- 明确标注 sample 的示例文件。

大模型文件、训练结果、爬虫原始数据应进入：

- 对象存储。
- DVC。
- 制品库。
- 本地忽略目录。

## 9. 测试与验证规则

### 9.1 最小验证矩阵

| 变更类型         | 最小验证                                |
| ---------------- | --------------------------------------- |
| 文档             | 链接和乱码检查                          |
| package.json     | `python -m json.tool package.json`      |
| GitHub Actions   | YAML 解析                               |
| Python 配置/依赖 | `pip install --dry-run` 或说明网络限制  |
| 后端普通逻辑     | `pytest backend/tests/...`              |
| 后端入口/路由    | `python -m py_compile` + API smoke test |
| 前端逻辑         | `pnpm type-check` 或相关 Vitest         |
| Docker/Compose   | `docker compose config`                 |

### 9.2 验证失败处理

如果验证失败：

- 先判断是否由环境缺失、网络限制或真实代码错误导致。
- 环境问题要在最终说明中写清楚。
- 真实代码错误必须修复后再交付。

## 10. 代码评审规则

评审优先级：

1. 安全问题。
2. 数据损坏或越权风险。
3. 运行时错误。
4. API 契约破坏。
5. 性能退化。
6. 可维护性。
7. 风格和命名。

每个 PR 必须回答：

- 改了什么？
- 为什么改？
- 影响哪些模块？
- 是否改变 API、权限、数据结构？
- 如何验证？
- 如何回滚？

## 11. 文档规则

必须更新文档的情况：

- 新增开发流程。
- 新增环境变量。
- 新增部署步骤。
- 新增架构约束。
- 改 API 路径或认证方式。
- 引入新依赖或服务。

文档入口：

- `docs/README.md`：文档索引。
- `docs/guides/development-rules.md`：开发规则。
- `docs/standards/architecture-design-standards.md`：架构设计规范。
- `docs/api/api-conventions.md`：API 细则，待清理后作为 API 主规范。

## 12. ADR 规则

以下事项必须写 ADR：

- 改认证/权限模型。
- 改数据库技术选型。
- 改路由前缀。
- 改部署拓扑。
- 引入任务队列。
- 引入动态执行沙箱。
- 拆分或合并核心模块。

ADR 路径：

```text
docs/architecture/adr/YYYY-MM-DD-title.md
```

## 13. 推荐开发流程

### 13.1 普通任务

```text
明确需求
-> 定位文件
-> 小范围修改
-> 运行最小验证
-> 总结影响范围
```

### 13.2 中风险任务

```text
明确需求
-> 写简短方案
-> 确认影响范围
-> 修改代码
-> 增加或更新测试
-> 运行验证
-> 更新文档
```

### 13.3 高风险任务

```text
明确背景
-> 写 ADR
-> 人工确认
-> 分阶段实现
-> 增加测试和 smoke test
-> 灰度或可回滚发布
-> 复盘
```

## 14. 当前项目优先治理项

短期优先：

- 清理乱码文档。
- 收敛文档入口。
- 修复 CI 与测试路径。
- 建立 ADR 目录。
- 对 SQL 控制台、IAM token、动态策略执行分别写安全方案。

中期优先：

- 收敛 API 路径和代理规则。
- 建立路由契约测试。
- 提升核心模块测试覆盖率。
- 明确 Legacy 保留和迁移清单。

长期优先：

- 数据资产迁出仓库。
- 高风险执行能力沙箱化。
- 建立完整审计与监控链路。
