# Learnings

Corrections, insights, and knowledge gaps captured during development.

**Categories**: correction | insight | knowledge_gap | best_practice

---

## [LRN-20260614-001] insight

**Logged**: 2026-06-14T19:33:00+08:00
**Priority**: high
**Status**: pending
**Area**: backend

### Summary
13 个独立 SQLite 数据库文件造成跨域查询瓶颈和生产部署障碍

### Details
config.py 定义了 13 个 DB_PATH_* 属性指向不同的 SQLite 文件。beef_crawler/db_modules/ 中的 4 个文件绕过 SQLAlchemy ORM 直接使用 sqlite3.connect()。跨域查询需要应用层 JOIN，无法利用数据库约束和索引。

### Suggested Action
ADR-001 已提出分批迁移到 PostgreSQL 的方案。第一批：iam, article, crawler, logs（耦合最低）。同步重写 beef_crawler 的裸 sqlite3 调用。

### Metadata
- Source: architecture_review
- Related Files: backend/core/config.py, backend/beef_crawler/db_modules/
- Tags: database, sqlite, postgresql, migration, tech-debt

---

## [LRN-20260614-002] insight

**Logged**: 2026-06-14T19:33:00+08:00
**Priority**: high
**Status**: pending
**Area**: backend

### Summary
15 个文件违反 config.py 规范直接使用 os.environ.get()，导致配置泄漏

### Details
config.py 明确声明"禁止在 Router/Service 中直接 os.environ.get()"，但 core/auth.py、core/helpers.py、beef_crawler/ 等 15 个文件仍在直接读取环境变量。这导致生产部署时隐性依赖未被声明。

### Suggested Action
ADR-004: 两轮清理。第一轮修复 core/auth.py 和 core/helpers.py（影响面最大），第二轮修复 beef_crawler/。添加 ruff 规则禁止新增 os.environ.get()。

### Metadata
- Source: architecture_review
- Related Files: backend/core/auth.py, backend/core/helpers.py, backend/beef_crawler/
- Tags: config, env-vars, tech-debt

---

## [LRN-20260614-003] insight

**Logged**: 2026-06-14T19:33:00+08:00
**Priority**: high
**Status**: pending
**Area**: backend

### Summary
8/16 DDD 应用缺少专属测试目录，50% 的 DDD 模块无行为保障

### Details
backtest, code_generator, futures_discount, macro_analysis, market_data, monitor, strategies, trading 共 8 个 DDD 应用只有顶层测试覆盖（散落的 test_*.py），没有 apps/<domain>/tests/ 专属目录。macro_analysis 有 12 个 infrastructure 文件（业务逻辑泄漏）但零领域测试。

### Suggested Action
ADR-002 步骤2: 每个缺测试应用补充 tests/apps/<domain>/ 目录，至少 test_entities.py + test_services.py + test_api.py 三个文件。

### Metadata
- Source: architecture_review
- Related Files: backend/src/apps/
- Tags: testing, ddd, tech-debt

---

## [LRN-20260614-004] insight

**Logged**: 2026-06-14T19:33:00+08:00
**Priority**: medium
**Status**: pending
**Area**: backend

### Summary
backend/models/ 的 Pydantic 模型与 DDD domain/entities.py 的 dataclass 语义重复

### Details
backtest.py 和 strategy.py 在 backend/models/ 和 backend/src/apps/*/domain/entities.py 中都有定义，类型不兼容。每次业务变更需要在两处同步修改。

### Suggested Action
ADR-005: 废弃 backend/models/ 目录，将 Pydantic DTO 放到各 DDD 应用的 api/schemas.py，业务实体保留在 domain/entities.py。

### Metadata
- Source: architecture_review
- Related Files: backend/models/, backend/src/apps/*/domain/
- Tags: ddd, models, duplication, tech-debt

---

## [LRN-20260614-005] insight

**Logged**: 2026-06-14T19:33:00+08:00
**Priority**: high
**Status**: pending
**Area**: frontend

### Summary
346 个 Vue 文件由单人维护，组件测试接近为零，重构无安全网

### Details
前端 62 个测试文件集中在 utils/ 和 hooks/ 层。组件和页面测试几乎为零。346 个 .vue 文件 + 412 个 views/ 文件由单人维护，任何重构都依赖手工回归，导致"代码不敢动"恐惧症。

### Suggested Action
ADR-003: 分层测试策略。优先量化分析模块（核心业务），E2E 覆盖 10-15 个关键路径场景。

### Metadata
- Source: architecture_review
- Related Files: src/views/quant-analysis/, src/components/core/
- Tags: testing, frontend, vue, tech-debt
