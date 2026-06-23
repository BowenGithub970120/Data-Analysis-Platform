# ART 量化平台 — 后端架构升级方案

> 制定日期: 2026-05-28 | 版本: v1.0 | 作者: Backend Architect

---

## 执行摘要

当前系统是 **FastAPI 单体 + 21 个 SQLite 文件 + 双调度器 + docker-compose** 部署。架构骨架健康（路由注册、熔断器、structlog 追踪均设计良好），但存在四个会阻塞规模化扩展的瓶颈。本方案分三阶段推进，每个阶段独立可交付，不阻塞业务迭代。

| 阶段 | 核心目标 | 周期 | 触发条件 |
|---|---|---|---|
| Phase 1 — 稳固 | 消除数据层单点瓶颈 | 2-3 周 | 立即 |
| Phase 2 — 冗余 | 多实例高可用部署 | 4-6 周 | Phase 1 完成 |
| Phase 3 — 扩展 | 领域微服务 + K8s | 视需要 | 单服务 QPS > 1000 |

---

## Phase 1 — 稳固数据基座 (立即执行)

### 1.1 SQLite → PostgreSQL 全面迁移

**现状**: 21 个 SQLite 文件，`NullPool` 无连接复用，高并发时每请求新建连接耗尽 fd。

**策略 — 分类迁移**:

| 数据库 | 分类 | 迁移策略 |
|---|---|---|
| `unified.db` (dict/profit/break_even) | 核心业务 | → PostgreSQL，单 schema 多表 |
| `article_management.db` / `customer_management.db` / `inventory_management.db` | 业务数据 | → PostgreSQL，按 domain schema 分组 |
| `beeftochina_prices.db` / `mooket_products.db` / `roujiaosuo_products.db` | 市场行情 | → PostgreSQL，按 `source` 字段分区 |
| `market_insight.db` / `base_data.db` | 量化因子 | → PostgreSQL，保留 raw JSONB 列 |
| `logs.db` | 日志 | → 直接写 structlog JSON，不落 SQLite |
| `beef.db` / `crawl_tasks.db` | 爬虫本地缓存 | **保留 SQLite**，离线用途无需迁移 |

**迁移步骤**:

```
1. 审计所有 21 DB 的读写路径 → 生成迁移清单
2. PostgreSQL 建 schema（Docker 本地测试）
3. 用 Alembic 生成 migration scripts
4. 批量 ETL: SQLite → PG (使用 pandas + SQLAlchemy batch insert)
5. 逐模块切读写路径，双写验证 48h 后切纯 PG
6. 旧 SQLite 保留 30 天作为回滚保险
```

**收益预估**:
- 连接复用: `QueuePool(pool_size=10, max_overflow=20)`，支撑 200+ 并发
- WAL + 行级锁: 读写不互斥
- 备份: `pg_dump` 定时快照 + WAL 归档

### 1.2 限流器 Redis 化

**现状**: `core/middleware/rate_limit.py` 使用内存 `dict` + `threading.RLock` 实现令牌桶。多 worker 部署时各进程独立计数，实际限流失效。

**修复**: 基于 Redis `EVAL` Lua 脚本实现原子令牌桶。

```python
# backend/core/middleware/rate_limit_redis.py

RATE_LIMIT_LUA = """
local key = KEYS[1]
local rate = tonumber(ARGV[1])
local burst = tonumber(ARGV[2])
local now = tonumber(ARGV[3])
local ttl = tonumber(ARGV[4])
local requested = tonumber(ARGV[5])

local tokens = tonumber(redis.call("GET", key)) or burst
local last_refill = tonumber(redis.call("HGET", key .. ":meta", "last_refill")) or now
local elapsed = now - last_refill
local new_tokens = math.min(burst, tokens + elapsed * rate)

if new_tokens >= requested then
    redis.call("SET", key, new_tokens - requested, "EX", ttl)
    redis.call("HSET", key .. ":meta", "last_refill", now)
    redis.call("EXPIRE", key .. ":meta", ttl)
    return {1, math.floor(new_tokens - requested)}
else
    local retry_after = math.ceil((requested - new_tokens) / rate)
    return {0, retry_after}
end
"""

class RedisRateLimiter:
    def __init__(self, redis_client: Redis):
        self.redis = redis_client
        self._script = self.redis.register_script(RATE_LIMIT_LUA)

    async def acquire(self, key: str, rate: float, burst: int, ttl: int) -> RateLimitResult:
        now = time.time()
        result = self._script(keys=[key], args=[rate, burst, now, ttl, 1])
        ...
```

**改动量**: ~150 行新增 + 中间件切换（保留旧版为 fallback）

### 1.3 core/ 模块拆分

**现状**: `backend/core/` 32 个文件混放 — 基础设施/安全/监控/业务逻辑挤在一起。

**重构后目录结构**:

```
backend/
├── core/
│   ├── app_factory.py          # FastAPI 工厂
│   ├── lifespan.py              # 生命周期
│   ├── router_registry.py       # 路由注册
│   └── config.py                # Pydantic Settings
├── infrastructure/              # ← 从 core/ 拆出
│   ├── database/
│   │   ├── engine.py            # SQLAlchemy 引擎
│   │   ├── async_engine.py
│   │   ├── registry.py          # DatabaseRegistry
│   │   └── migrations/
│   ├── cache/
│   │   ├── manager.py           # CacheManager
│   │   └── config.py
│   └── messaging/
│       └── events.py
├── security/                    # ← 从 core/ 拆出
│   ├── auth.py                  # JWT 中间件
│   ├── rate_limit.py            # 限流器
│   ├── dependencies.py          # RBAC
│   └── fernet.py                # 加密工具
├── monitoring/                  # ← 从 core/ 拆出
│   ├── metrics.py               # Prometheus
│   ├── structured_logging.py    # structlog
│   ├── logging_middleware.py
│   ├── circuit_breaker.py
│   └── safe_http.py
└── shared/                      # ← 从 core/ 拆出
    ├── exceptions.py
    ├── responses.py
    ├── helpers.py
    └── types.py
```

**改动量**: 文件移动 + import 路径更新，无逻辑变更。~30 个文件受影响。

### 1.4 配置安全加固

**问题**: API keys、JWT secrets 在 `.env.local` 明文 + Pydantic Settings 中无 `SecretStr`。

```python
# backend/core/config.py

from pydantic import SecretStr

class Settings(BaseSettings):
    # 敏感字段使用 SecretStr
    supabase_service_role_key: SecretStr = SecretStr("")
    jwt_secret: SecretStr = SecretStr("")
    fernet_key: SecretStr = SecretStr("")
    database_url: SecretStr = SecretStr("")
    redis_url: str = ""  # 内部服务 URL 可明文

    @property
    def jwt_secret_value(self) -> str:
        return self.jwt_secret.get_secret_value()
```

**Phase 1 验收标准**:

| 指标 | 当前 | 目标 |
|---|---|---|
| SQLite DB 数 | 21 | ≤ 4 (仅爬虫缓存) |
| DB 查询 p95 | 未测量 | < 50ms |
| 限流跨进程一致 | 否 | 是 (误差 < 5%) |
| core/ 文件数 | 32 | ≤ 12 |
| 敏感字段类型 | str 明文 | SecretStr |

---

## Phase 2 — 高可用部署 (4-6 周)

### 2.1 多 Worker + 反向代理

**现状**: `uvicorn` 单进程 (`docker-compose` 中 `command: uvicorn backend.main:app`)

**目标架构**:

```
                          ┌─────────────┐
                          │  Nginx/Caddy │  ← SSL 终止 + 静态文件
                          │  :443/:80    │
                          └──────┬──────┘
                 ┌───────────────┼───────────────┐
                 ▼               ▼               ▼
          ┌────────────┐ ┌────────────┐ ┌────────────┐
          │ Worker 1    │ │ Worker 2   │ │ Worker N   │
          │ :8001       │ │ :8002      │ │ :800N      │
          └──────┬─────┘ └──────┬─────┘ └──────┬─────┘
                 │              │              │
                 └──────────────┼──────────────┘
                                │
                     ┌──────────┴──────────┐
                     │                     │
                     ▼                     ▼
              ┌────────────┐       ┌────────────┐
              │ PostgreSQL  │       │  Redis 7   │
              │ (读写分离)   │       │ 共享状态    │
              └────────────┘       └────────────┘
```

**docker-compose 改造**:

```yaml
services:
  backend:
    build: .
    deploy:
      replicas: 3
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8002/health"]
      interval: 10s
      timeout: 5s
      retries: 3
    environment:
      - WORKER_ID=${HOSTNAME}

  nginx:
    image: nginx:alpine
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf
    ports:
      - "443:443"
    depends_on:
      - backend
```

**nginx 关键配置**:

```nginx
upstream backend {
    least_conn;
    server backend:8001 max_fails=3 fail_timeout=30s;
    server backend:8002 max_fails=3 fail_timeout=30s;
    server backend:8003 max_fails=3 fail_timeout=30s;
}

server {
    location /api/ {
        proxy_pass http://backend;
        proxy_next_upstream error timeout http_502 http_503;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
    location /ws/ {
        proxy_pass http://backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

### 2.2 分布式调度器

**问题**: APScheduler + 遗留爬虫线程无分布式锁，多实例重复执行。

**方案**: 用 Redis `SETNX` 实现调度器互斥。

```python
# backend/infrastructure/scheduler/distributed.py

class DistributedScheduler:
    LOCK_TTL = 60  # 锁过期时间，防止死锁

    def __init__(self, redis: Redis, instance_id: str):
        self.redis = redis
        self.instance_id = instance_id

    async def acquire_lock(self, job_id: str) -> bool:
        return await self.redis.set(
            f"scheduler:lock:{job_id}",
            self.instance_id,
            nx=True,
            ex=self.LOCK_TTL
        )

    async def release_lock(self, job_id: str):
        # Lua 脚本保证原子性: 只释放自己的锁
        await self.redis.eval(
            """
            if redis.call("GET", KEYS[1]) == ARGV[1] then
                return redis.call("DEL", KEYS[1])
            else
                return 0
            end
            """,
            1, f"scheduler:lock:{job_id}", self.instance_id
        )
```

**遗留线程迁移**: 将 3 个爬虫线程注册到统一的 `DistributedScheduler`，在 `lifespan` 中通过 `acquire_lock` 决定哪个实例执行。

### 2.3 PostgreSQL 读写分离

```yaml
services:
  postgres-primary:
    image: postgres:16-alpine
    environment:
      - POSTGRES_DB=art_quant

  postgres-replica:
    image: postgres:16-alpine
    environment:
      - POSTGRES_DB=art_quant
    depends_on:
      - postgres-primary
```

应用层读取分离:

```python
# backend/infrastructure/database/router.py

class ReadWriteRouter:
    """自动路由读查询到 replica"""
    def __init__(self, primary_url: str, replica_url: str):
        self.primary = create_engine(primary_url, poolclass=QueuePool, pool_size=10)
        self.replica = create_engine(replica_url, poolclass=QueuePool, pool_size=20)

    def get_engine(self, is_write: bool = False) -> Engine:
        return self.primary if is_write else self.replica

# 使用示例
def get_read_session() -> Session:
    return Session(router.get_engine(is_write=False))

def get_write_session() -> Session:
    return Session(router.get_engine(is_write=True))
```

### 2.4 CI/CD Pipeline

```yaml
# .github/workflows/deploy.yml
name: Deploy

on:
  push:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Backend tests
        run: |
          cd backend
          pip install -r requirements.txt
          pytest tests/ -x --cov
      - name: Frontend tests
        run: |
          npm ci
          npx vitest run
      - name: Type check
        run: npx vue-tsc --noEmit

  deploy:
    needs: test
    runs-on: ubuntu-latest
    steps:
      - name: Deploy via SSH
        uses: appleboy/ssh-action@v1
        with:
          host: ${{ secrets.DEPLOY_HOST }}
          script: |
            cd /opt/art
            docker compose pull
            docker compose up -d --scale backend=3
            docker compose exec backend alembic upgrade head
```

### Phase 2 验收标准:

| 指标 | 目标 |
|---|---|
| 可用性 | ≥ 99.9% (月故障 < 43 分钟) |
| 滚动更新时间 | < 30s (连接排空 + 优雅关闭) |
| 调度任务重复率 | 0% |
| CI 全量耗时 | < 8 分钟 |
| 读查询路由到 replica | 100% (SELECT 语句) |

---

## Phase 3 — 领域微服务 (视需要启动)

**触发条件**: 量化计算阻塞主 API (> 5s P99)，或单模块需要独立扩缩容。

### 3.1 服务拆分方案

```
API Gateway (Nginx/Traefik)
├── quant-service        ← 回测 · 因子 · 策略 (CPU 密集)
│   ├── PostgreSQL (quant schema)
│   └── Redis (回测结果缓存)
├── market-service       ← 行情 · Insight · Sktime (I/O 密集)
│   ├── PostgreSQL (market schema)
│   └── Redis (实时行情缓存)
├── trading-service      ← 交易网关 · 风控 (低延迟)
│   ├── PostgreSQL (trading schema)
│   └── WebSocket → 客户端直连
├── scheduler-service    ← APScheduler 独立部署 (单实例)
│   └── Redis (分布式锁)
└── gateway-service      ← 鉴权 · 限流 · IAM
    ├── PostgreSQL (auth schema)
    └── Redis (令牌桶 + session)
```

### 3.2 消息队列引入

```
quant-service ──(回测完成)──→ RabbitMQ ──→ trading-service (信号执行)
market-service ──(因子更新)──→ RabbitMQ ──→ quant-service (因子预热)
crawler        ──(数据到达)──→ RabbitMQ ──→ market-service (行情入库)
```

### 3.3 K8s 部署清单 (精简版)

```yaml
# k8s/quant-service/deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: quant-service
spec:
  replicas: 2
  template:
    spec:
      containers:
      - name: quant
        image: art/quant-service:latest
        resources:
          requests:
            cpu: "500m"
            memory: "1Gi"
          limits:
            cpu: "2"
            memory: "4Gi"
        livenessProbe:
          httpGet: { path: /health, port: 8002 }
        readinessProbe:
          httpGet: { path: /ready, port: 8002 }
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
spec:
  scaleTargetRef:
    name: quant-service
  minReplicas: 2
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
```

### Phase 3 验收标准:

| 指标 | 目标 |
|---|---|
| 单服务独立扩缩容 | HPA 自动触发 |
| 量化计算不阻塞行情 | 隔离到独立 Pod |
| 事件处理延迟 | < 500ms (P99) |
| 回滚速度 | < 2min (kubectl rollout undo) |

---

## 全阶段通用改进

### A. 统一 ORM Base

**问题**: `backend/db/base.py` 和 `backend/src/infrastructure/database/database.py` 各自 `DeclarativeBase()`。

**方案**: 统一到 `backend/infrastructure/database/base.py`，所有模型继承同一个 Base。迁移期间保留旧 Base 别名兼容。

### B. 异常体系统一

**问题**: `AppException` + `BizError` 两套体系共存。

**方案**: 统一为 `BizError` + `ErrorCode` 枚举，`AppException` 改为 `BizError` 别名，逐步替换。

### C. 配置热更新

**问题**: 所有配置启动时一次性加载，修改需重启。

**方案**: 对非敏感配置（缓存 TTL、日志级别）支持 Redis Pub/Sub 热更新。敏感配置重启生效。

### D. 依赖锁定

**问题**: `requirements.txt` 全部 `>=`，无 lock 文件。

**方案**:
```bash
cd backend
pip-compile requirements.in -o requirements.txt  # pip-tools
# 或迁移到 pyproject.toml + poetry.lock
```

### E. 密钥管理

**Phase 1**: Pydantic `SecretStr` 包裹
**Phase 2**: `.env.local` → Docker secrets (swarm mode)
**Phase 3**: HashiCorp Vault 或云 KMS

---

## 风险矩阵

| 风险 | 概率 | 影响 | 缓解措施 |
|---|---|---|---|
| SQLite→PG 迁移数据丢失 | 低 | 高 | 双写验证 48h + 旧DB保留30天 |
| 分布式调度锁死锁 | 中 | 中 | TTL 自动过期 + 心跳续期 |
| nginx 配置错误导致全站不可用 | 低 | 高 | 灰度切流 + `nginx -t` 校验 |
| 微服务拆分导致网络延迟增加 | 中 | 中 | 同 Pod 内部通信走 localhost |
| DDD 模块废弃代码导致维护混乱 | 中 | 低 | Phase 1 时标注 `@deprecated` 路由 |

---

## 附录: 与现有资产的兼容性

| 现有资产 | 影响 |
|---|---|
| 87 条路由 | **零改动** — Router Registry 继续工作 |
| 5687 条 pytest | **保持通过** — 仅基础设施层变更 |
| 904 条 vitest | **不受影响** — 纯后端架构变更 |
| 21 个 SQLite DB | **逐步下线** — 保留爬虫缓存 4 个 |
| APScheduler | **保留** — 新增分布式锁装饰器 |
| Backtrader 引擎 | **不受影响** — 纯计算单元 |
| WebSocket Gateway | **Phase 2 需 sticky session** — nginx `ip_hash` |
