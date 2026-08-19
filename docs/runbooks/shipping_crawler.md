# 海运运价爬虫 Runbook

> 最后更新: 2026-07-25状态: 生产运行中

## 概述

海运运价爬虫采集五大全球海运运价指数数据（CICFI/SCFI/CCFI/BDI/BDTI），支持3级降级策略，数据存储在 `shipping_freight.db` 中。已从独立路由迁移至 Cattle Global 的 `/shipping` 子路由下。

## 启动命令

```bash
# 通过 API 手动触发（推荐）
# CICFI 中国进口集装箱运价指数
curl -X POST "http://localhost:8002/api/v1/cattle-global/shipping/crawl/cicfi?triggered_by=manual" \
  -H "Authorization: Bearer <token>"

# SCFI 上海出口集装箱运价指数
curl -X POST "http://localhost:8002/api/v1/cattle-global/shipping/crawl/scfi?triggered_by=manual" \
  -H "Authorization: Bearer <token>"

# CCFI 中国出口集装箱运价指数
curl -X POST "http://localhost:8002/api/v1/cattle-global/shipping/crawl/ccfi?triggered_by=manual" \
  -H "Authorization: Bearer <token>"

# BDI 波罗的海干散货指数
curl -X POST "http://localhost:8002/api/v1/cattle-global/shipping/crawl/bdi?triggered_by=manual" \
  -H "Authorization: Bearer <token>"

# BDTI 波罗的海原油油轮指数
curl -X POST "http://localhost:8002/api/v1/cattle-global/shipping/crawl/bdti?triggered_by=manual" \
  -H "Authorization: Bearer <token>"
```

## 调度位置

- **调度器**: `backend/crawlers/scheduler.py` → `_run_shipping_fetch(source_name)`
- **调度方式**: 通过 `setup_cattle_global_jobs()` 为每个 shipping 源注册定时任务
- **调度频率**: 可通过 `config.json` 配置，默认 daily 09:00
- **采集器**: `backend/src/apps/crawler/cattle_global/shipping/infrastructure/collectors.py` 中的 `COLLECTOR_REGISTRY`
- **执行方式**: `asyncio.run(self._run_shipping_async(source_name))` → `collector._fetch_external(full_refresh=False)`

## 数据位置

| 项目     | 路径                           |
| -------- | ------------------------------ |
| 数据库   | `data/app/shipping_freight.db` |
| 总记录数 | ~137K+                         |

### 表结构

| 表名                  | 说明           | 行数               |
| --------------------- | -------------- | ------------------ |
| `shipping_routes`     | 航线元数据     | 102                |
| `shipping_prices`     | 运价时间序列   | 137,329            |
| `scfis_futures`       | SCFIS 欧线期货 | 1,410              |
| `shipping_crawl_logs` | 采集日志       | 0 (使用 crawl_log) |

## 五大指数说明

| 指数 | 全称 | 发布频率 | 覆盖航线 |
| --- | --- | --- | --- |
| **CICFI** | China Import Containerized Freight Index | 每周 | 进口航线 (欧洲/北美 → 中国) |
| **SCFI** | Shanghai Containerized Freight Index | 每周 | 上海出口航线 |
| **CCFI** | China Containerized Freight Index | 每周 | 中国出口综合指数 |
| **BDI** | Baltic Dry Index | 每日 | 全球干散货 (Capesize/Panamax/Supramax) |
| **BDTI** | Baltic Dirty Tanker Index | 每日 | 全球原油油轮 |

## 3级降级策略

当数据源不可用时，系统按以下优先级自动降级：

| 级别   | 策略              | 触发条件     | 行为                           |
| ------ | ----------------- | ------------ | ------------------------------ |
| **L1** | 主数据源直连      | 正常状态     | 从官方 API/网站直接采集        |
| **L2** | 缓存/历史数据复用 | L1 不可用    | 使用最近一次成功采集的数据填充 |
| **L3** | 备用数据源/代理   | L1+L2 不可用 | 通过第三方数据源或代理采集     |

**降级检测**:

- 采集超时 > 30s → 自动降级
- HTTP 4xx/5xx → 自动降级
- 数据格式解析失败 → 自动降级并告警

## 常见故障

### 1. 数据源不可用 (L1 → L2 降级)

**症状**: 采集日志显示 `HTTP 503` 或连接超时

**原因**: 官方数据源维护或网络问题

**恢复步骤**:

1. 确认系统已自动降级到 L2 或 L3
2. 查看采集日志确认降级级别: `GET /api/v1/cattle-global/shipping/crawl/logs`
3. 等待官方数据源恢复后，手动触发一次全量采集
4. 如超过 24 小时未恢复，检查是否需要更换数据源 URL

### 2. 所有级别均不可用 (L3 失效)

**症状**: 日志显示 3 级降级全部失败，数据出现断层

**原因**: 网络大面积故障或所有数据源同时不可用

**恢复步骤**:

1. 检查服务器网络连接
2. 检查代理/防火墙配置
3. 手动下载数据文件并导入: 使用 shipping import 接口
4. 确认 `shipping_routes` 表数据完整（102 条航线）

### 3. HTML/API 结构变化

**症状**: 采集成功但 `rows_inserted = 0`

**原因**: 数据源网站改版或 API 响应格式变化

**恢复步骤**:

1. 查看对应的 collector 代码
2. 检查数据源网站/API 最新格式
3. 更新 collector 的解析逻辑
4. 使用 `fullRefresh=true` 重新采集

### 4. SCFIS 期货数据缺失

**症状**: `scfis_futures` 表无新数据

**原因**: 上期所 SCFIS 期货数据源可能暂停更新（非交易日）

**恢复步骤**:

1. 确认当天是否为交易日（周一至周五，节假日除外）
2. 检查 `GET /api/v1/cattle-global/shipping/scfis-futures` 端点
3. 如缺失数据，手动触发 SCFIS 采集

## 数据查询

```bash
# 查看最新运价
sqlite3 data/app/shipping_freight.db \
  "SELECT r.route_name, p.index_value, p.price_date, p.source
   FROM shipping_prices p
   JOIN shipping_routes r ON p.route_id = r.id
   ORDER BY p.price_date DESC LIMIT 10"

# 按 Section 统计
sqlite3 data/app/shipping_freight.db \
  "SELECT source, COUNT(*) as cnt, MAX(price_date) as latest
   FROM shipping_prices GROUP BY source"
```

## API 端点

| 端点                                                 | 说明             |
| ---------------------------------------------------- | ---------------- |
| `GET /api/v1/cattle-global/shipping/routes`          | 航线列表         |
| `GET /api/v1/cattle-global/shipping/prices`          | 运价查询         |
| `GET /api/v1/cattle-global/shipping/prices/latest`   | 最新运价         |
| `GET /api/v1/cattle-global/shipping/prices/ranking`  | 涨跌幅排行       |
| `GET /api/v1/cattle-global/shipping/prices/section`  | Section 分组查询 |
| `GET /api/v1/cattle-global/shipping/scfis-futures`   | SCFIS 期货数据   |
| `POST /api/v1/cattle-global/shipping/crawl/{source}` | 手动触发采集     |
| `GET /api/v1/cattle-global/shipping/crawl/logs`      | 采集日志         |
| `GET /api/v1/cattle-global/shipping/stats`           | 数据概览         |

## 监控指标

- **各数据源最新日期**: `GET /api/v1/cattle-global/shipping/stats` → `sources_summary[].latest_date`
- **航线覆盖率**: 102 条航线中多少有有效数据
- **采集成功率**: `GET /api/v1/cattle-global/shipping/crawl/logs`
- **降级告警**: 当 L1 降级到 L2/L3 时触发告警

## 依赖

- 上海航运交易所 (SCFI/CCFI)
- 中国进口集装箱运价指数 (CICFI)
- 波罗的海交易所 (BDI/BDTI)
- 上海国际能源交易中心 (SCFIS 期货)
- `shipping_freight.db` SQLite 数据库
- Cattle Global COLLECTOR_REGISTRY
