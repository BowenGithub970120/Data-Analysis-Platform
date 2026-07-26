# ADR-002: 双轨制路由架构 — Legacy + DDD

**日期**: 2026-05-29
**状态**: 已接受
**决定者**: 项目架构小组

---

## 上下文

项目存在两种路由架构并存的情况：
- Legacy 路由（`backend/routers/`）：薄路由 + Service 层模式
- DDD 路由（`backend/src/apps/`）：四层架构 + CQRS 模式

需要决定如何处理这两种架构的关系。

## 决策

采用**双轨制路由架构**，两种架构并存并持续演化：

1. **保留 Legacy 路由**：
   - 不强制重构已有的健康路由
   - 继续维护现有功能
   - 新功能优先考虑 DDD 架构

2. **新开发采用 DDD 架构**：
   - 所有新功能使用 DDD 四层架构
   - 应用 CQRS 模式
   - 遵循领域驱动设计原则

3. **渐进式迁移**：
   - 当 Legacy 路由需要重大重构时，考虑迁移到 DDD
   - 迁移一个，巩固一个，再迁移下一个

## 后果

### 正面
- ✅ **风险可控**：避免大规模重构带来的风险
- ✅ **持续迭代**：新功能采用最佳实践
- ✅ **保留投资**：已有健康路由继续使用

### 负面
- ⚠️ **架构复杂度**：两种架构并存增加复杂度
- ⚠️ **开发者认知**：需要理解两种架构模式
- ⚠️ **技术债务**：需要管理迁移计划

## DDD 四层架构说明

```
api/                  # 接口层（控制器 + Schema）
  ├── controllers.py
  └── schemas.py

application/          # 应用层（命令/查询 + 处理器）
  ├── commands.py
  ├── queries.py
  ├── command_handlers.py
  └── query_handlers.py

domain/               # 领域层（实体 + 值对象 + 领域服务）
  ├── entities.py
  ├── value_objects.py
  ├── repositories.py
  └── services.py

infrastructure/       # 基础设施层（仓储实现）
  └── repositories.py
```

## 相关文档

- [CODE_WIKI.md](../CODE_WIKI.md) - DDD 架构说明
- [architecture-audit-2026-05-21.md](./architecture-audit-2026-05-21.md) - 架构审计报告

