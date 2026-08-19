# SECEX 巴西贸易数据爬虫 Runbook

> 最后更新: 2026-07-25状态: 生产运行中

## 概述

SECEX 爬虫采集巴西对外贸易秘书处(SECEX)发布的月度牛肉进出口贸易数据，包括出口量、出口额、目的地国家、港口等维度。数据存储在 `cattle_brazil.db` 的 `secex_trade` 表中，是 Cattle Global 巴西模块的核心数据源之一。

## 启动命令

```bash
# 通过 API 手动触发（推荐）
curl -X POST "http://localhost:8002/api/v1/cattle-global/fetch/brazil" \
  -H "Authorization: Bearer <token>"

# 通过前端爬虫控制台触发
# 导航到：爬虫管理 → Cattle Global → Brazil → 点击"采集"

# 全量采集时自动包含 SECEX
curl -X POST "http://localhost:8002/api/v1/cattle-global/fetch-all" \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"fullRefresh": false}'
```

## 调度位置

- **调度器**: `backend/crawlers/scheduler.py` → `setup_cattle_global_jobs()` → `_run_cattle_job("brazil")`
- **调度频率**: 可通过 `config.json` 的 `cattle_global.sources.brazil` 配置
  - 默认 daily，时间 09:00
- **采集器**: `backend/src/apps/crawler/cattle_global/infrastructure/collectors/brazil_collector.py`
- **适配器**: `backend/src/apps/crawler/cattle_global/infrastructure/adapters/brazil_secex.py`

## 数据位置

| 项目     | 路径                                  |
| -------- | ------------------------------------- |
| 主数据库 | `data/cattle_global/cattle_brazil.db` |
| 目标表   | `secex_trade`                         |
| 数据量   | ~183,665 行 (2026-07)                 |

### 相关表

| 表名                     | 说明                       | 行数    |
| ------------------------ | -------------------------- | ------- |
| `secex_trade`            | SECEX 月度贸易明细         | ~183K   |
| `cepea_precos`           | CEPEA 牛价日数据           | ~35.5K  |
| `b3_bgi_futures`         | B3 活牛期货                | ~11.5K  |
| `ibge_slaughter_monthly` | IBGE 月度屠宰              | ~702    |
| `ibge_slaughter_state`   | IBGE 分州屠宰              | ~17.5K  |
| `ipea_*` 系列            | IPEA 价格/屠宰指标 (12 表) | 351-833 |

## 常见故障

### 1. API 403 Forbidden

**症状**: 采集日志显示 `HTTP 403` 或 `Access Denied`

**原因**: SECEX API 需要特定访问权限或 IP 白名单

**恢复步骤**:

1. 确认服务器 IP 在 SECEX API 白名单中
2. 检查 API 密钥/Token 是否过期
3. 如果使用代理，检查代理是否可用
4. 等待 30 分钟后重试（可能是临时速率限制）

### 2. 数据格式变化

**症状**: 采集成功但 `rows_inserted = 0` 或数据字段缺失

**原因**: SECEX 官方可能调整了数据文件格式（CSV/JSON 列名变化）

**恢复步骤**:

1. 查看 `brazil_collector.py` 中的字段映射逻辑
2. 对比 SECEX 官网最新数据文件格式
3. 更新 `brazil_secex.py` 适配器中的字段映射
4. 使用 `fullRefresh=true` 重新采集

### 3. 采集超时

**症状**: 日志显示采集超过 5 分钟无响应

**原因**: SECEX 数据文件较大，网络不稳定

**恢复步骤**:

1. 检查网络连接（SECEX API 可能需要访问巴西政府服务器）
2. 尝试在工作时间外采集（巴西时区 UTC-3）
3. 联系运维检查服务器到巴西的网络延迟

### 4. 数据库写入失败

**症状**: 日志显示 `UNIQUE constraint failed` 或数据库锁

**原因**: 并发采集或数据去重逻辑冲突

**恢复步骤**:

1. 确认没有其他采集任务在同时运行
2. 使用 `fullRefresh=true` 清空后重新采集
3. 检查 `fetch_state` 表的同步状态

## 数据查询

```bash
# 查看 SECEX 最近数据
sqlite3 data/cattle_global/cattle_brazil.db \
  "SELECT * FROM secex_trade ORDER BY date DESC LIMIT 10"

# 按目的地统计出口
sqlite3 data/cattle_global/cattle_brazil.db \
  "SELECT destination_country, SUM(value_usd), COUNT(*)
   FROM secex_trade
   WHERE date >= '2026-01-01'
   GROUP BY destination_country
   ORDER BY SUM(value_usd) DESC"
```

## API 端点

| 端点                                                | 说明                   |
| --------------------------------------------------- | ---------------------- |
| `GET /api/v1/cattle-global/data/brazil/secex_trade` | 分页查询 SECEX 数据    |
| `POST /api/v1/cattle-global/fetch/brazil`           | 手动触发巴西数据采集   |
| `GET /api/v1/cattle-global/sources/brazil/health`   | 查看巴西数据源健康状态 |
| `GET /api/v1/cattle-global/logs/brazil`             | 查看巴西采集日志       |

## 监控指标

- **最近采集时间**: `GET /api/v1/cattle-global/sources/brazil` → `last_collect_at`
- **健康状态**: `GET /api/v1/cattle-global/sources/brazil/health` → `status`
- **数据新鲜度**: SECEX 月度数据通常在次月 10-15 日发布

## 依赖

- SECEX 官方数据 API (巴西对外贸易秘书处)
- `brazil_secex.py` 适配器 (HTTP + pandas 数据处理)
- `brazil_collector.py` 采集器 (cattle_global Collector 模式)
- `cattle_brazil.db` SQLite 数据库
