# Cattle Global — 采集失败分级处理 Runbook

**适用版本**: Cattle Global DDD 模式 (v1.x)  
**最后更新**: 2026-08-01  
**作者**: 多库 (Docu) · 技术文档师

---

## 概述

Cattle Global 板块通过 44 个采集器（Collectors）从 62 个外部数据源拉取数据，写入 23 个 SQLite 数据库。采集链路为：

```
前端触发 → FastAPI router (fire-and-forget) → Handler → Collector → Adapter → 外部 API → 写入源 DB
```

采集失败分为三个级别：单源失败、全部失败、外部 API 已知故障。本 Runbook 提供每级故障的诊断、处理和恢复流程。

---

## 1. 单源采集失败

**症状**: 爬虫控制台中某个数据源卡片显示"失败"或持续"运行中"超时，其他数据源正常。

### 1.1 检查步骤

- [ ] **检查数据源健康状态**

  ```bash
  curl -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/sources/{name}/health"
  ```

  响应示例：
  ```json
  {
    "source": "usa",
    "healthy": false,
    "last_fetch": "2026-07-31T08:00:00",
    "last_error": "ConnectionError: HTTPSConnectionPool..."
  }
  ```

- [ ] **查看采集日志**

  ```bash
  curl -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/logs/{name}"
  ```

  或直接查询 SQLite 日志表：

  ```bash
  sqlite3 data/cattle_global.db \
    "SELECT source_name, table_name, status, error_message, started_at, completed_at
     FROM crawl_log
     WHERE source_name='{name}'
     ORDER BY started_at DESC
     LIMIT 10;"
  ```

- [ ] **判断根因**

  | 日志特征 | 根因 | 参考章节 |
  |---------|------|---------|
  | `ConnectionError` / `Timeout` | 网络不通或外部 API 不可达 | §4 常见错误码 |
  | `HTTP 429` | 被外部 API 限流 | §4.1 |
  | `HTTP 503` | 外部服务暂时不可用 | §4.2 |
  | `SQLITE_BUSY` | 数据库锁冲突 | §4.4 |
  | `KeyError: Unknown source` | API Key 未配置 | 检查 `config.py` |
  | 日志为空但状态 "running" | 僵尸 job（服务重启残留） | §1.4 |

### 1.2 重试方法

**方法 A — 前端重试**（推荐，非紧急情况）

- [ ] 在爬虫控制台 (`/system/crawler-console`) 中找到对应的数据源卡片
- [ ] 点击"运行"按钮重新触发采集
- [ ] 观察 WebSocket 进度推送（前端右下角状态栏）
- [ ] 若 30s 无进度更新（WS 断连兜底），按钮自动恢复，可再次点击

**方法 B — API 直接重试**

```bash
curl -X POST -H "Authorization: Bearer $TOKEN" \
  "http://localhost:8000/api/v1/cattle-global/fetch/{name}"
```

响应：
```json
{
  "jobId": "uuid-string",
  "source": "{name}"
}
```

**方法 C — 后端手动重试**（Python，运维脚本）

```python
import asyncio
from backend.src.apps.crawler.cattle_global.application.handlers import build_service

async def retry_source(source_name: str):
    service = build_service()
    handler = service.fetch_source_handler
    result = await handler.handle(source_name)
    print(f"Job created: {result.job_id}")
    return result

asyncio.run(retry_source("usa"))
```

### 1.3 数据清理（重试前可选）

如果需要从干净状态重新采集（避免增量采集跳过已处理的数据）：

- [ ] **清空采集日志**（可选）

  ```bash
  curl -X DELETE -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/logs/{name}"
  ```

- [ ] **重置 checkpoint**（增量采集场景）

  ```bash
  sqlite3 data/cattle_global.db \
    "DELETE FROM crawl_checkpoint WHERE source_name='{name}';"
  ```

  > ⚠️ 重置 checkpoint 后下次采集将从全量模式运行，可能耗时较长。

- [ ] **清空源 DB 中的目标表**（彻底清理）

  ```bash
  # 以美国采集器为例，删除 cattle_usa.db 中某张表的数据
  sqlite3 data/cattle_global/cattle_usa.db \
    "DELETE FROM {table_name};"
  ```

### 1.4 僵尸 Job 清理

服务重启后，`data/cattle_global_jobs.db` 中可能残留状态为 "running" 的僵尸 job（实际协程已不存在）。

- [ ] **查询僵尸 job**

  ```bash
  sqlite3 data/cattle_global_jobs.db \
    "SELECT job_id, status, source_name, created_at
     FROM jobs
     WHERE status='running'
       AND created_at < datetime('now', '-1 hour');"
  ```

- [ ] **手动标记为 interrupted**

  ```bash
  sqlite3 data/cattle_global_jobs.db \
    "UPDATE jobs SET status='interrupted'
     WHERE status='running'
       AND created_at < datetime('now', '-1 hour');"
  ```

---

## 2. 全部采集失败

**症状**: 所有数据源卡片均显示失败，或"一键采集全部"后所有源均无进度。

### 2.1 检查步骤

- [ ] **检查 JobManager 状态**

  ```bash
  curl -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/sources/health"
  ```

  确认所有源是否统一返回异常。

- [ ] **检查后端进程状态**

  ```bash
  # 检查 FastAPI 进程是否存活
  ps aux | grep uvicorn   # Linux/macOS
  # 或
  Get-Process -Name python | Where-Object {$_.CommandLine -like "*uvicorn*"}  # Windows PowerShell
  ```

- [ ] **检查磁盘空间**

  ```bash
  df -h data/              # Linux/macOS
  # 或
  Get-PSDrive -PSProvider FileSystem | Where-Object {$_.Root -like "*Data-analysis*"}  # Windows
  ```

  23 个 SQLite DB 位于 `data/cattle_global/`，确保磁盘使用率 < 80%。WAL 文件膨胀也可能占用额外空间（参考 DB 恢复 Runbook §5）。

- [ ] **检查网络 / VPN 连通性**

  所有外部 API 调用均依赖出网连接，加拿大数据源还需 VPN 代理。

  ```bash
  # 基础连通性测试
  curl -sI https://quickstats.nass.usda.gov/api/ | head -1  # USDA
  curl -sI https://api.stats.govt.nz/                       # 新西兰 Stats NZ

  # VPN 代理测试（加拿大 StatCan）
  curl -sI --proxy http://127.0.0.1:17891 https://www150.statcan.gc.ca/
  ```

- [ ] **检查 API 密钥配置**

  ```bash
  # 确认 .env 或 .env.local 中存在必要密钥
  grep -E "STATS_NZ_API_KEY|STATCAN_PROXY" backend/.env backend/.env.local 2>/dev/null
  ```

### 2.2 逐步恢复

- [ ] **确认后端服务正常** — 如进程不存在，重启 uvicorn
- [ ] **释放磁盘空间** — 清理 WAL 文件、旧日志或归档旧 DB 文件
- [ ] **恢复网络/VPN** — 确保 VPN 隧道已建立（如需访问加拿大数据源）
- [ ] **先测试单个简单源** — 选择一个纯 REST API、无 VPN 的源（如 `brazil`），验证基础链路

  ```bash
  curl -X POST -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/fetch/brazil"
  ```

- [ ] **逐步扩大采集范围** — 按分组逐个恢复：core → climate → shipping → import
- [ ] **最后恢复需要 VPN 的数据源** — 见 §5 VPN 数据源列表

---

## 3. 外部 API 已知故障

**症状**: 外部数据源（USDA NASS、Eurostat、SECEX 等）公告维护或已知宕机，导致特定采集器持续失败。

### 3.1 通知流程

- [ ] **确认故障范围** — 查看 `/sources/health` 确定受影响的数据源列表
- [ ] **通知相关人员** — 在团队沟通渠道（如 Slack/企业微信）公告：
  - 受影响的数据源
  - 预计恢复时间（如外部公告有 ETA）
  - 对 Dashboard 数据的影响范围
- [ ] **在爬虫控制台中标注** — 可暂时在前端 CATTLE_GLOBAL_CARDS 中标记受影响源（非代码方式：团队公告）

### 3.2 暂停采集器

- [ ] **停止正在运行的采集**

  ```bash
  curl -X POST -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/stop/{name}"
  ```

- [ ] **防止用户误触发** — 通知团队成员不要手动点击受影响源的"运行"按钮
- [ ] **（可选）暂停定时任务** — 如有 cron 触发的采集，注释对应行或暂停 cron

  ```bash
  crontab -l | grep cattle-global  # 查看相关 cron
  crontab -e                       # 编辑，注释受影响行
  ```

### 3.3 恢复后重新采集

- [ ] **验证外部 API 已恢复**

  ```bash
  # 根据数据源类型选择对应的验证命令
  curl -sI "https://quickstats.nass.usda.gov/api/get_counts?key=$USDA_KEY"
  curl -sI "https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/"
  ```

- [ ] **从上次中断点恢复**（增量采集自动从 checkpoint 继续）

  ```bash
  curl -X POST -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/fetch/{name}"
  ```

- [ ] **验证数据完整性** — 对比采集前后的行数

  ```bash
  sqlite3 data/cattle_global/cattle_{country}.db \
    "SELECT COUNT(*) FROM {table_name};"
  ```

- [ ] **更新团队通知** — 告知故障已恢复，数据已补充

---

## 4. 常见错误码和解决方案

### 4.1 HTTP 429 — Too Many Requests（限流）

**症状**: 采集日志中出现 `HTTP 429`，通常发生在"一键采集全部"时短时间发送大量请求。

**解决方案**:

- [ ] 等待限流窗口过期（通常 60 秒）
- [ ] 改为分批采集，避免一次性触发全部 44 个采集器
- [ ] 如频繁触发限流，联系外部 API 提供方提升配额
- [ ] 检查各 adapter 是否缺少请求间隔（`asyncio.sleep`），如需要可临时添加：

  ```python
  # 在 adapter 请求之间插入延迟
  await asyncio.sleep(2)  # 2 秒间隔
  ```

### 4.2 HTTP 503 — Service Unavailable（服务不可用）

**症状**: 外部 API 返回 503，通常为临时维护或过载。

**解决方案**:

- [ ] 等待 5-10 分钟后重试（参考 §1.2）
- [ ] 检查外部服务状态页面（如有）
- [ ] 如果持续 > 1 小时，按 §3 外部 API 故障流程处理

### 4.3 ConnectionError / Timeout（网络问题）

**症状**: `HTTPSConnectionPool` 超时或 DNS 解析失败。

**解决方案**:

- [ ] 检查服务器出网连接

  ```bash
  ping -c 3 8.8.8.8
  nslookup quickstats.nass.usda.gov
  ```

- [ ] 检查是否需配置 HTTP 代理（非 VPN 数据源也可能需企业代理）
- [ ] 对加拿大数据源，验证 VPN 隧道状态

  ```bash
  curl -sI --proxy http://127.0.0.1:17891 https://www150.statcan.gc.ca/
  ```

- [ ] 检查 `BaseCollector._fetch_external()` 的 600s 超时是否足够（大文件下载可能不足）

### 4.4 SQLITE_BUSY — 数据库锁冲突

**症状**: 日志中出现 `sqlite3.OperationalError: database is locked`。

**原因**: 23 个 DB 使用 WAL 模式，但并发写入同一 DB 时仍可能出现锁冲突。

**解决方案**:

- [ ] 等待 5-10 秒后自动恢复（WAL 模式下写锁通常短暂）
- [ ] 如果持续出现，检查是否有长时间运行的查询阻塞写入

  ```bash
  sqlite3 data/cattle_global/cattle_usa.db "PRAGMA busy_timeout;"
  ```

- [ ] 设置更长的 busy_timeout

  ```bash
  sqlite3 data/cattle_global/cattle_usa.db "PRAGMA busy_timeout=10000;"
  ```

- [ ] 确保一次只运行一个同源采集任务（JobManager 应阻止重复启动）

---

## 5. 需要 VPN 的数据源列表

以下数据源需要通过 VPN 代理访问。代理配置通过环境变量 `STATCAN_PROXY` 设置。

| 数据源 | source_name | 目标 DB | VPN 要求 | 代理配置 |
|--------|-------------|---------|----------|----------|
| 加拿大 (StatCan) | `canada` | `cattle_canada.db` | ✅ 必需 | `STATCAN_PROXY` 环境变量 |

> **说明**: 基于代码审计（`config.py` 第 110-133 行），当前仅加拿大 StatCan 明确配置了 VPN 代理。其他数据源（如 USDA、Eurostat、SECEX）使用直接 HTTPS 连接。如果实际部署中其他源也需要 VPN，请在 `config.py` 的 `get_proxy_for_source()` 中添加映射。

**VPN 连接验证**:

```bash
# 检查代理是否可达
curl -sI --proxy http://127.0.0.1:17891 https://www150.statcan.gc.ca/ -o /dev/null -w "%{http_code}"

# 应返回 200
```

**VPN 故障时的操作**:

- [ ] 确认 VPN 隧道状态：检查 VPN 客户端连接状态
- [ ] 重启 VPN 隧道：断开后重新连接
- [ ] 如 VPN 长时间不可用，将加拿大源标记为"外部 API 故障"（参考 §3）
- [ ] 加拿大数据不影响 Dashboard 核心展示（11 国平衡表中不含加拿大），可降级处理

---

## 附录 A: 数据源 → DB 映射速查

| 采集器 | source_name | 写入 DB | 采集方式 |
|--------|-------------|---------|----------|
| USACollector | `usa` | `cattle_usa.db` | USDA NASS/ERS/AMS ZIP |
| BrazilCollector | `brazil` | `cattle_brazil.db` | SECEX REST + CEPEA XLS |
| EuropeCollector | `europe` | `cattle_europe.db` | Eurostat SDMX-JSON |
| CanadaCollector | `canada` | `cattle_canada.db` | StatCan CSV (VPN) |
| AustraliaCollector | `australia` | `cattle_australia.db` | MLA API |
| ArgentinaCollector | `argentina` | `cattle_argentina.db` | IPCVA HTML |
| UruguayCollector | `uruguay` | `cattle_uruguay.db` | INAC Playwright |
| JapanCollector | `japan` | `cattle_japan.db` | e-Stat API |
| KoreaCollector | `korea` | `cattle_korea.db` | KREI API |
| NewZealandCollector | `new_zealand` | `cattle_new_zealand.db` | Stats NZ API |
| MexicoCollector | `mexico` | `cattle_mexico.db` | API |
| ParaguayCollector | `paraguay` | `cattle_paraguay.db` | API |
| SouthAfricaCollector | `south_africa` | `cattle_south_africa.db` | API |
| ClimateCollector | `climate` | `cattle_climate.db` | NASA POWER + 气候 |
| ComtradeCollector | `comtrade` | `cattle_comtrade.db` | UN Comtrade API |
| FaoCollector | `fao` | `cattle_fao.db` | FAO API |

完整 44 个采集器列表见 `COLLECTOR_REGISTRY`（`backend/src/apps/crawler/cattle_global/infrastructure/collectors/__init__.py`）。

## 附录 B: 关键端点速查

| 端点 | 方法 | 用途 |
|------|------|------|
| `/api/v1/cattle-global/sources` | GET | 所有数据源状态 |
| `/api/v1/cattle-global/sources/{name}` | GET | 单源状态 |
| `/api/v1/cattle-global/sources/{name}/health` | GET | 单源健康详情 |
| `/api/v1/cattle-global/sources/health` | GET | 所有源健康概览 |
| `/api/v1/cattle-global/fetch/{name}` | POST | 触发单源采集 |
| `/api/v1/cattle-global/fetch-all` | POST | 触发全部采集 |
| `/api/v1/cattle-global/stop/{name}` | POST | 停止采集 |
| `/api/v1/cattle-global/logs/{name}` | GET | 采集日志 |
| `/api/v1/cattle-global/logs/{name}` | DELETE | 清空日志 |
| `/api/v1/cattle-global/ws/progress` | WS | 实时进度推送 |
