# Cattle Global — 数据库损坏恢复 Runbook

**适用版本**: Cattle Global DDD 模式 (v1.x)  
**最后更新**: 2026-08-01  
**作者**: 多库 (Docu) · 技术文档师

---

## 概述

Cattle Global 板块使用 **23 个 SQLite 数据库** 存储采集数据，包括：

- **19 个国别 DB**（`data/cattle_global/cattle_{country}.db`）
- **4 个特殊 DB**：
  - `data/app/global_psd.db` — USDA FAS PS&D 供需平衡表
  - `data/app/overseas_live_cattle.db` — CEPEA/CME 活牛价格
  - `data/cattle_global_jobs.db` — 采集任务状态
  - `data/cattle_global.db` — 采集 checkpoint + 日志

所有 DB 使用 **WAL 模式**，连接为**短生命周期**（按需创建、用完关闭）。

---

## 1. 诊断

### 1.1 完整性检查

对疑似损坏的数据库执行完整性检查：

```bash
sqlite3 data/cattle_global/cattle_usa.db "PRAGMA integrity_check;"
```

**期望输出**: `ok`

**非正常输出示例**:

```
*** in database main ***
Page 12345: btreeInitPage() returns error code 11
row 67890 missing from index idx_psd_raw_country
```

- [ ] **对所有 23 个 DB 批量检查**

  ```bash
  for db in data/cattle_global/*.db data/app/global_psd.db data/app/overseas_live_cattle.db data/cattle_global_jobs.db data/cattle_global.db; do
    echo "=== Checking: $db ==="
    sqlite3 "$db" "PRAGMA integrity_check;"
  done
  ```

### 1.2 常见损坏症状

| 症状                                        | 可能原因            | 诊断方法                 |
| ------------------------------------------- | ------------------- | ------------------------ |
| 查询返回 `database disk image is malformed` | 磁盘故障/写入中断   | `PRAGMA integrity_check` |
| 写入报 `SQLITE_CORRUPT`                     | 文件系统损坏        | `PRAGMA integrity_check` |
| 特定表查询极慢                              | 索引损坏            | `REINDEX` 后重新测试     |
| WAL 文件过大 (> 100MB)                      | 长时间未 checkpoint | `PRAGMA wal_checkpoint`  |
| `SQLITE_BUSY` 持续出现                      | 锁残留/WAL 文件异常 | 检查 WAL 和 SHM 文件     |

### 1.3 快速修复尝试（轻度损坏）

- [ ] **重建索引**

  ```bash
  sqlite3 data/cattle_global/cattle_usa.db "REINDEX;"
  ```

- [ ] **执行 WAL checkpoint**（如 WAL 文件异常）

  ```bash
  sqlite3 data/cattle_global/cattle_usa.db "PRAGMA wal_checkpoint(TRUNCATE);"
  ```

- [ ] **导出后重建**（适用于仍可读取的 DB）

  ```bash
  sqlite3 damaged.db ".dump" | sqlite3 new.db
  mv new.db damaged.db
  ```

如果以上步骤无法修复，继续下面的恢复流程。

---

## 2. 从备份恢复

### 2.1 备份位置

> 审计 R10：此前 runbook 引用的备份目录实测不存在，恢复能力形同虚设。已校正为真实存在的备份位置。

| 备份类型 | 路径 | 说明 / 生成方式 |
| --- | --- | --- |
| 每日备份 | `data/backups/cattle_global/daily/` | 由 `scripts/backup_cattle_global.sh` 生成，保留最近 7 天 |
| 采集后快照 | `data/backups/cattle_global/post-fetch/` | 由 `backup_guard.backup_db()` 在破坏性写入（DELETE/DROP/REPLACE）前自动生成 |
| 一次性/审计备份 | `data/cattle_global/_backups_*/` | 历史恢复源（见下），**请勿删除** |
| 损坏现场 | `data/backups/cattle_global/damaged/<ts>/` | 恢复前保留的损坏 DB 现场 |

**一次性/审计备份中可用的恢复源（2026-08-27 复核）**：

| 恢复目标 | 备份文件 | 内容 |
| --- | --- | --- |
| `cattle_global.db::imf_weo` | `data/cattle_global/_backups_fake_residual_2026-08-17/cattle_global.db` | imf_weo 480 行 |
| korea/mexico/paraguay/south_africa 月度表 | `data/cattle_global/_backups_faostat/cattle_{korea,mexico,paraguay,south_africa}_20260817_1419*.db` | 8 张月度表（96/103/105 行，2018-01 ~ 2025-12） |
| 4 国独立库 | `data/cattle_global/_backups_trade_cleanup_2026-08-17/cattle_{country}.db` | 含月度表 + checkpoint |

> ⚠️ 如果 `daily/` 或 `post-fetch/` 目录为空，说明备份机制尚未运行。请立即执行 `scripts/backup_cattle_global.sh` 并确认 §2.2 恢复步骤可用。

### 2.2 恢复步骤

- [ ] **停止所有正在运行的采集任务**

  ```bash
  # 停止所有源
  curl -X POST -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/stop/all"
  ```

- [ ] **备份当前损坏的 DB**（即使损坏，保留现场用于事后分析）

  ```bash
  mkdir -p data/backups/cattle_global/damaged/$(date +%Y%m%d_%H%M%S)
  cp data/cattle_global/cattle_usa.db \
    data/backups/cattle_global/damaged/$(date +%Y%m%d_%H%M%S)/
  ```

- [ ] **选择最佳备份**

  按优先级选择：
  1. 最新的采集后快照（数据最新）
  2. 最新的每日备份（最多丢失 1 天数据）
  3. 最新的每周备份（最多丢失 1 周数据）

  ```bash
  ls -lt data/backups/cattle_global/post-fetch/cattle_usa_*.db | head -5
  ```

- [ ] **验证备份完整性**

  ```bash
  sqlite3 data/backups/cattle_global/daily/cattle_usa_2026-07-31.db "PRAGMA integrity_check;"
  ```

- [ ] **恢复备份**

  ```bash
  cp data/backups/cattle_global/daily/cattle_usa_2026-07-31.db \
    data/cattle_global/cattle_usa.db
  ```

- [ ] **验证恢复后的 DB**

  ```bash
  sqlite3 data/cattle_global/cattle_usa.db "PRAGMA integrity_check;"
  # 检查行数是否合理
  sqlite3 data/cattle_global/cattle_usa.db \
    "SELECT name, (SELECT COUNT(*) FROM [main].['||name||']) AS row_count FROM sqlite_master WHERE type='table';"
  ```

### 2.3 增量数据补充

备份与故障时间点之间的数据需要重新采集：

- [ ] **查询备份时间点**

  ```bash
  # 查看 crawl_checkpoint 中的最后采集时间
  sqlite3 data/cattle_global.db \
    "SELECT source_name, table_name, last_fetched
     FROM crawl_checkpoint
     WHERE source_name='usa'
     ORDER BY last_fetched DESC
     LIMIT 5;"
  ```

- [ ] **触发增量采集**（从 checkpoint 继续）

  ```bash
  curl -X POST -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/fetch/usa"
  ```

  增量采集工具（`incremental_utils.py`）会基于 `crawl_checkpoint` 表中的 `last_key` 和 `last_fetched` 自动确定增量范围。

- [ ] **验证补充数据**

  ```bash
  # 对比恢复前后行数
  sqlite3 data/cattle_global/cattle_usa.db "SELECT COUNT(*) FROM {table_name};"
  ```

---

## 3. 无备份情况：全量重新采集

如果没有任何备份可用，需要从外部 API 全量重新采集。

### 3.1 清空损坏的 DB

- [ ] **确认无可用备份**

  ```bash
  ls data/backups/cattle_global/ 2>/dev/null || echo "No backup directory found"
  ```

- [ ] **移动损坏 DB 作为保留现场**

  ```bash
  mv data/cattle_global/cattle_usa.db \
    data/cattle_global/cattle_usa.db.damaged.$(date +%Y%m%d_%H%M%S)
  ```

- [ ] **重建空 DB**（采集器首次运行时会自动创建表和 Schema）

  ```bash
  sqlite3 data/cattle_global/cattle_usa.db "SELECT 1;"
  # 或直接删除，采集器会自动创建
  ```

- [ ] **清除对应的 checkpoint 和日志**

  ```bash
  sqlite3 data/cattle_global.db \
    "DELETE FROM crawl_checkpoint WHERE source_name='usa';"
  sqlite3 data/cattle_global.db \
    "DELETE FROM crawl_log WHERE source_name='usa';"
  ```

### 3.2 全量重新采集

- [ ] **单源采集**

  ```bash
  curl -X POST -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/fetch/usa"
  ```

- [ ] **监控采集进度**

  ```bash
  # 查看 job 状态
  curl -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/fetch-all/status/{jobId}"

  # 查看实时日志
  curl -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/logs/usa"
  ```

- [ ] **注意限流** — 全量采集可能触发外部 API 限流（尤其是 USDA NASS 大文件下载）。如果采集 `usa`（37 张表），预计耗时较长（可能 > 30 分钟）。建议：
  - 一次只恢复一个源
  - 两次采集之间间隔 ≥ 2 分钟
  - 如果触发 429，等待限流窗口过期后重试

### 3.3 批量恢复多个 DB

如果多个 DB 同时损坏，按优先级恢复：

- [ ] **第一优先级 — 核心数据源**（影响 Dashboard 展示）

  ```bash
  # 11 国平衡表核心数据
  for source in usa brazil argentina uruguay australia new_zealand europe india mexico russia china; do
    echo "=== Starting full fetch for $source ==="
    curl -X POST -H "Authorization: Bearer $TOKEN" \
      "http://localhost:8000/api/v1/cattle-global/fetch/$source"
    sleep 120  # 等待 2 分钟避免限流
  done
  ```

- [ ] **第二优先级 — 气候和贸易数据**

  ```bash
  for source in climate comtrade fao; do
    curl -X POST -H "Authorization: Bearer $TOKEN" \
      "http://localhost:8000/api/v1/cattle-global/fetch/$source"
    sleep 120
  done
  ```

- [ ] **第三优先级 — 其他国别数据**

  ```bash
  for source in japan korea mexico paraguay south_africa uk; do
    curl -X POST -H "Authorization: Bearer $TOKEN" \
      "http://localhost:8000/api/v1/cattle-global/fetch/$source"
    sleep 120
  done
  ```

---

## 4. 恢复后验证

### 4.1 健康检查端点

- [ ] **单源健康检查**

  ```bash
  curl -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/sources/usa/health"
  ```

  期望响应：

  ```json
  {
    "source": "usa",
    "healthy": true,
    "last_fetch": "2026-08-01T12:00:00",
    "last_error": null
  }
  ```

- [ ] **全量健康概览**

  ```bash
  curl -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/sources/health"
  ```

### 4.2 数据库层面验证

- [ ] **验证表结构和行数**

  ```bash
  sqlite3 data/cattle_global/cattle_usa.db \
    "SELECT name, (SELECT COUNT(*) FROM [main].['||name||']) AS row_count
     FROM sqlite_master
     WHERE type='table'
     ORDER BY name;"
  ```

- [ ] **验证关键数据不空**

  ```bash
  # 以美国为例，验证 37 张表中至少核心表有数据
  for table in $(sqlite3 data/cattle_global/cattle_usa.db ".tables"); do
    count=$(sqlite3 data/cattle_global/cattle_usa.db "SELECT COUNT(*) FROM [$table];")
    if [ "$count" -eq 0 ]; then
      echo "⚠️  WARNING: $table is empty!"
    else
      echo "✅ $table: $count rows"
    fi
  done
  ```

- [ ] **验证 `cattle_global_jobs.db` 中无僵尸 job**

  ```bash
  sqlite3 data/cattle_global_jobs.db \
    "SELECT job_id, status, source_name FROM jobs WHERE status='running';"
  # 应返回空
  ```

### 4.3 前端查询验证

- [ ] **验证 Dashboard 数据加载** — 打开 Cattle Global Dashboard (`/cattle-global`)，确认：
  - [ ] 11 国供需平衡表正常展示
  - [ ] 中国板块数据正常
  - [ ] 气候指数（PDSI/SPEI/牧区土壤湿度）有数据
  - [ ] Comtrade 贸易流向图正常
  - [ ] CEPEA/CME 活牛价格图表正常

- [ ] **验证爬虫控制台状态** — 打开爬虫控制台 (`/system/crawler-console`)，确认：
  - [ ] 各数据源卡片状态为"成功"或显示最后成功时间
  - [ ] "一键采集全部"功能可用

---

## 5. WAL 文件问题处理

### 5.1 WAL 膨胀诊断

SQLite WAL 模式下，写入操作先写入 WAL 文件，checkpoint 时合并回主 DB。如果长时间未 checkpoint，WAL 文件会膨胀。

- [ ] **检查 WAL 文件大小**

  ```bash
  ls -lh data/cattle_global/*.db-wal data/app/*.db-wal
  ```

- [ ] **检查 WAL 页数和帧数**

  ```bash
  sqlite3 data/cattle_global/cattle_usa.db "PRAGMA wal_checkpoint;"
  ```

  输出示例：

  ```
  0|1234|5678    ← (busy=0, log=1234, checkpointed=5678)
  ```

  如果 `log` 远大于 `checkpointed`，说明大量数据在 WAL 中未合并。

### 5.2 Checkpoint 方法

- [ ] **PASSIVE checkpoint**（安全，不阻塞读写）

  ```bash
  sqlite3 data/cattle_global/cattle_usa.db "PRAGMA wal_checkpoint(PASSIVE);"
  ```

- [ ] **FULL checkpoint**（阻塞写入直到完成）

  ```bash
  sqlite3 data/cattle_global/cattle_usa.db "PRAGMA wal_checkpoint(FULL);"
  ```

- [ ] **TRUNCATE checkpoint**（合并后截断 WAL 文件）

  ```bash
  sqlite3 data/cattle_global/cattle_usa.db "PRAGMA wal_checkpoint(TRUNCATE);"
  ```

- [ ] **批量 checkpoint 所有 DB**

  ```bash
  for db in data/cattle_global/*.db data/app/global_psd.db data/app/overseas_live_cattle.db data/cattle_global_jobs.db data/cattle_global.db; do
    echo "=== Checkpoint: $db ==="
    sqlite3 "$db" "PRAGMA wal_checkpoint(TRUNCATE);"
  done
  ```

### 5.3 WAL 文件损坏处理

如果 WAL 文件本身损坏（非主 DB 损坏）：

- [ ] **备份当前 WAL 和 SHM 文件**

  ```bash
  cp data/cattle_global/cattle_usa.db-wal data/cattle_global/cattle_usa.db-wal.bak
  cp data/cattle_global/cattle_usa.db-shm data/cattle_global/cattle_usa.db-shm.bak
  ```

- [ ] **删除 WAL 和 SHM 文件**（会丢失 WAL 中未 checkpoint 的数据）

  ```bash
  rm data/cattle_global/cattle_usa.db-wal data/cattle_global/cattle_usa.db-shm
  ```

- [ ] **重新打开 DB 触发恢复**

  ```bash
  sqlite3 data/cattle_global/cattle_usa.db "PRAGMA integrity_check;"
  ```

- [ ] **触发增量采集补充丢失数据**（参考 §2.3）

---

## 6. 特殊数据库恢复

### 6.1 `global_psd.db` 恢复

供需平衡表 DB，包含 `psd_countries`、`psd_commodities`、`psd_raw`、`psd_pull_log` 四张表。

- [ ] **恢复后重新拉取**（USDA FAS PS&D 数据通过 API 获取，不依赖采集器）

  ```bash
  curl -X POST -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/balance-sheet/admin/pull"
  ```

- [ ] **验证拉取状态**

  ```bash
  curl -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/balance-sheet/admin/status"
  ```

### 6.2 `cattle_global_jobs.db` 恢复

任务状态 DB，仅包含 `jobs` 表。

- [ ] **如果损坏，直接删除重建**（数据非关键，可重建）

  ```bash
  rm data/cattle_global_jobs.db
  # 服务重启时 JobManager 会自动创建
  ```

- [ ] **重启后端服务** 以触发自动重建

### 6.3 `overseas_live_cattle.db` 恢复

CEPEA/CME 活牛价格 DB，数据通过 Excel 上传或手动触发获取。

- [ ] **恢复后重新上传或触发采集**

  ```bash
  # 通过前端上传 CEPEA/CME Excel
  # 或通过 API
  curl -X POST -H "Authorization: Bearer $TOKEN" \
    -F "file=@cepea_data.xlsx" \
    "http://localhost:8000/api/v1/market-data/overseas/cepea/upload"
  ```

---

## 附录 A: 数据库文件完整清单

### 国别 DB（19 个）

| DB 文件                  | 路径                  |
| ------------------------ | --------------------- |
| `cattle_argentina.db`    | `data/cattle_global/` |
| `cattle_australia.db`    | `data/cattle_global/` |
| `cattle_brazil.db`       | `data/cattle_global/` |
| `cattle_canada.db`       | `data/cattle_global/` |
| `cattle_china.db`        | `data/cattle_global/` |
| `cattle_climate.db`      | `data/cattle_global/` |
| `cattle_comtrade.db`     | `data/cattle_global/` |
| `cattle_europe.db`       | `data/cattle_global/` |
| `cattle_fao.db`          | `data/cattle_global/` |
| `cattle_global.db`       | `data/cattle_global/` |
| `cattle_japan.db`        | `data/cattle_global/` |
| `cattle_korea.db`        | `data/cattle_global/` |
| `cattle_mexico.db`       | `data/cattle_global/` |
| `cattle_mla.db`          | `data/cattle_global/` |
| `cattle_new_zealand.db`  | `data/cattle_global/` |
| `cattle_paraguay.db`     | `data/cattle_global/` |
| `cattle_russia.db`       | `data/cattle_global/` |
| `cattle_south_africa.db` | `data/cattle_global/` |
| `cattle_uk.db`           | `data/cattle_global/` |
| `cattle_uruguay.db`      | `data/cattle_global/` |
| `cattle_usa.db`          | `data/cattle_global/` |

### 特殊 DB（4 个）

| DB 文件                   | 路径        | 用途                                |
| ------------------------- | ----------- | ----------------------------------- |
| `global_psd.db`           | `data/app/` | USDA FAS PS&D 供需平衡表            |
| `overseas_live_cattle.db` | `data/app/` | CEPEA/CME 活牛价格                  |
| `cattle_global_jobs.db`   | `data/`     | 采集任务状态                        |
| `cattle_global.db`        | `data/`     | 采集 checkpoint + 日志 (SQLAlchemy) |

## 附录 B: 每日备份脚本

已落地为 `scripts/backup_cattle_global.sh`（项目根），用法：

```bash
# 手动执行一次
bash scripts/backup_cattle_global.sh

# 配置 cron 每日执行（建议 02:00，避开采集高峰）
crontab -e
# 0 2 * * * cd /path/to/project && bash scripts/backup_cattle_global.sh >> logs/backup_cattle_global.log 2>&1
```

脚本行为：备份 `data/cattle_global/*.db`（全部 `*.db`，含 `data/app/global_psd.db`）到 `data/backups/cattle_global/daily/<YYYY-MM-DD>/`，保留最近 7 天轮转。
