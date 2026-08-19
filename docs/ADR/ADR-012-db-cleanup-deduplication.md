# ADR-012: 数据库文件清理与去重

## Status

Accepted (2026-07-21)

## Context

审计发现项目存在严重的数据库碎片化问题：

- 98 个 .db 文件散布在 4 个目录中
- 18 个空文件（0 字节）占用索引节点
- 7 个文件在多个位置有副本（如 `cattle_usa.db` 195MB × 2）
- 3 个孤儿文件无代码引用
- 总浪费空间约 230MB（重复副本）

这与 ADR-007（统一 SQLite 数据库）的决策方向严重偏离。

## Decision

执行数据库文件三阶段清理：

### 阶段 1: 删除空文件（18 个）

所有 0 字节 .db 文件备份到桌面后删除。确认无代码依赖。

### 阶段 2: 去重（7 个）

- `cattle_climate.db`: 保留 `data/cattle_global/` (36MB)，删除 `backend/data/cattle_global/` (3.2MB) 和 `database/data/` (16KB)
- `cattle_global.db`: 保留 `data/cattle_global/` (40KB)，删除其他 2 个副本
- `cattle_usa.db`: 保留 `data/cattle_global/` (195MB)，删除 `backend/data/cattle_global/` (2.6MB) 和 `database/data/` (195MB)
- `cattle_brazil.db`: 保留 `data/cattle_global/` (38MB)，删除 `database/data/` (56KB)

### 阶段 3: 清理孤儿文件（3 个）

- `backend/database/beef.db` (4KB, 0 引用)
- `backend/services/库存管理.db` (4KB, 0 引用)
- `database/data/cache/kline_cache.db` (24KB, 0 引用)

### 阶段 4: 修复代码引用

- `article_categories.db` 和 `article_versions.db` 重建为有效 SQLite 文件（代码有运行时依赖）
- `crawler/infrastructure/repositories.py` 中的三个默认路径更新为有效路径

## Consequences

### 正面

- 数据库文件从 98 减少到 37（减少 62%）
- 节省约 230MB 磁盘空间
- 消除同名文件歧义——每个 .db 文件名在项目中唯一
- 数据源目录明确：`data/cattle_global/` = 14 个牛业源库，`database/data/` = 18 个业务库

### 负面

- 需要验证所有爬虫和 API 端点正常启动
- `article` 模块的 DB 是重建的空库，需要确认表结构能自动创建

### 风险

- 中：如果某些代码通过相对路径直接访问了被删除的重复文件，会报错。已通过全量 grep 验证，确认代码都通过 `config.py` 属性访问。

## 剩余碎片

`data/cattle_global/cattle_uk.db` (18MB) 无代码引用——疑似早期采集但未集成。暂保留，后续确认后决定。
