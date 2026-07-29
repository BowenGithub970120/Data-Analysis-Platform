

## 无用文件审计（2026-07-29）

### 结论
全项目扫描发现可安全删除约 1.4 GB 无用文件。

### 最大项
- `data/app/market_prices_backup_20260729.db` — 531MB 完整备份
- `data/app/logs.db` — 205MB 应用日志
- `dist/` + `coverage/` — 121MB 构建产物
- `__pycache__/` + `*.pyc` — 25MB Python 缓存
- `database/rag_index.json` — 4MB 废弃 RAG 索引

### 确认活跃（不删除）
- `backend/beef_crawler/`、`backend/crawlers/` — 活跃爬虫模块
- `backend/scripts/` — 近期更新
- 三个 docker-compose 文件 — 关系清晰无冗余
- `docker/dataease/` — 疑似孤立配置（需确认是否在用）

### 报告位置
`deliverables/engineering-assurance/file-audit-unused-files-2026-07-29.md`
