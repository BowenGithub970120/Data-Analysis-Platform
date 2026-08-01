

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

## 数据源修复 Round 2（2026-07-30）

### 验证结论
- Comtrade.db 4MB/14,359 行，断点续传正常
- 5 国（Mexico/Paraguay/Korea/Japan/South Africa）全部有数据，最新 2025-12
- India 空库：UN Comtrade preview API 无 India HS 级别数据（非代码 bug），需替代数据源
- 0 字节旧文件 `data/cattle_global/comtrade.db` 已被 `cattle_comtrade.db` 替代，可清理

### Japan e-Stat 全链路
- 6 阶段完成：Adapter → Collector → 注册 → 前端类型 → 提取器 → 聚合器
- 新增 4 文件：japan_estat.py / japan_estat_collector.py / japan-estat.ts / japan-estat-extractor.ts
- 修改 5 文件：collectors/__init__.py / config.py / cattle-global.ts / fetcher.ts / extractors-core.ts
- 5 张表：slaughter / production / price / inventory / trade（共享 cattle_japan.db）
- 待实测：需申请 e-Stat appId（https://www.e-stat.go.jp/api/）

### 报告位置
`deliverables/engineering-assurance/data-source-fix-round2-2026-07-30.md`

## Global Cattle 全量采集测试（2026-07-31）

### 结论
fetch-all 43 源完成（68 分钟），13 源新增 160,952 行。综合评级 🔴 不通过。

### 阻塞项（P0）
1. `brazil_collector.py:59` — `fetch_brazil_secex()` 参数签名不匹配
2. `argentina_magyp.py:121-126` — fetch_state 7列 vs 6值
3. 错误吞噬 — status 显示 0 失败但实际 5+ 源出错

### 架构问题
- 串行 68 分钟 → 需国家级并行
- SQLite 锁冲突 → 需 WAL + busy_timeout
- 错误吞噬 → 需三级状态码 + 错误分类体系
- 测试债：Adapter 覆盖率 ~6%，并发 0%

### 报告位置
`deliverables/engineering-assurance/cattle-fetch-all-test-2026-07-31.md`
