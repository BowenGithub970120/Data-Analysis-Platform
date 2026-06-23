# xygo-admin 融合落地方案 v3

> **版本**: v3.0（基于 v2 方案 + 实际代码审计修正）
> **日期**: 2026-05-18
> **制定人**: 齐活林（Qi）· 交付总监

---

## 一、v2 方案修正（关键差异）

v2 方案基于目录级对比制定，本次实际读取源码后发现以下修正：

| 项目 | v2 方案 | 实际情况 | 修正 |
|------|---------|---------|------|
| `useTableColumns.ts` | P0 迁移 | **当前项目已有，代码几乎一致** | ❌ 无需迁移 |
| `useTable.ts` | 以 xygo 版为准 | 当前项目已有完整版（5种刷新策略+缓存+AbortController） | ❌ 无需迁移 |
| `useFieldPerm.ts` | P0 迁移 | 当前项目**无**，需迁移 | ✅ 确认迁移 |
| `fieldPermStore` | P0 迁移 | 当前项目**无**，需迁移 | ✅ 确认迁移 |
| 代码生成器前端 | 直接迁移 | 需适配：API 工具类不同（adminRequest→createApi）、部分组件缺失 | ✅ 迁移+适配 |
| `ArtIconSelector` | 未提及 | xygo 有，当前项目**无** | ✅ 需迁移 |
| `ArtFieldEditor` | 未提及 | xygo 有（字段编辑器），当前项目**无** | ✅ 需迁移 |

---

## 二、真正需要做的（去重后）

### 🎯 P0 — 核心差异化能力

| # | 能力 | 工作量 | 说明 |
|---|------|--------|------|
| 1 | **字段级权限**（前端） | 小 | useFieldPerm + fieldPermStore，约 100 行 |
| 2 | **代码生成器前端** | 中 | 7 文件 ~2900 行，需适配 API 层和组件依赖 |
| 3 | **代码生成器后端**（FastAPI） | 大 | 用 Python 重写，读取 information_schema，Jinja2 模板 |
| 4 | **缺失组件补充** | 小 | ArtIconSelector + ArtFieldEditor |

### 📌 P1 — 增强能力

| # | 能力 | 工作量 | 说明 |
|---|------|--------|------|
| 5 | 字段权限 API（FastAPI） | 中 | CRUD + 角色关联 |
| 6 | 定时任务可视化（Cron Designer） | 小 | 组件迁移 + APScheduler 集成 |
| 7 | 监控大屏（安全/性能） | 中 | 基于 Phase 1-4 Prometheus 指标 |

### 📋 P2 — 按需扩展

| # | 能力 | 工作量 | 说明 |
|---|------|--------|------|
| 8 | 会员管理系统 | 大 | 前端页面 + FastAPI 后端 |
| 9 | CMS 文档管理 | 中 | 前端页面 + FastAPI 后端 |
| 10 | 暗黑模式统一 | 小 | quant-common.scss 与 qa-shell 合并 |

---

## 三、分阶段执行计划

### 🔥 Phase 1：字段级权限（2天）

**目标**：让表格列和表单字段可以根据角色动态控制

**前端迁移**（~100 行）：
```
src/hooks/core/useFieldPerm.ts        ← 从 xygo 迁移（64行，微调 import）
src/store/modules/fieldPerm.ts        ← 从 xygo 迁移（38行，改 API 路径）
```

**后端新建**（FastAPI DDD — 放在现有 `iam` 模块中，因为字段权限是 IAM 的一部分）：
```
backend/src/apps/iam/              ← 已有模块，新增字段权限相关文件
  domain/
    entities.py                    ← 新增 FieldPerm 实体
    value_objects.py               ← 新增 PermType 值对象
    repositories.py                ← 新增 FieldPermRepository 接口
    services.py                    ← 新增 FieldPermService 领域服务
  application/
    commands.py                    ← 新增 CreateFieldPermCommand 等
    queries.py                     ← 新增 GetFieldPermsByRoleQuery 等
    command_handlers.py            ← 新增 FieldPermCommandHandler
    query_handlers.py              ← 新增 FieldPermQueryHandler
  infrastructure/
    repositories.py                ← 新增 SQLiteFieldPermRepository 实现
  api/
    controllers.py                 ← 新增 field_perm_router
    schemas.py                     ← 新增 FieldPermRequest/Response
```

**数据库**：
```sql
-- 字段权限表
CREATE TABLE sys_field_perm (
  id SERIAL PRIMARY KEY,
  resource VARCHAR(100) NOT NULL,     -- 资源标识（如路由名）
  field_name VARCHAR(100) NOT NULL,   -- 字段名
  role_id INTEGER REFERENCES sys_role(id),
  perm_type SMALLINT DEFAULT 2,       -- 0=不可见, 1=只读, 2=可编辑
  UNIQUE(resource, field_name, role_id)
);
```

**验收标准**：
- [x] `useFieldPerm('admin_user')` 可过滤表格列
- [x] `isFieldReadonly('salary')` 可控制表单字段
- [x] 超级管理员跳过权限检查
- [x] 后端 API 通过测试
- [x] `iam` 模块仍通过 `architecture_check.py` 检查

---

### 🔥 Phase 2：代码生成器前端迁移（3天）

**目标**：4步向导 UI 在当前项目中可运行

**需迁移文件**：
```
xygo-admin/web/src/views/backend/develop/gen-codes/
  ├── index.vue                        (720行，主页面)
  └── modules/
      ├── create-table-designer.vue    (261行)
      ├── field-config-table.vue       (770行)
      ├── field-library.ts             (570行)
      ├── field-property-panel.vue     (658行)
      ├── history-list.vue             (180行)
      ├── preview-panel.vue            (234行)
      └── relation-field-table.vue     (192行)
```

**需新建文件**：
```
src/api/backend/develop/genCodes.ts    ← API 层（适配 createApi）
src/views/backend/develop/gen-codes/   ← 迁移后的页面
```

**适配工作**：
1. **API 层**：`adminRequest.get/post` → `createApi` 的 `get/post`
2. **组件依赖**：
   - `ArtIconSelector` — 需从 xygo 迁移（约 150 行）
   - `ArtFieldEditor` — 需从 xygo 迁移（约 200 行）
   - `ArtSvgIcon` — 当前项目已有 ✅
3. **i18n**：xygo 用 `$t('table.column.selection')`，当前项目需确认 key 是否存在
4. **路由注册**：`src/views/backend/develop/gen-codes/index.vue` → 菜单路由

**验收标准**：
- [x] 4步向导 UI 正常渲染
- [x] 数据源选择 → 基础配置 → 字段配置 → 预览，步骤可切换
- [x] API 调用返回 mock 数据或连接后端
- [x] vue-tsc 0 errors

---

### 🔥 Phase 3：代码生成器后端（5天）

**目标**：用 FastAPI + DDD + Jinja2 实现，生成代码必须通过 `architecture_check.py`

**⚠️ 架构定位修正**：代码生成器是**开发工具**，不是业务域，但仍需放在 `backend/src/apps/code_generator/` 下，遵循 DDD 四层规范。原因：
1. 当前项目 12 个 DDD 模块全部在 `backend/src/apps/`，新增模块必须一致
2. `architecture_check.py` 会检查所有 `backend/src/apps/` 下的模块
3. 路由通过 `router_registry.py` 统一注册

**核心架构**（严格 DDD 四层 + CQRS）：
```
backend/src/apps/code_generator/
  ├── __init__.py
  ├── domain/
  │   ├── __init__.py
  │   ├── entities.py          ← GenConfig, ColumnConfig 实体 + GenHistory 聚合根
  │   ├── value_objects.py     ← FieldType, GenType, TemplateName 值对象
  │   ├── repositories.py      ← 仓储接口（ABC）
  │   └── services.py          ← CodeGenDomainService（模板渲染、代码组装）
  ├── application/
  │   ├── __init__.py
  │   ├── commands.py          ← CreateGenConfigCommand, BuildCodeCommand 等
  │   ├── queries.py           ← GetTableListQuery, GetColumnListQuery, PreviewCodeQuery 等
  │   ├── command_handlers.py  ← CommandHandler（保存配置、执行生成、创建表）
  │   └── query_handlers.py   ← QueryHandler（查询表/字段/预览代码/历史记录）
  ├── infrastructure/
  │   ├── __init__.py
  │   ├── repositories.py      ← SQLite 实现（GenHistory 持久化）
  │   ├── db_introspector.py   ← 读取 PostgreSQL information_schema
  │   ├── template_engine.py   ← Jinja2 模板加载 + 渲染引擎
  │   └── file_writer.py       ← 文件写入（安全检查 + 覆盖保护）
  ├── api/
  │   ├── __init__.py
  │   ├── controllers.py       ← FastAPI Router（12 个端点）
  │   └── schemas.py           ← Pydantic 请求/响应模型
  └── templates/               ← Jinja2 代码模板（非 Python 模块）
      ├── fastapi/
      │   ├── router.py.j2          ← API 路由模板（生成 domain/application/infrastructure/api 四层）
      │   ├── service.py.j2         ← 应用服务模板
      │   ├── repository.py.j2      ← 仓储模板
      │   ├── model.py.j2           ← SQLAlchemy Model 模板
      │   ├── schema.py.j2          ← Pydantic Schema 模板
      │   ├── entities.py.j2        ← Domain 实体模板
      │   ├── value_objects.py.j2   ← 值对象模板
      │   ├── commands.py.j2        ← CQRS 命令模板
      │   └── queries.py.j2         ← CQRS 查询模板
      └── vue/
          ├── api.ts.j2             ← 前端 API 层模板
          ├── list.vue.j2           ← 列表页模板
          ├── edit.vue.j2           ← 编辑弹窗模板
          └── types.ts.j2           ← TypeScript 类型模板
```

**API 端点**（与 xygo 前端对齐）：
```
GET  /api/code-gen/selects         ← 获取选项（生成类型/表单组件/查询方式）
GET  /api/code-gen/table-select    ← 获取数据库表列表
GET  /api/code-gen/column-list     ← 获取表字段列表
GET  /api/code-gen/list            ← 生成记录列表
GET  /api/code-gen/view            ← 获取配置详情
POST /api/code-gen/edit            ← 保存生成配置
POST /api/code-gen/delete          ← 删除生成配置
POST /api/code-gen/preview         ← 预览代码
POST /api/code-gen/build           ← 执行生成
POST /api/code-gen/create-table    ← 创建数据表
POST /api/code-gen/sync-fields     ← 同步字段
POST /api/code-gen/execute-ddl     ← 执行 DDL
```

**生成的代码结构（DDD 规范）**：
```
backend/src/apps/{module}/
  domain/
    entities/{name}.py
    repositories/{name}.py
    services/{name}.py
  application/
    commands.py
    queries.py
    command_handlers.py
    query_handlers.py
  infrastructure/
    repositories.py
  api/
    controllers.py
    schemas.py

src/
  api/backend/{module}/{name}.ts
  views/backend/{module}/{name}/
    index.vue
    edit.vue
  types/{module}/{name}.ts
```

**验收标准**：
- [x] 选择数据库表 → 读取字段 → 生成 DDD 架构代码
- [x] 预览面板可查看生成代码
- [x] 生成代码通过 vue-tsc 和 ruff 检查
- [x] 生成代码通过 `architecture_check.py --all` 检查（0 错误 0 警告）
- [x] 覆盖保护：已存在文件默认不覆盖
- [x] `code_generator` 模块自身通过 `architecture_check.py` 检查

---

### 📌 Phase 4：定时任务可视化（2天）

**迁移**：
- `art-cron-designer` 组件（xygo 独有）
- Cron 表达式解析/生成前端

**新建后端**：
- APScheduler 任务管理 API（CRUD + 启停 + 日志）
- 任务持久化到数据库

---

### 📌 Phase 5：监控大屏（3天）

**基于已有 Prometheus 指标**：
- HTTP 延迟热力图
- 慢请求 Top N
- 缓存命中率曲线
- DB 查询耗时分布
- CircuitBreaker 状态变更
- 系统资源占用

---

## 四、工作量估算

| Phase | 内容 | 前端 | 后端 | 总计 |
|-------|------|------|------|------|
| 1 | 字段级权限 | 0.5天 | 1.5天 | **2天** |
| 2 | 代码生成器前端 | 2天 | 0.5天(mock) | **2.5天** |
| 3 | 代码生成器后端 | 0.5天 | 4.5天 | **5天** |
| 4 | 定时任务可视化 | 1天 | 1天 | **2天** |
| 5 | 监控大屏 | 2天 | 1天 | **3天** |
| **合计** | | | | **~14.5天** |

---

## 五、执行策略

### 建议执行顺序

```
Phase 1（字段权限）→ Phase 2（代码生成器前端）→ Phase 3（代码生成器后端）
                                                  ↓
                                           Phase 4/5 可并行
```

**关键依赖**：
- Phase 2 的代码生成器前端可以先用 mock API 开发，不依赖 Phase 3
- Phase 1 是独立的，可以随时开始
- Phase 4/5 互不依赖，可与 Phase 3 并行

### 每个 Phase 内部流程

采用**快速模式**（工程师直接实现 + QA 验证），因为这些任务的边界清晰，不需要完整的 PRD/架构阶段。

---

## 六、技术决策记录

| 决策 | 选择 | 理由 |
|------|------|------|
| 后端语言 | **仅 FastAPI + Python** | 量化引擎是 Python，Go 后端引入会导致双语言维护混乱 |
| 字段权限归属 | 放在 `iam` 模块内 | 字段权限是 IAM 的一部分，避免创建碎片化模块 |
| 代码生成器归属 | `backend/src/apps/code_generator/` | 必须遵循 DDD 四层规范，通过 architecture_check |
| 代码生成器模板引擎 | Jinja2 | Python 生态标准，与 FastAPI 契合 |
| 数据库元数据读取 | `information_schema` | PostgreSQL 原生支持，无需额外依赖 |
| 字段权限存储 | SQLite（与其他 IAM 数据一致） | 当前项目 IAM 用 SQLite，保持一致 |
| 前端 HTTP 工具 | createApi | 当前项目规范，只暴露 post/get/req |
| 代码生成器 DDD 规范 | 与 `architecture_check.py` 一致 | 生成的代码必须能通过架构检查 |
| Go 后端 | **不引入** | 双语言后端维护成本高，量化核心无法用 Go 重写 |
