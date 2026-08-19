# 运维手册 (Ops Runbook)

本文档为 ART 数据分析平台的日常运维操作手册。

## 服务架构速查

| 服务       | 端口 | 容器名       | 健康检查                 |
| ---------- | ---- | ------------ | ------------------------ |
| 后端 API   | 8002 | art-backend  | `GET /api/system/health` |
| 前端 Nginx | 80   | art-frontend | HTTP 200                 |
| Redis      | 6379 | art-redis    | `redis-cli ping`         |

---

## 1. 服务管理

### 启动

```bash
cd /opt/art-platform
docker compose up -d
```

### 停止

```bash
docker compose down  # 停止但保留数据
```

### 重启单个服务

```bash
docker compose restart backend    # 重启后端
docker compose restart frontend   # 重启前端
docker compose restart redis      # 重启 Redis
```

### 查看日志

```bash
docker compose logs -f backend          # 后端实时日志
docker compose logs --tail=100 backend   # 最近 100 行
docker compose logs --since 30m backend  # 最近 30 分钟
```

### 进入容器

```bash
docker compose exec backend bash
docker compose exec redis redis-cli
```

---

## 2. 数据库操作

### SQLite 备份

```bash
# 在线备份（不停服）
docker compose exec backend python -c "
import sqlite3, shutil
src = '/app/database/data/unified.db'
dst = f'/app/database/data/unified_backup_{__import__(\"datetime\").datetime.now().strftime(\"%Y%m%d_%H%M%S\")}.db'
conn = sqlite3.connect(src)
backup = sqlite3.connect(dst)
conn.backup(backup)
backup.close()
conn.close()
print(f'Backup saved: {dst}')
"

# 或使用 cp（需要短暂停服）
docker compose stop backend
cp database/data/unified.db database/data/unified_backup_$(date +%Y%m%d).db
docker compose start backend
```

### SQLite 恢复

```bash
docker compose stop backend
cp database/data/unified_backup_YYYYMMDD.db database/data/unified.db
docker compose start backend
```

### 数据库大小监控

```bash
docker compose exec backend du -sh /app/database/data/*.db
```

### 清理旧数据

```bash
# 查看各表行数
docker compose exec backend python -c "
import sqlite3
conn = sqlite3.connect('/app/database/data/unified.db')
for row in conn.execute(\"SELECT name FROM sqlite_master WHERE type='table'\"):
    name = row[0]
    count = conn.execute(f'SELECT COUNT(*) FROM [{name}]').fetchone()[0]
    print(f'{name}: {count} rows')
conn.close()
"
```

---

## 3. 缓存管理

### 查看 Redis 状态

```bash
docker compose exec redis redis-cli INFO
docker compose exec redis redis-cli DBSIZE  # 键数量
docker compose exec redis redis-cli INFO memory  # 内存使用
```

### 清除缓存

```bash
# 清除所有缓存（谨慎！）
docker compose exec redis redis-cli FLUSHDB

# 清除特定前缀的缓存
docker compose exec redis redis-cli KEYS "cache:*"  # 先查看
docker compose exec redis redis-cli --scan --pattern "cache:*" | xargs redis-cli DEL
```

---

## 4. 故障排查

### 后端无响应

```bash
# 1. 检查容器状态
docker compose ps

# 2. 检查健康端点
curl -sf http://localhost:8002/api/system/health || echo "Backend down!"

# 3. 查看最近日志
docker compose logs --tail=50 backend

# 4. 检查资源
docker stats --no-stream art-backend

# 5. 重启
docker compose restart backend
```

### 高内存占用

```bash
# 查看进程内存
docker compose exec backend python -c "
import psutil
mem = psutil.virtual_memory()
print(f'Total: {mem.total/1024/1024/1024:.1f}GB')
print(f'Used:  {mem.used/1024/1024/1024:.1f}GB ({mem.percent}%)')
proc = psutil.Process()
print(f'Backend RSS: {proc.memory_info().rss/1024/1024:.0f}MB')
"

# 重启释放内存
docker compose restart backend
```

### 磁盘空间不足

```bash
# 查看磁盘使用
df -h

# 清理 Docker 资源
docker system prune -f           # 清理未使用的镜像/容器
docker volume prune -f           # 清理未使用的卷
docker builder prune -f          # 清理构建缓存

# 清理旧日志
find /var/log -name "*.log" -mtime +30 -delete
```

### Redis 连接失败

```bash
# 检查 Redis 容器
docker compose ps redis
docker compose logs redis

# 测试连接
docker compose exec backend python -c "
import redis
r = redis.from_url('redis://redis:6379/0')
print(r.ping())
"
```

### API 5xx 错误

```bash
# 查看错误日志
docker compose exec backend grep -r "ERROR" /app/backend/logs/ | tail -20

# 或通过日志端点
curl http://localhost:8002/api/system/logs?level=ERROR&limit=20
```

---

## 5. 定期维护

### 每日

- [ ] 检查服务健康：`curl -sf http://localhost:8002/api/system/health`
- [ ] 查看磁盘空间：`df -h`
- [ ] 查看错误日志：`docker compose logs --since 24h backend | grep ERROR`

### 每周

- [ ] 数据库备份（见 §2）
- [ ] 清理 Docker 镜像：`docker image prune -f`
- [ ] 检查安全更新：`docker compose exec backend pip audit` / `npm audit`

### 每月

- [ ] 更新依赖（Dependabot PR）
- [ ] 审查告警规则
- [ ] 检查证书过期时间
- [ ] 性能基线测试（见 `tests/performance/`）

---

## 7. 事故响应流程

### 严重度分级

| 级别            | 定义                     | 响应时间             | 升级路径           |
| --------------- | ------------------------ | -------------------- | ------------------ |
| **P0-Critical** | 全站不可用、数据丢失     | 15min 响应 / 1h 恢复 | 立即通知所有相关方 |
| **P1-High**     | 核心功能不可用、安全事件 | 30min 响应 / 4h 恢复 | 通知 Tech Lead     |
| **P2-Medium**   | 部分功能降级、性能劣化   | 2h 响应 / 24h 恢复   | 工作时间内处理     |
| **P3-Low**      | 非关键功能异常、UI 问题  | 24h 响应 / 下周修复  | 排入迭代计划       |

### 响应流程图

```
发现告警 → 确认严重度 → 启动对应级别响应
                          ↓
                    分配处理人 + 创建事故频道
                          ↓
                    遏制 + 根因分析 + 修复
                          ↓
                    验证恢复 → 关闭告警
                          ↓
                    24-72h 内完成 Post-Mortem
```

### 值班通讯录

| 角色       | 联系方式 | 职责         |
| ---------- | -------- | ------------ |
| 值班运维   | TBD      | 第一响应人   |
| Tech Lead  | TBD      | P1+ 升级     |
| 安全负责人 | TBD      | 安全事件响应 |

### Post-Mortem 模板

见 [事故复盘模板](deliverables/postmortem-template.md)

---

## 8. 密钥管理

### 密钥清单

| 密钥                        | 用途               | 存储位置            | 轮换周期      |
| --------------------------- | ------------------ | ------------------- | ------------- |
| `JWT_SECRET`                | JWT 签名           | `.env.local`        | 90天          |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase Admin API | `.env.local`        | 90天          |
| `SUPABASE_ANON_KEY`         | Supabase 客户端    | `.env.local` + 前端 | 90天          |
| `REDIS_PASSWORD`            | Redis 认证         | `.env.local`        | 180天         |
| `GEMINI_API_KEY`            | AI 分类器          | `.env.local`        | 按供应商      |
| `FEISHU_WEBHOOK_URL`        | 飞书告警           | `.env.local`        | 不轮换（URL） |

### 密钥轮换流程

```bash
# 1. 生成新密钥
openssl rand -hex 32

# 2. 更新 .env.local
JWT_SECRET=<new_secret>

# 3. 重启服务
docker compose restart backend

# 4. 验证
curl -sf http://localhost:8002/api/system/health

# 5. 记录轮换日志
echo "$(date): JWT_SECRET rotated" >> /var/log/art-key-rotation.log
```

### 密钥审计检查

```bash
# 扫描硬编码密钥（CI 中集成）
grep -rE "(password|secret|api_key|token)\s*=\s*['\"][^'\"]{8,}" backend/ --include="*.py" | grep -v "\.env"
```

---

## 6. 应急预案

### 完全宕机

1. 检查主机资源：`top`, `df -h`, `free -h`
2. 尝试重启全部服务：`docker compose down && docker compose up -d`
3. 如无法恢复，从备份还原数据库（见 §2）

### 数据丢失

1. 找到最近的备份文件
2. 停止后端：`docker compose stop backend`
3. 恢复数据库：`cp unified_backup_YYYYMMDD.db unified.db`
4. 重启后端：`docker compose start backend`

### 安全事件

1. **立即响应 (0-15min)**
   - 评估影响范围：确认受影响的系统/数据
   - 如为密钥泄露：立即轮换 `JWT_SECRET` + Supabase 密钥
   - 如为数据泄露：隔离受影响的数据库，切断外部访问

2. **遏制 (15-60min)**
   - 冻结受影响的用户账户
   - 检查访问日志：`curl http://localhost:8002/api/system/logs?level=ERROR&limit=100`
   - 启用 WAF 规则（如有）阻止攻击 IP

3. **根因分析 (1-4h)**
   - 追溯攻击路径（日志分析）
   - 确定漏洞根因（代码/配置/第三方）
   - 修复漏洞并部署热修复

4. **恢复 (4-24h)**
   - 从安全备份恢复数据（如需要）
   - 验证系统完整性
   - 逐步恢复服务

5. **复盘 (24-72h)**
   - 编写 Post-Mortem 报告（见 §7）
   - 更新安全策略和告警规则
   - 如有泄露，通知受影响用户

## 8. 数据源隔离应急（ADR-021 / 单一数据源隔离铁律）

> 约束背景：单表只由单一数据源写入（source 不可变列 + 复合 UNIQUE 含 source + scoped DELETE）。若 CI（`source-isolation` job）或抽检脚本（`scripts/check_source_isolation.py`）报违规，按本流程处置。所有清理动作**必须先备份**（铁律）：`cp <db> 备份路径`。

### 检测

```bash
# 全库抽检（部署后/发布后）：退出码 1 即存在违规
python scripts/check_source_isolation.py --data-dirs data/app backend/data data/cattle_global --post-deploy
# 严格模式（pre-commit / CI 同款）
python scripts/check_source_isolation.py --data-dirs data/app backend/data data/cattle_global --strict
```

### 应急五步

1. **止血**：暂停违规表所在采集器 / 写入任务，防止污染扩散（隔离铁律下绝不就地改数据）。
2. **定位**：跑抽检脚本，锁定违规 db::表 与计数（`source IS NULL` 行数 / `COUNT(DISTINCT source)>1` / 缺列 / UNIQUE 缺 source）。
3. **清理**（先备份再操作）：
   - 可识别非法源 → `DELETE FROM <t> WHERE source NOT IN ('合法源列表')`（先 SELECT 备份受影响行）
   - 需回滚单源 → 用合法源数据 dump → truncate → 仅回灌单源
   - schema 缺 source 列/UNIQUE 缺 source → 走 FAOSTAT 适配器 `_ensure_source_schema` 迁移（或 `sync_faostat_cattle` 触发迁移），**勿手写 ALTER**
4. **回滚**：若由本次发布引入 → `git revert` 发布提交；数据库层面用备份快照恢复。
5. **复盘**：CI 补断言卡口（防复发）；更新本手册与白名单；记入技术债审计。

### 常用核验 SQL（只读）

```sql
-- 有 source 列的表：NULL/空行
SELECT 't' 表名, COUNT(*) FROM t WHERE source IS NULL OR source='';
-- 有 source 列的表：跨源混合
SELECT source, COUNT(*) FROM t GROUP BY source;
-- UNIQUE 是否含 source（复合唯一键列集）
PRAGMA index_list(t);  -- 定位 origin='u' 的索引名
PRAGMA index_info(索引名);
```
