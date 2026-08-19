# ADR-015: 混合后端架构模式 — FastAPI + Supabase + Flask

**日期**: 2026-05-29 **状态**: 已接受 **决定者**: 项目架构小组

---

## 上下文

在项目早期阶段，我们需要选择后端技术栈，以满足以下需求：

- 用户认证与权限管理
- 复杂的量化分析逻辑
- 高计算量的回测引擎
- 爬虫服务集成
- 快速迭代开发

## 决策

采用**混合架构模式**，将职责分离：

1. **FastAPI (Python)** - 负责核心业务逻辑
   - 复杂的量化分析计算
   - 回测引擎与因子分析
   - 业务数据的 CRUD 操作
   - 自定义 REST API

2. **Flask (Python)** - 负责爬虫服务
   - Selenium/Playwright 浏览器自动化
   - 独立进程运行（端口 5000）
   - 牛肉产业数据采集（roujiaosuo/beeftochina/mooket）
   - 已通过 crawler DDD 模块整合

3. **Supabase BaaS** - 负责基础设施服务
   - 用户认证 (Auth)
   - 实时数据库同步 (Realtime)
   - 文件存储 (Storage)
   - JWT 验证

## 后果

### 正面

- ✅ **开发效率**：Supabase 提供开箱即用的认证与用户管理
- ✅ **专注业务**：FastAPI 专注核心业务逻辑与量化计算
- ✅ **技术风险分散**：业务逻辑与基础设施分离
- ✅ **易于扩展**：Supabase 的 Serverless 特性便于扩展

### 负面

- ⚠️ **双重学习曲线**：需要同时维护两个技术栈
- ⚠️ **职责边界**：需要明确划分 FastAPI 与 Supabase 的职责
- ⚠️ **认证复杂度**：需要在两层之间同步认证状态

## 考虑过的替代方案

1. **纯 FastAPI + PostgreSQL**：
   - 优点：单一技术栈，完整控制权
   - 缺点：需要自己实现认证、用户管理、实时同步等

2. **纯 Supabase + Edge Functions**：
   - 优点：单一平台
   - 缺点：Edge Functions 对复杂量化计算支持有限

## 相关文档

- [CODE_WIKI.md](../CODE_WIKI.md) - 项目架构说明
- [README.md](../README.md) - 项目概述

---

**状态更新 (2026-07-26)**: 本 ADR 决策已全面实施。当前架构为 FastAPI(8001/8002) + Flask(5000) + Supabase 三方协作。Flask 爬虫服务已通过 crawler DDD 模块（含 cattle_global 子模块）整合到统一架构中。爬虫调度由 APScheduler 统一管理，密钥已从 config.json 迁移到环境变量。
