# 部署指南

本文档描述 ART 数据分析平台的完整部署流程。

## 本地开发

### 安装与启动

```bash
# 安装依赖
pnpm install

# 启动开发服务器（前端 Vite :5173 + 后端 uvicorn :8002）
pnpm dev
```

- **前端**：Vite 开发服务器，默认 `http://localhost:5173`
- **后端**：Python FastAPI + uvicorn，默认 `http://localhost:8002`
- API 文档：开发环境自动启用 Swagger UI（`/docs`）和 ReDoc（`/redoc`）

### Docker 容器化开发（可选）

项目提供 3 个 Docker Compose 文件：

| 文件 | 用途 | 启动命令 |
| --- | --- | --- |
| `docker-compose.yml` | 生产部署 | `docker compose up -d` |
| `docker-compose.dev.yml` | 本地容器化开发 | `docker compose -f docker-compose.dev.yml up -d` |
| `docker-compose.monitoring.yml` | Prometheus + Grafana 监控 | `docker compose -f docker-compose.monitoring.yml up -d` |

## 架构概览

```
┌─────────────┐     ┌──────────────────────┐     ┌─────────────┐
│   Nginx     │────▶│  FastAPI Backend     │────▶│   Redis     │
│  (前端静态)  │     │  :8002               │     │   :6379     │
│  :80/443    │     │                      │     │             │
└─────────────┘     │  ┌─ SQLite (多库)     │     └─────────────┘
                    │  ├─ Flask :5000       │
                    │  └─ Supabase (Auth)   │
                    └──────────────────────┘
```

> **多 SQLite 库架构**：21 业务 DB + unified.db + shipping_freight.db + data/cattle_global/ 下 18 个独立 DB，约 41 个有效库。详见 [数据库清单](../database/db-inventory.md)。

## 前置条件

- Docker 24+ & Docker Compose v2
- 至少 4GB RAM / 20GB 磁盘
- 域名 + SSL 证书（生产环境）

## 快速开始

### 1. 克隆仓库

```bash
git clone <repo-url> && cd Data-analysis
# 生产部署：切换到稳定分支
git checkout master  # 或特定 tag
# 本地开发：按需切换功能分支
# git checkout feat/your-feature
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env，填入实际值
```

**必填项**：

| 变量                        | 说明              | 示例                      |
| --------------------------- | ----------------- | ------------------------- |
| `SUPABASE_URL`              | Supabase 项目 URL | `https://xxx.supabase.co` |
| `SUPABASE_ANON_KEY`         | Supabase 匿名密钥 | `eyJhbG...`               |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase 服务密钥 | `eyJhbG...`               |
| `JWT_SECRET`                | JWT 签名密钥      | 随机 32+ 字符串           |

**可选项**：

| 变量            | 默认值       | 说明                                     |
| --------------- | ------------ | ---------------------------------------- |
| `APP_ENV`       | `production` | 环境：production / staging / development |
| `BACKEND_PORT`  | `8002`       | 后端端口                                 |
| `FRONTEND_PORT` | `80`         | 前端端口                                 |
| `REDIS_PORT`    | `6379`       | Redis 端口                               |
| `CACHE_ENABLE`  | `true`       | 是否启用缓存                             |
| `CACHE_TTL`     | `300`        | 缓存 TTL（秒）                           |
| `DEBUG`         | `false`      | 调试模式（生产必须 false）               |

### 3. 启动服务

```bash
# 生产部署
docker compose up -d --build

# 本地容器化开发
docker compose -f docker-compose.dev.yml up -d --build

# 查看状态
docker compose ps

# 查看日志
docker compose logs -f backend
```

### 4. 验证

```bash
# 健康检查
curl http://localhost:8002/api/system/health

# 预期响应
{"status": "healthy", ...}
```

## 数据库初始化

SQLite 数据库在首次启动时自动创建。如需手动初始化：

```bash
# 进入后端容器
docker compose exec backend bash

# 初始化数据库
python -c "from backend.core.db_init import init_database; init_database()"
```

### 数据迁移

项目使用 Alembic 管理数据库迁移：

```bash
docker compose exec backend alembic upgrade head
```

## 生产部署

### SSL 配置

推荐使用 Caddy 或 Nginx + Certbot：

```nginx
server {
    listen 443 ssl http2;
    server_name your-domain.com;

    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;

    location / {
        proxy_pass http://frontend:80;
    }

    location /api/ {
        proxy_pass http://backend:8002/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

### 环境隔离

| 环境        | 分支         | 配置文件       | 说明       |
| ----------- | ------------ | -------------- | ---------- |
| Production  | `master` tag | `.env`         | 正式环境   |
| Staging     | `develop`    | `.env.staging` | 预发布验证 |
| Development | `feat/*`     | `.env.local`   | 本地开发   |

### 回滚

```bash
# 查看历史版本
cat /opt/art-platform/.previous-version

# 回滚到上一版本
cd /opt/art-platform
export IMAGE_TAG=$(cat .previous-version)
docker compose up -d --remove-orphans
```

## 监控部署

使用 `docker-compose.monitoring.yml` 部署 Prometheus + Grafana 监控栈：

```bash
docker compose -f docker-compose.monitoring.yml up -d
```

详见 `deploy/monitoring/` 目录：

1. 部署 Prometheus + AlertManager
2. 配置 `alertmanager.yml` 中的 Webhook URL
3. 启动 `alert_webhook_adapter.py` 转发告警到飞书/企微

## 常见问题

### Q: 后端启动报 "Cannot connect to Redis"

A: 检查 Redis 容器是否启动：`docker compose ps redis`。确认 `REDIS_URL` 配置正确。

### Q: 前端白屏

A: 检查 `VITE_SUPABASE_URL` 和 `VITE_SUPABASE_KEY` 是否正确设置。查看浏览器控制台错误。

### Q: 上传文件 403

A: 检查上传目录权限和上传白名单配置（`UPLOAD_ALLOWED_EXTENSIONS`）。

### Q: API 文档 404

A: 生产环境（`APP_ENV=production`）自动禁用 API 文档。开发环境设 `APP_ENV=development`。
