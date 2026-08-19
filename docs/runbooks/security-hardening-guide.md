# 安全加固指南

**版本**: 1.0 **更新日期**: 2026-05-29 **适用范围**: ART Supabase Pro 生产环境

---

## 一、身份认证与密钥管理

### 1.1 Supabase 密钥管理

| 密钥                        | 说明         | 安全要求                    |
| --------------------------- | ------------ | --------------------------- |
| `SUPABASE_ANON_KEY`         | 匿名公钥     | 可公开，用于前端            |
| `SUPABASE_SERVICE_ROLE_KEY` | 服务密钥     | ⚠️ **高度敏感**，仅后端使用 |
| `SUPABASE_JWT_SECRET`       | JWT 签名密钥 | ⚠️ **高度敏感**，永久保密   |

### 1.2 安全存储建议

#### 开发环境

```bash
# 使用 .env.local（已加入 .gitignore）
# 不要提交到版本控制
```

#### 生产环境

- **推荐方案**：使用密钥管理服务（KMS）
- **替代方案**：环境变量 + Docker Secrets
- **禁止方案**：硬编码、配置文件中明文存储

### 1.3 JWT 验证策略

项目已实现三层降级验证策略：

1. **HS256**（快速）：本地验证（需要 `SUPABASE_JWT_SECRET`）
2. **ES256**（标准）：JWKS 公钥验证（需要 `SUPABASE_URL`）
3. **Admin API**（兜底）：Supabase 服务端验证

---

## 二、API 安全

### 2.1 API 限流（建议实施）

| 限制类型 | 建议阈值   | 说明           |
| -------- | ---------- | -------------- |
| 登录尝试 | 5次/分钟   | 防止暴力破解   |
| 普通请求 | 100次/分钟 | 防止滥用       |
| 回测请求 | 5次/分钟   | 计算密集型操作 |

### 2.2 实现建议

```python
# 建议在 backend/core/middleware/ 中添加限流中间件
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

limiter = Limiter(key_func=get_remote_address)
```

### 2.3 CSRF 防护（建议实施）

- 检查是否已启用 CSRF Token
- 所有状态变更请求（POST/PUT/DELETE）必须携带 CSRF Token
- SameSite Cookie 设置为 `Lax` 或 `Strict`

---

## 三、输入验证

### 3.1 已有的安全机制

✅ **FastAPI Pydantic**：自动参数验证✅ **SQLAlchemy ORM**：防止 SQL 注入 ✅ **全局异常处理**：不泄露内部错误

### 3.2 额外建议

1. **文件上传验证**（如果有）
   - 文件类型白名单
   - 文件大小限制
   - 文件名清理

2. **XSS 防护**
   - 前端输出转义
   - Content-Security-Policy 头

---

## 四、敏感数据日志

### 4.1 检查清单

- [ ] 确认日志中不包含 JWT Token
- [ ] 确认日志中不包含密码
- [ ] 确认日志中不包含 API Key
- [ ] 确认日志中不包含个人敏感信息（如手机号、邮箱）

### 4.2 现有实现

项目已在 `backend/core/errors/handlers.py` 中实现异常处理，不泄露内部错误：

```python
# 通用兜底异常，不泄露细节
return ErrorResponse(
    code=ErrorCode.INTERNAL_ERROR,
    message="内部服务错误，请稍后重试",
    detail=None  # 不包含内部错误信息
)
```

---

## 五、生产环境检查清单

### 5.1 环境变量配置

| 检查项                        | 状态 |
| ----------------------------- | ---- |
| `APP_ENV=production`          | ⬜   |
| 所有密钥从环境变量或 KMS 读取 | ⬜   |
| `CORS_ORIGINS` 限制为实际域名 | ⬜   |
| `DEBUG=False`                 | ⬜   |

### 5.2 数据库安全

| 检查项                       | 状态 |
| ---------------------------- | ---- |
| 使用 PostgreSQL（非 SQLite） | ⬜   |
| 数据库密码强密码             | ⬜   |
| 定期备份                     | ⬜   |
| 数据库网络访问限制           | ⬜   |

### 5.3 网络安全

| 检查项               | 状态 |
| -------------------- | ---- |
| HTTPS 强制重定向     | ⬜   |
| HSTS 头已设置        | ⬜   |
| 安全相关响应头已设置 | ⬜   |

---

## 六、安全事件响应

### 6.1 密钥泄露应急步骤

1. **立即**：撤销泄露的密钥
2. **立即**：通知所有用户重置密码
3. **24小时内**：审核访问日志
4. **72小时内**：完成安全加固
5. **记录**：事件报告与复盘

### 6.2 联系渠道

- 安全团队：security@example.com
- 紧急电话：XXX-XXXX-XXXX

---

## 七、相关文档

- [CODE_WIKI.md](../CODE_WIKI.md) - 认证模块说明
- [README.md](../README.md) - 环境配置说明
- [architecture-audit-2026-05-21.md](./architecture-audit-2026-05-21.md) - 架构审计
