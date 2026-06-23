# 项目健康审查报告

**日期**: 2026-05-24  
**审查范围**: 全项目（后端 + 前端）

---

## 一、阻塞性问题 🔴

**没有发现阻塞性问题。** 项目当前可正常启动运行。

| 检查项 | 结果 |
|--------|------|
| FastAPI app 启动 (`main.py`) | ✅ 成功，571 条路由 |
| 新 cache 端点注册 | ✅ 11 条（keys 列表/查看/设置/删除/命名空间清除） |
| 新 scheduler 端点 | ✅ 19 条（CRUD + 启停 + 执行日志） |
| login 端点 `request` 参数 | ✅ `login(credentials, request)` 签名正确 |
| 11 个 DDD 模块导入 | ✅ 全部通过 |
| 关键类导入（cache/scheduler/crawler/iam） | ✅ 全部通过 |

---

## 二、代码质量 🟡

### 2.1 ruff 检查
- **640 条提示**，其中 501 条可 `--fix` 自动修复，139 条需手动处理
- 大部分是风格类：yoda-conditions(3)、redundant-open-modes(3)、deprecated-import(3) 等
- **无语法错误、无导入错误**

### 2.2 vue-tsc 类型检查
- **14 个错误**，全部在测试文件：
  - `tableCache.test.ts`：10 个（测试数据缺 `name` 属性）
  - `tableUtils.test.ts`：4 个（测试数据缺 `total` 属性）
  - `customs-database/index.vue`：1 个（`注册日期` 类型 `{}` 不匹配 `string`）
- **均为预存问题，非本次引入**

### 2.3 架构重复
- `core/logs.py` 的 `save_login_log()` 和 `LogsService.create_login_log()` 都写入 `login_logs` 表
- 两者共用同一 DB (`logs.db`) 同一表，**功能上不冲突**
- 建议：中长期将 `save_login_log()` 委托给 `LogsService`，消除代码重复

---

## 三、整洁性问题 🟢

### 3.1 孤儿文件（路由已删但文件残留）

| 文件/目录 | 说明 |
|-----------|------|
| `src/views/system/cron-designer/index.vue` | 路由已从 `system.ts` 移除，文件仍存在 |

### 3.2 空目录

| 目录 | 说明 |
|------|------|
| `.cursor/` | IDE 配置空目录 |
| `backend/db/migrations/` | Alembic 迁移目录为空 |
| `database/data/cache/` | 缓存数据空目录 |
| `database/data/market_sktime_models/` | 空目录 |
| `dist/market-insight/` | 构建产物残留空目录 |
| `public/market-insight/` | 静态资源空目录 |
| `src/assets/images/ceremony/` | 空目录 |
| `src/components/quant-analysis/strategy/` | 空目录 |
| `src/views/backend/monitor/` | 死路径下的空目录 |

### 3.3 可清理的文件

| 文件 | 大小 | 说明 |
|------|------|------|
| `backend/.server.pid` | ~5B | stale PID（进程已不存在） |
| `backend/logs/uvicorn.log` | 未知 | 运行日志 |
| `backend/**/__pycache__/` | 241 目录 | Python 字节码缓存 |
| `dist/` | 46MB | 旧构建产物（可 `npm run build` 重新生成） |
| `node_modules/` | 762MB | npm 依赖（正常范围） |

### 3.4 配置一致性

| 检查项 | 结果 |
|--------|------|
| `.env` 端口配置 | ✅ `VITE_PORT=5173`, `BACKEND_PORT=8002` |
| `BTC_USERNAME/PASSWORD` 在 `.env.local` 中 | ✅ 已从 `.env` 移除 |
| 根 `.env.local` vs `backend/.env.local` 均有 BTC 凭据 | ⚠️ 冗余（爬虫读 `backend/.env.local`，根目录那份可考虑删除） |
| `VITE_SUPABASE_KEY` = `SUPABASE_ANON_KEY` | ⚠️ 重复值 |

---

## 四、总结

| 分级 | 数量 | 处理建议 |
|------|------|----------|
| 🔴 阻塞 | **0** | 无需处理 |
| 🟡 代码质量 | ruff 640 条, vue-tsc 14, 架构重复 1 | 渐进修复，非阻塞 |
| 🟢 整洁性 | 孤儿 1 文件 + 9 空目录 + 若干可清理 | 可批量清理 |

**结论**：项目健康状态良好，无阻塞性问题。整洁性方面有一些可清理的孤儿文件和空目录，建议集中清理但非紧急。
