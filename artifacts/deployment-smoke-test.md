# 部署冒烟测试检查清单

**版本**: 2.0
**更新日期**: 2026-05-29
**适用场景**: 本地开发环境启动后、Docker Compose 部署后

---

## 一、本地开发环境测试

### 1.1 启动服务

#### 后端启动

```bash
# 方式一：推荐（推荐方式）
pnpm dev:portable

# 方式二：分别启动
# 后端
python -m uvicorn backend.main:app --reload --port 8002

# 前端
pnpm dev:frontend
```

### 1.2 基础检查清单

| 检查项 | 命令/预期结果 | 状态 |
|--------|--------------|------|
| 后端健康检查 | `curl -i http://localhost:8002/health` → HTTP 200 | ⬜ |
| 后端监控健康检查 | `curl -i http://localhost:8002/api/v1/monitor/health` → HTTP 200 | ⬜ |
| 前端首页访问 | `curl -i http://localhost:5173/` → 返回 HTML | ⬜ |
| 浏览器控制台 | 无重复的认证、代理、网络错误循环 | ⬜ |
| 前端登录 | 可以正常登录（开发环境可跳过认证） | ⬜ |

### 1.3 功能检查清单（可选）

| 检查项 | 测试步骤 | 状态 |
|--------|----------|------|
| 量化分析 | 可以访问量化分析页面 | ⬜ |
| 策略回测 | 可以启动简单回测 | ⬜ |
| 市场数据 | 可以查看市场数据 | ⬜ |
| 文章列表 | 可以查看文章列表 | ⬜ |

---

## 二、Docker Compose 环境测试

### 2.1 启动服务

```bash
# 构建并启动
docker compose up --build -d

# 查看日志
docker compose logs -f
```

### 2.2 Docker 环境检查清单

| 检查项 | 命令/预期结果 | 状态 |
|--------|--------------|------|
| 容器状态 | `docker compose ps` → 所有服务状态为 Up | ⬜ |
| 后端健康检查 | `curl -i http://localhost:8002/health` → HTTP 200 | ⬜ |
| 监控健康检查 | `curl -i http://localhost:8002/api/v1/monitor/health` → HTTP 200 | ⬜ |
| 前端首页 | `curl -i http://localhost/` → 返回 HTML | ⬜ |
| 前端 API 请求 | 浏览器网络面板，验证至少一个前端发起的 API 请求成功 | ⬜ |
| 数据库连接 | 后端日志无数据库连接错误 | ⬜ |
| 数据库初始化 | 数据库表已创建 | ⬜ |

---

## 三、生产环境检查清单（生产部署后）

### 3.1 健康检查

| 检查项 | 状态 |
|--------|------|
| 健康检查端点正常（使用实际域名） | ⬜ |
| HTTPS 证书有效 | ⬜ |
| 没有混合内容（HTTP/HTTPS 混合） | ⬜ |
| CORS 配置正确 | ⬜ |
| 日志正常记录 | ⬜ |

### 3.2 性能与安全

| 检查项 | 状态 |
|--------|------|
| 页面加载时间 < 3s | ⬜ |
| 安全相关响应头已设置 | ⬜ |
| 敏感信息未泄露 | ⬜ |
| 监控指标正常采集 | ⬜ |

### 3.3 数据验证

| 检查项 | 状态 |
|--------|------|
| 数据库连接正常 | ⬜ |
| 数据迁移已完成 | ⬜ |
| 备份策略已配置 | ⬜ |

---

## 四、快速诊断问题排查

### 4.1 常见问题

| 问题 | 可能原因 | 排查步骤 |
|------|----------|----------|
| 后端无法启动 | 端口被占用 | `lsof -i :8002` 检查端口 |
| 前端无法连接后端 | CORS 配置 | 检查后端 CORS 配置 |
| 数据库连接失败 | 数据库地址/密码 | 检查环境变量配置 |
| 认证失败 | Supabase 配置 | 检查 SUPABASE_URL/KEY |

---

## 五、相关文档

- [README.md](../README.md) - 项目说明
- [ops-monitoring-guide.md](./ops-monitoring-guide.md) - 运维监控指南
- [security-hardening-guide.md](./security-hardening-guide.md) - 安全加固指南
- [performance-optimization-guide.md](./performance-optimization-guide.md) - 性能优化指南
- [CODE_WIKI.md](../CODE_WIKI.md) - 完整项目文档

---

## 附录：注意事项

⚠️ 安全提示
- 不要在命令历史或共享截图中包含凭证
- 生产环境使用实际部署域名，不要使用 `localhost`
- 保持此检查清单轻量，不修改应用行为
- 在部署路径稳定前，保持为手动冒烟检查
