# Cattle Global — 部署检查清单

**适用版本**: Cattle Global DDD 模式 (v1.x)  
**最后更新**: 2026-08-30  
**作者**: 多库 (Docu) · 技术文档师

---

## 概述

本清单覆盖 Cattle Global 板块的完整部署流程，包括部署前准备、部署中验证、部署后冒烟测试和回滚步骤。

Cattle Global 系统涉及：

- **后端**: FastAPI + 44 个采集器 + 23 个 SQLite DB
- **前端**: Vue 3 + Pinia Store + WebSocket
- **数据库**: 23 个 SQLite 文件（`data/cattle_global/` + `data/app/`）
- **外部依赖**: 22 个 adapter 连接的外部 API（部分需 VPN）

---

## 0. Go/No-Go 门禁卡（强制）

> 部署前必须显式逐项通过，**任一不满足即中止部署**。门禁卡由 SRE/发布负责人确认。（审计 R10：连续勾选清单无法发现"备份目录空转 / 数据被清空"类事件，故改为阻断式门禁。）

| # | 阻断项 | 检查命令 / 判定 | 通过 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| G1 | 备份目录存在且非空 | `test -d data/backups/cattle_global/daily && test -n "$(ls -A data/backups/cattle_global/daily 2>/dev/null)"`（至少一个非空每日备份） | ☐ |
| G2 | integrity_check 全 ok | `for db in data/cattle_global/*.db data/app/global_psd.db; do r=$(sqlite3 "$db" "PRAGMA integrity_check;"); [ "$r" != "ok" ] && echo "CORRUPT: $db"; done`（无 CORRUPT 输出即通过） | ☐ |
| G3 | 无 running job | `sqlite3 data/cattle_global_jobs.db "SELECT count(*) FROM jobs WHERE status='running';"`（应返回 0） | ☐ |
| G4 | 无未备份破坏性变更 | 审查本次 diff 中 `DELETE / DROP / TRUNCATE / REPLACE / RENAME` 类改动，确认对应表已有备份或明确重采路径：`git diff origin/main...HEAD --stat` + `git diff origin/main...HEAD | grep -E "DELETE FROM | DROP TABLE | TRUNCATE | REPLACE INTO | RENAME TO"` | ☐ |
| G5 | 新鲜度基线已记录 | `test -s data/cattle_global/_freshness_baseline.json`（由 `freshness_scan.py` 首次运行生成；缺失则先跑一次） | ☐ |

**门禁结论**：□ **GO**　□ **NO-GO**

> 若任一 ☐ 未勾选 → **NO-GO，禁止部署**。先解决阻断项（补齐备份、清理 running job、为破坏性变更加备份/回灌路径、建立新鲜度基线），再重新执行门禁。

---

## 1. 部署前准备

### 1.1 数据库备份

- [ ] **备份所有 23 个 SQLite 数据库**

  ```bash
  BACKUP_DIR="data/backups/cattle_global/pre-deploy/$(date +%Y%m%d_%H%M%S)"
  mkdir -p "$BACKUP_DIR"

  # 备份国别 DB
  for db in data/cattle_global/*.db; do
    if [ -f "$db" ]; then
      name=$(basename "$db" .db)
      sqlite3 "$db" "VACUUM INTO '$BACKUP_DIR/${name}.db';"
      echo "✅ Backed up: $name"
    fi
  done

  # 备份特殊 DB
  for db in data/app/global_psd.db data/app/overseas_live_cattle.db data/cattle_global_jobs.db data/cattle_global.db; do
    if [ -f "$db" ]; then
      name=$(basename "$db")
      sqlite3 "$db" "VACUUM INTO '$BACKUP_DIR/${name}';"
      echo "✅ Backed up: $name"
    fi
  done

  echo "=== Backup complete: $BACKUP_DIR ==="
  ```

- [ ] **验证备份完整性**

  ```bash
  for db in "$BACKUP_DIR"/*.db; do
    result=$(sqlite3 "$db" "PRAGMA integrity_check;")
    if [ "$result" != "ok" ]; then
      echo "❌ Backup corrupt: $db — $result"
      exit 1
    fi
  done
  echo "✅ All backups verified"
  ```

- [ ] **记录部署前 DB 行数快照**（用于部署后对比）

  ```bash
  echo "=== Pre-deploy row counts ===" > /tmp/pre_deploy_counts.txt
  for db in data/cattle_global/*.db data/app/global_psd.db data/app/overseas_live_cattle.db; do
    if [ -f "$db" ]; then
      echo "--- $(basename "$db") ---" >> /tmp/pre_deploy_counts.txt
      sqlite3 "$db" \
        "SELECT name, (SELECT COUNT(*) FROM [main].['||name||']) FROM sqlite_master WHERE type='table';" \
        >> /tmp/pre_deploy_counts.txt
    fi
  done
  cat /tmp/pre_deploy_counts.txt
  ```

### 1.2 迁移脚本验证

- [ ] **检查是否有待执行的数据库迁移**

  ```bash
  # 如果使用 Alembic
  cd backend
  alembic current
  alembic heads

  # 如果使用自定义迁移脚本
  ls -la backend/migrations/ 2>/dev/null
  ```

- [ ] **在 staging 环境验证迁移**

  ```bash
  # 在 staging 环境执行迁移并验证
  alembic upgrade head
  # 检查迁移后所有 DB 的完整性
  for db in data/cattle_global/*.db; do
    sqlite3 "$db" "PRAGMA integrity_check;"
  done
  ```

- [ ] **确认迁移是可回滚的**（如适用）

  ```bash
  alembic downgrade -1  # 测试回滚一步
  alembic upgrade head  # 重新升级
  ```

### 1.3 环境变量检查

- [ ] **确认生产环境 `.env` 配置正确**

  ```bash
  # 必须配置的变量
  grep -E "STATS_NZ_API_KEY|STATCAN_PROXY|FORECAST_START_YEAR|VITE_CATTLE_GLOBAL_USE_DDD_MODE" .env .env.local 2>/dev/null
  ```

  必需的环境变量：| 变量 | 用途 | 必需 | |------|------|------| | `STATS_NZ_API_KEY` | 新西兰 Stats NZ API 密钥 | ✅ | | `STATCAN_PROXY` | 加拿大 StatCan VPN 代理 | 仅加拿大源 | | `FORECAST_START_YEAR` | USDA PS&D 预测起始年 | 否（默认 2025） | | `VITE_CATTLE_GLOBAL_USE_DDD_MODE` | 前端 DDD 模式开关 | ✅（应为 `true`） |

- [ ] **确认 Feature Flag 指向 DDD 模式**

  ```bash
  grep "VITE_CATTLE_GLOBAL_USE_DDD_MODE" .env .env.production 2>/dev/null
  # 应为: VITE_CATTLE_GLOBAL_USE_DDD_MODE=true
  ```

### 1.4 依赖检查

- [ ] **安装/更新 Python 依赖**

  ```bash
  cd backend
  pip install -r requirements.txt --upgrade
  ```

- [ ] **安装/更新前端依赖**

  ```bash
  npm ci --production
  # 或
  pnpm install --frozen-lockfile
  ```

- [ ] **检查关键依赖版本**

  ```bash
  python -c "import fastapi; print(fastapi.__version__)"
  python -c "import uvicorn; print(uvicorn.__version__)"
  python -c "import sqlalchemy; print(sqlalchemy.__version__)"
  ```

### 1.5 通知和窗口

- [ ] **通知团队即将部署** — 在团队沟通渠道公告部署时间窗口
- [ ] **确认无正在运行的采集任务**

  ```bash
  # 检查是否有 running 状态的 job
  sqlite3 data/cattle_global_jobs.db \
    "SELECT job_id, source_name, status, created_at FROM jobs WHERE status='running';"
  ```

- [ ] **停止外部定时采集**（如有 cron）

  ```bash
  crontab -l | grep -v "^#" | grep cattle  # 检查相关 cron
  # 临时注释或暂停
  ```

---

## 2. 部署中

### 2.1 后端部署

- [ ] **拉取最新代码**

  ```bash
  git pull origin main
  git log -1 --oneline  # 记录部署的 commit
  ```

- [ ] **构建前端静态资源**

  ```bash
  npm run build
  # 或
  pnpm build
  ```

- [ ] **停止旧版后端服务**

  ```bash
  # systemd
  sudo systemctl stop cattle-global-api

  # 或直接 kill（记录 PID 以便回滚）
  pgrep -f uvicorn > /tmp/old_uvicorn_pid.txt
  kill -TERM $(cat /tmp/old_uvicorn_pid.txt)
  ```

- [ ] **启动新版后端服务**

  ```bash
  # 使用 systemd
  sudo systemctl start cattle-global-api

  # 或直接启动（生产建议用 systemd/supervisor）
  nohup uvicorn backend.main:app \
    --host 0.0.0.0 \
    --port 8000 \
    --workers 4 \
    --log-level info \
    > logs/uvicorn.log 2>&1 &
  ```

  > ⚠️ 生产环境不要使用 `--reload` 参数（会导致 WS 连接随机断连）。

### 2.2 后端健康检查

- [ ] **等待服务启动完成**

  ```bash
  # 轮询直到返回 200
  for i in $(seq 1 30); do
    if curl -sf http://localhost:8000/health > /dev/null 2>&1; then
      echo "✅ Backend is up after ${i}s"
      break
    fi
    sleep 1
  done
  ```

- [ ] **验证 API 基础端点**

  ```bash
  # 数据源列表
  curl -s -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/sources" | jq '. | length'
  # 应返回 > 0

  # 统计概览
  curl -s -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/stats" | jq '.'
  ```

- [ ] **验证 WebSocket 端点**

  ```bash
  # 快速连接测试（5 秒超时）
  timeout 5 websocat "ws://localhost:8000/api/v1/cattle-global/ws/progress?token=$TOKEN" 2>&1 || true
  # 不应报连接拒绝错误
  ```

- [ ] **验证数据库连接**

  ```bash
  for db in data/cattle_global/cattle_usa.db data/app/global_psd.db data/cattle_global.db; do
    result=$(sqlite3 "$db" "SELECT 1;")
    if [ "$result" = "1" ]; then
      echo "✅ $db accessible"
    else
      echo "❌ $db NOT accessible"
    fi
  done
  ```

### 2.3 前端部署

- [ ] **部署前端静态文件到 Web 服务器**

  ```bash
  # 复制构建产物到 Nginx 静态目录
  cp -r dist/* /var/www/cattle-global/
  ```

- [ ] **重载 Nginx**

  ```bash
  nginx -t && nginx -s reload
  ```

- [ ] **验证前端可访问**

  ```bash
  curl -sI https://your-domain.com/ | head -1
  # HTTP/1.1 200 OK
  ```

### 2.4 冒烟测试

- [ ] **触发一次单源采集**

  ```bash
  # 选择一个轻量级数据源（如 brazil，纯 REST API，无 VPN）
  curl -X POST -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/fetch/brazil"
  ```

- [ ] **验证采集完成**

  ```bash
  # 等待 30 秒后检查状态
  sleep 30
  curl -s -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/sources/brazil" | jq '.last_fetch'
  ```

- [ ] **验证 WS 进度推送** — 在冒烟采集期间，通过前端爬虫控制台确认进度条实时更新

---

## 3. 部署后验证

### 3.1 数据采集验证

- [ ] **触发一次"一键采集全部"（可选，非生产高峰时段）**

  ```bash
  curl -X POST -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/fetch-all"
  ```

  或通过前端爬虫控制台点击"一键采集全部"按钮。

- [ ] **验证数据行数未减少**

  ```bash
  # 对比部署前后行数
  diff /tmp/pre_deploy_counts.txt /tmp/post_deploy_counts.txt
  ```

- [ ] **部署后新鲜度 diff（防"数据被清空/降级"）**

  > 审计 R10：仅比行数发现不了 imf_weo 被清空这类事件，必须比对每源 `MAX(date)`。

  ```bash
  # 部署前：记录每源 MAX(date)（freshness_scan 首次运行生成基线）
  # 部署后：再次扫描并比对
  python -m backend.src.apps.crawler.cattle_global.scripts.freshness_scan > /tmp/freshness_post.json

  # 人工核对 /tmp/freshness_post.json 中每源 max_date 不得低于部署前基线
  # 任一核心源倒退/停滞超阈值 → 判定为 No-Go 或按 §4.1 触发回滚
  python - <<'PY'
  import json
  base = json.load(open("data/cattle_global/_freshness_baseline.json"))
  post = json.load(open("/tmp/freshness_post.json"))
  regress = []
  for r in post["tables"]:
      key = f"{r['source']}.{r['table']}"
      b = base.get(key, {}).get("max_date")
      if b and r.get("max_date") and r["max_date"] < b:
          regress.append((key, b, r["max_date"], r.get("reason")))
  print("regressed:", regress if regress else "none")
  if regress:
      raise SystemExit("FRESHNESS REGRESSION DETECTED — abort/rollback")
  PY
  ```

- [ ] **（受限源）巴西 IPEA 序列停更复核** — 本采集环境 `ipeadata.gov.br` 整站不可达（2026-08-30 复测：bash 代理隧道后上游超时、WebFetch fetch failed；gov.br/IBGE/SIDRA/PyPI 可达），无法在线确认 `ABATE12_*`/`IFS12_BEEFB12` 系列是否真停更；当前按"区域序列 4-8 月发布滞后"保留 + 白名单 + >120 天告警，**不注销**。在可访问 IPEA 的机器上执行以下命令复核：ABATE12/IFS12 返回空/404 → 确认停更、应从采集器注销系列；PAN12 对照也失败 → 仍是网络问题、暂缓。

  ```bash
  # 1) 巴西 IPEA 屠宰/肉牛序列是否仍在更新（取最新一条）
  curl -s "https://www.ipeadata.gov.br/api/odata4/ValoresSerie(SERCODIGO='ABATE12_ABPEBO12')?\$top=1&\$orderby=VALDATA%20desc"
  curl -s "https://www.ipeadata.gov.br/api/odata4/ValoresSerie(SERCODIGO='IFS12_BEEFB12')?\$top=1&\$orderby=VALDATA%20desc"
  # 2) 活跃对照序列，确认非整站故障：
  curl -s "https://www.ipeadata.gov.br/api/odata4/ValoresSerie(SERCODIGO='PAN12_PIBBR')?\$top=1&\$orderby=VALDATA%20desc"
  ```

- [ ] **检查采集日志无异常**

  ```bash
  curl -s -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/sources/health" | \
    jq '.[] | select(.healthy == false)'
  # 应返回空（所有源健康）
  ```

### 3.2 Dashboard 验证

- [ ] **打开 Cattle Global Dashboard** (`/cattle-global`)
- [ ] **验证 11 国供需平衡表正常加载**
  - [ ] 美国
  - [ ] 巴西
  - [ ] 阿根廷
  - [ ] 乌拉圭
  - [ ] 澳大利亚
  - [ ] 新西兰
  - [ ] 欧盟
  - [ ] 印度
  - [ ] 墨西哥
  - [ ] 俄罗斯
  - [ ] 中国
- [ ] **验证中国板块数据正常**（4 段公式表）
- [ ] **验证气候指数图表**（PDSI / SPEI / 牧区土壤湿度）
- [ ] **验证 Comtrade 贸易流向图**
- [ ] **验证 CEPEA/CME 活牛价格图表**
- [ ] **验证日期选择器切换正常**
- [ ] **验证 5 分钟 TTL 缓存刷新正常**（切换 Tab 后数据更新）

### 3.3 WebSocket 连接验证

- [ ] **在爬虫控制台中触发采集，确认 WS 进度推送正常**
- [ ] **确认 30s 兜底机制正常**（如 WS 断连，按钮在 30s 后自动恢复）
- [ ] **打开浏览器 Network 面板 → WS 标签，确认无异常断连**

### 3.4 性能基线检查

- [ ] **检查后端内存使用**

  ```bash
  ps -eo pid,rss,cmd | grep uvicorn
  ```

- [ ] **检查磁盘使用率**

  ```bash
  df -h data/
  ```

- [ ] **检查 WAL 文件大小**

  ```bash
  ls -lh data/cattle_global/*.db-wal data/app/*.db-wal
  ```

- [ ] **记录部署后性能基线**

---

## 4. 回滚步骤

### 4.1 触发条件（数值化）

> 审计 R10：回滚触发条件必须可量化，禁止模糊判定（如"大面积失败"）。

出现以下任一情况**立即触发回滚**：

| 指标 | 阈值 | 判定来源 |
| --- | --- | --- |
| 采集成功率 | 最近 7 天 `crawl_log` 成功率 < **80%** | `sources/health` 的 `recent_success_rate` |
| 数据新鲜度 | 任一核心源 `MAX(date)` **倒退**（对比部署前新鲜度基线 `_freshness_baseline.json`） | `freshness_scan.py` 的 regression 守卫 |
| 行数 | 任一核心表行数降幅 > **20%**（对比部署前行数快照） | `diff pre_deploy_counts post_deploy_counts` |
| 服务健康 | `/db/health`（或 `/health`）**非 200** | `curl -sf -o /dev/null -w "%{http_code}" http://localhost:8000/db/health` |

其余触发情形（沿用原清单）：

- Dashboard 核心功能不可用（平衡表/中国板块）
- WebSocket 连接全部失败
- API 响应时间显著劣化（> 2x 基线）

### 4.2 回滚操作

- [ ] **停止新版后端服务**

  ```bash
  sudo systemctl stop cattle-global-api
  ```

- [ ] **恢复旧版代码**

  ```bash
  git checkout <previous-commit-hash>
  # 或
  git revert <deploy-commit-hash>
  ```

- [ ] **恢复旧版前端静态文件**

  ```bash
  # 从部署前备份恢复
  cp -r /var/www/cattle-global-backup/* /var/www/cattle-global/
  nginx -s reload
  ```

- [ ] **启动旧版后端服务**

  ```bash
  sudo systemctl start cattle-global-api
  ```

- [ ] **验证旧版服务正常** — 执行 §2.2 和 §2.4 的检查

### 4.3 数据兼容性检查

- [ ] **检查数据库 Schema 兼容性**

  ```bash
  # 如果部署包含 DB 迁移，回滚后需确认旧版代码兼容新版 Schema
  for db in data/cattle_global/*.db data/app/global_psd.db data/app/overseas_live_cattle.db; do
    sqlite3 "$db" "PRAGMA integrity_check;"
  done
  ```

- [ ] **如果有不可逆的 Schema 变更**，从部署前备份恢复受影响的 DB

  ```bash
  cp data/backups/cattle_global/pre-deploy/<timestamp>/cattle_usa.db \
    data/cattle_global/cattle_usa.db
  ```

- [ ] **清理可能的新版残留数据**

  ```bash
  # 清理新版可能创建的表或列
  sqlite3 data/cattle_global.db "SELECT name FROM sqlite_master WHERE type='table';"
  # 手动删除旧版不认识的表（如需要）
  ```

- [ ] **触发一次采集验证数据写入正常**

  ```bash
  curl -X POST -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/fetch/brazil"
  ```

### 4.4 回滚后通知

- [ ] **通知团队回滚已完成**
- [ ] **记录回滚原因和时间线**（用于事后复盘）
- [ ] **保留新版部署日志用于排查**

  ```bash
  cp logs/uvicorn.log logs/uvicorn.log.deploy-failed.$(date +%Y%m%d_%H%M%S)
  ```

---

## 附录 A: 部署命令速查

```bash
# === 部署前 ===
# 备份所有 DB
BACKUP_DIR="data/backups/cattle_global/pre-deploy/$(date +%Y%m%d_%H%M%S)" && mkdir -p "$BACKUP_DIR"
for db in data/cattle_global/*.db data/app/*.db data/cattle_global_jobs.db data/cattle_global.db; do
  [ -f "$db" ] && sqlite3 "$db" "VACUUM INTO '$BACKUP_DIR/$(basename "$db")';"
done

# 停止服务
sudo systemctl stop cattle-global-api

# === 部署 ===
git pull origin main
pip install -r backend/requirements.txt --upgrade
npm ci && npm run build
cp -r dist/* /var/www/cattle-global/
sudo systemctl start cattle-global-api

# === 部署后验证 ===
curl -sf http://localhost:8000/health
curl -s -H "Authorization: Bearer $TOKEN" "http://localhost:8000/api/v1/cattle-global/sources" | jq '. | length'
curl -X POST -H "Authorization: Bearer $TOKEN" "http://localhost:8000/api/v1/cattle-global/fetch/brazil"

# === 回滚 ===
sudo systemctl stop cattle-global-api
git checkout <previous-commit>
cp -r /var/www/cattle-global-backup/* /var/www/cattle-global/
sudo systemctl start cattle-global-api
```

## 附录 B: 关键文件路径

| 路径 | 说明 |
| --- | --- |
| `backend/main.py` | FastAPI 入口 |
| `backend/src/apps/crawler/cattle_global/api/router.py` | 主路由（739 行） |
| `backend/src/apps/crawler/cattle_global/application/job_manager.py` | JobManager 单例 |
| `backend/src/apps/crawler/cattle_global/infrastructure/collectors/__init__.py` | 44 个采集器注册表 |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/__init__.py` | 22 个适配器 |
| `backend/src/apps/crawler/cattle_global/infrastructure/shared/config.py` | 配置管理 |
| `data/cattle_global/` | 19 个国别 DB |
| `data/app/global_psd.db` | 供需平衡表 DB |
| `data/app/overseas_live_cattle.db` | CEPEA/CME 活牛价格 |
| `data/cattle_global_jobs.db` | 采集任务状态 |
| `data/cattle_global.db` | 采集 checkpoint + 日志 |
| `src/api/system/cattle-global-ddd.ts` | 前端 DDD API 层 |
| `src/views/system/crawler-console/CattleGlobalPanel.vue` | 爬虫控制台面板 |
