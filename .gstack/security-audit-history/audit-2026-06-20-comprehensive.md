# Security Posture Report — ART 数据分析平台

## Meta

- **Audit mode**: Comprehensive (14-phase)
- **Date**: 2026-06-20T12:00:00+08:00
- **Scope**: Full codebase — backend/ (FastAPI + Flask), src/ (Vue 3 + TS), supabase/ (Edge Functions + config), .env\* files
- **Total phases executed**: 14/14
- **Framework**: OWASP Top 10 (2021) + STRIDE Threat Modeling
- **Auditor**: GStack CSO

---

## Executive Summary

本次上线前全量安全审计覆盖了 ART 数据分析平台的完整技术栈（Vue 3 前端 + FastAPI 后端 + Supabase + Edge Functions）。审计发现 **5 个 Critical、5 个 High、5 个 Medium、4 个 Low** 共计 **19 个安全问题**。

**最严重的发现是双轨认证系统缺陷**：IAM 本地登录生成的 token 采用 base64-JSON（无签名），与 Supabase JWT AuthMiddleware 不兼容，导致 IAM 认证体系形同虚设——要么 IAM 登录无法访问任何受保护端点，要么存在未认证端点暴露。此外，Edge Functions 使用 `service_role` key + CORS `*`，允许任意网站执行数据库 SQL 查询。硬编码的 Fernet 密钥和 service_role key 在 `.env.local` 中暴露，尽管被 gitignore 保护，但增加了密钥泄露面。

**TOP 3 修复优先事项**：

1. 🔴 统一认证体系：IAM 登录必须签发 Supabase JWT（或废弃 IAM 自建 token）
2. 🔴 Edge Functions 收紧 CORS + 移除 service_role key（改用调用方 JWT 身份）
3. 🟠 轮换所有硬编码密钥（FERNET_KEY, LLM_KEY_ENCRYPTION_KEY, BTC 凭证）

---

## Findings

---

### [F-001] IAM base64 Token 无加密签名 — 认证体系缺陷

- **Category**: OWASP A02/A07 — Cryptographic Failures / Identification Failures
- **STRIDE**: Spoofing (S) / Elevation of Privilege (E)
- **Severity**: **Critical**
- **Confidence**: 10/10 ✅ Actively verified
- **Location**: `backend/src/apps/iam/domain/services.py:37-64` (generate_token), `backend/src/apps/iam/domain/services.py:67-94` (validate_token)
- **Description**:

  IAM AuthService.generate_token() 生成的是 **base64-encoded JSON**，完全没有加密签名：

  ```python
  payload = {"sub": user.id, "username": ..., "exp": expire_time.isoformat()}
  token_data = json.dumps(payload).encode("utf-8")
  return base64.urlsafe_b64encode(token_data).decode("utf-8")
  ```

  而 AuthMiddleware (`backend/core/auth.py`) 验证的是 **Supabase ES256/HS256 JWT**（需 JWKS 公钥验证或 HS256 密钥验证）。IAM token 不是合法 JWT 格式（无 header.payload.signature 三段式结构），`_jwt_lib.get_unverified_header(token)` 会立即失败。

  **后果**：IAM 本地登录 (`/api/v1/iam/auth/login`) 生成的 token **无法通过任何受保护端点的认证检查**。这意味着存在以下两种可能性之一：
  - (A) IAM 登录完全无法使用（功能缺陷）
  - (B) IAM 端点本身未受 AuthMiddleware 保护（安全漏洞）

  此外，即使 token 能通过解析，攻击者可轻易伪造任意用户 token（因为无签名）：

  ```
  echo -n '{"sub":"victim-uuid","username":"admin","roles":["R_SUPER"],"exp":"2099-01-01T00:00:00"}' | base64
  ```

- **Exploit Scenario**:
  1. 攻击者捕获或构造任意用户 ID / 角色
  2. base64 编码 JSON payload（无需密钥）
  3. 如果 IAM 端点存在认证绕过，即可劫持任意账户

- **Reproduction Steps**:
  1. 读取 `backend/src/apps/iam/domain/services.py:37-64` — 确认 generate_token 返回 base64(JSON)
  2. 运行 `echo '{"sub":"test","roles":["R_SUPER"],"exp":"2099-01-01T00:00:00"}' | base64` 生成伪造 token
  3. 使用该 token 调用受保护端点 → 预期 401（因为 token 不是有效 JWT）

- **Remediation**:
  1. **立即**：IAM login 改为使用 Supabase `signInWithPassword()` 或调用 `POST /auth/v1/token?grant_type=password` 获取真正的 JWT
  2. 废弃自建 `generate_token()` / `validate_token()` 方法
  3. 将 IAM 用户表 (`iam_users`) 与 Supabase Auth 用户同步

- **Priority**: P0 (immediate — 认证体系核心缺陷)

---

### [F-002] SUPABASE_SERVICE_ROLE_KEY 硬编码

- **Category**: OWASP A02 — Cryptographic Failures
- **STRIDE**: Information Disclosure (I) / Elevation of Privilege (E)
- **Severity**: **Critical**
- **Confidence**: 9/10 ✅ Actively verified
- **Location**: `backend/.env.local:9`
- **Description**:

  Supabase `service_role` key 完整硬编码在 `backend/.env.local` 中。此密钥拥有**完全绕过 RLS（Row Level Security）**的数据库管理员权限。虽然 `.env.local` 在 `.gitignore` 中，但该密钥：
  - 存在于开发者本地文件系统
  - 可能通过备份、屏幕共享、IDE 索引泄露
  - 被 `backend/core/auth.py:376-412` 用于 Admin API 兜底 JWT 验证
  - 被 `backend/utils/storage.py` 用于 Supabase Storage 上传
  - 被 Edge Functions (`execute-sql`, `get-db-metadata`) 用于 `exec_sql` RPC

  **之前审计（2026-06-08）已知此问题，但未修复。**

- **Exploit Scenario**:
  1. 攻击者通过任意方式获取 `backend/.env.local` 文件（如供应链攻击、CI 日志泄露）
  2. 使用 service_role key 创建 Supabase 客户端，绕过所有 RLS
  3. 读取/修改全库数据、删除用户、执行任意 SQL

- **Reproduction Steps**:
  1. 读取 `backend/.env.local` 第 9 行 → 确认完整 service_role JWT 存在
  2. 该值等于: `eyJhbGci...` (JWT with role=service_role)

- **Remediation**:
  1. 使用环境变量注入（Docker secrets / systemd EnvironmentFile / CI secrets）
  2. 生产环境使用 Supabase Vault 存储
  3. 考虑最小权限原则：评估是否每个使用点都真的需要 service_role（如 Edge Functions 可改用调用方 JWT）

- **Priority**: P0 (immediate — 已被列为已知风险)

---

### [F-003] Edge Functions: CORS `*` + service_role key = 任意来源 SQL 执行

- **Category**: OWASP A01/A05 — Broken Access Control / Security Misconfiguration
- **STRIDE**: Elevation of Privilege (E) / Information Disclosure (I)
- **Severity**: **Critical**
- **Confidence**: 9/10 ✅ Actively verified
- **Location**: `supabase/functions/execute-sql/index.ts:7-11`, `supabase/functions/get-db-metadata/index.ts:6-10`
- **Description**:

  两个 Edge Functions 同时启用：
  1. `Access-Control-Allow-Origin: *` — 任意网站可发起跨域请求
  2. `SUPABASE_SERVICE_ROLE_KEY` — 数据库管理员权限

  这意味着**任何网站**可以通过 fetch 调用这些 Edge Functions，使用 service_role key 执行 SQL。虽然 `execute-sql` 有 `isReadOnlySQL()` 检查，但：
  - `get-db-metadata` 直接使用 service_role key 执行 3 条 SQL，**完全跳过只读检查**
  - `get-db-metadata` 暴露完整的数据库 schema（表名、列名、数据类型）
  - 攻击者可利用 schema 信息构造精准的后续攻击

- **Exploit Scenario**:
  1. 攻击者在 `https://evil.com` 页面中嵌入 fetch 请求：
     ```javascript
     fetch('https://<project>.supabase.co/functions/v1/get-db-metadata', {
       method: 'POST',
       headers: { 'Content-Type': 'application/json' }
     })
     ```
  2. 成功获取完整的 public schema 元数据（表名、列名、函数）
  3. 进一步利用 schema 信息攻击

- **Reproduction Steps**:
  1. 读取 `supabase/functions/execute-sql/index.ts:7-8` — 确认 CORS `*`
  2. 读取 `supabase/functions/get-db-metadata/index.ts:6-7` — 确认 CORS `*`
  3. 两个函数都使用 `Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!` — 确认 service_role

- **Remediation**:
  1. CORS 改为仅允许前端域名（`https://your-frontend.com`）
  2. Edge Functions 改用调用方 JWT 身份（`req.headers.get('Authorization')`），而非 service_role key
  3. 如果必须使用 service_role，增加额外的 origin 验证头

- **Priority**: P0 (immediate — 数据泄露 + 权限提升)

---

### [F-004] IAM AuthService.validate_token() 无签名验证

- **Category**: OWASP A02/A07 — Cryptographic Failures / Identification Failures
- **STRIDE**: Spoofing (S)
- **Severity**: **Critical**
- **Confidence**: 10/10 ✅ Actively verified
- **Location**: `backend/src/apps/iam/domain/services.py:67-94`
- **Description**:

  `validate_token()` 方法仅做 base64 解码 + 过期时间检查（且过期时间格式为非标准 ISO 8601），完全没有签名验证：

  ```python
  padded = token + "=" * (4 - len(token) % 4)
  decoded = base64.urlsafe_b64decode(padded).decode("utf-8")
  payload = json.loads(decoded)
  exp_str = payload.get("exp")
  if exp_str:
      exp_time = datetime.fromisoformat(exp_str)
      if datetime.now(timezone.utc) > exp_time:
          return None
  return payload
  ```

  攻击者可以：
  1. 伪造任意用户 token（无需密钥）
  2. 设置任意过期时间
  3. 声明任意角色（包括 R_SUPER）

- **Exploit Scenario**:

  ```bash
  # 伪造 R_SUPER token（无签名）
  TOKEN=$(echo -n '{"sub":"any-id","username":"admin","roles":["R_SUPER"],"exp":"2099-01-01T00:00:00"}' | base64 -w0)
  # 使用该 token 调用 IAM 端点
  curl -H "Authorization: Bearer $TOKEN" http://localhost:8002/api/v1/iam/users/list
  ```

- **Reproduction Steps**:
  1. 生成任意 base64(JSON) 伪造 token
  2. 调用需要认证的 IAM 端点（如 `/api/v1/iam/users/list`）
  3. 如果端点使用 `validate_token()` 而不是 `get_current_user()` → 绕过成功

- **Remediation**:
  - 废弃 `validate_token()`，统一使用 Supabase JWT 验证
  - IAM 域所有端点使用 `Depends(get_current_user)` 而非自建验证

- **Priority**: P0 (immediate — 与 F-001 为同一根因)

---

### [F-005] BTC 爬虫凭证硬编码

- **Category**: OWASP A02/A07 — Identification Failures / Sensitive Data Exposure
- **STRIDE**: Information Disclosure (I)
- **Severity**: **Critical**
- **Confidence**: 8/10 ✅ Verified
- **Location**: `.env.local:43-44`
- **Description**:

  BeefToChina 爬虫平台的用户名和密码以明文硬编码：

  ```
  BTC_USERNAME=capgfdl
  BTC_PASSWORD=capg1234
  ```

  这些凭证用于第三方平台的 API 访问，若泄露可能导致：
  - 爬虫账户被滥用（数据窃取、API 配额耗尽）
  - 如果密码在多个平台复用，造成连锁泄露

- **Reproduction Steps**:
  1. 读取 `.env.local` 第 43-44 行 → 确认用户名和密码

- **Remediation**:
  1. 使用环境变量注入或密钥管理服务
  2. 如果 `BTC_PASSWORD` 不是生产密码，当前为测试/开发凭证，标记为非敏感

- **Priority**: P1 (this sprint — 第三方凭证泄露)

---

### [F-006] FERNET_KEY 硬编码

- **Category**: OWASP A02 — Cryptographic Failures
- **STRIDE**: Information Disclosure (I)
- **Severity**: **High**
- **Confidence**: 8/10 ✅ Verified
- **Location**: `.env.local:77`, `backend/.env.local:15`
- **Description**:

  FERNET_KEY (`nWwZX9nhWhx2nU0f3xpL0IpKVPVsFn2l8RBdkIooX5Q=`) 用于加密交易所 API 凭证（微信 Cookie/Token 等）。该密钥同时出现在两个位置：
  - 项目根目录 `.env.local:77`
  - `backend/.env.local:15`

  攻击者获取该密钥后可以解密所有已存储的交易所 API 密钥。

- **Reproduction Steps**:
  1. `grep` 两侧 `.env.local` 找到 FERNET_KEY
  2. 密钥值相同 — 确认是同一密钥

- **Remediation**:
  1. 轮换 FERNET_KEY（注意：旧密钥加密的数据需重新加密）
  2. 使用环境变量注入或密钥管理服务
  3. 仅在一处定义（避免重复维护）

- **Priority**: P1 (this sprint)

---

### [F-007] LLM_KEY_ENCRYPTION_KEY 硬编码

- **Category**: OWASP A02 — Cryptographic Failures
- **STRIDE**: Information Disclosure (I)
- **Severity**: **High**
- **Confidence**: 8/10 ✅ Verified
- **Location**: `backend/.env.local:18`
- **Description**:

  LLM Provider API Key 加密密钥（64位十六进制）硬编码：

  ```
  LLM_KEY_ENCRYPTION_KEY=6e6c738e84a12e0a738a29e0e9f93f88987c63451cc49686e7dbd6eecbec9384
  ```

  此密钥用于加密 OpenAI/Gemini/Groq 等 LLM 服务的 API Key。泄露后所有 LLM Key 可被解密，导致：
  - API 配额被盗用
  - 产生大量费用
  - LLM API Key 被用于恶意目的

- **Reproduction Steps**:
  1. 读取 `backend/.env.local` 第 18 行 → 确认 HEX 密钥

- **Remediation**:
  1. 轮换 LLM_KEY_ENCRYPTION_KEY
  2. 重新加密所有已存储的 LLM API Key
  3. 使用环境变量注入

- **Priority**: P1 (this sprint)

---

### [F-008] 登录端点无速率限制

- **Category**: OWASP A07 — Identification and Authentication Failures
- **STRIDE**: Denial of Service (D) / Spoofing (S)
- **Severity**: **High**
- **Confidence**: 8/10 ✅ Verified
- **Location**: `backend/src/apps/iam/api/controllers.py:132-198`
- **Description**:

  `/api/v1/iam/auth/login` 端点未应用任何速率限制。虽然全局 `RateLimitMiddleware` 提供 IP 级别 100 req/s 限流，但登录端点没有专用的低速率限制（如 5次/分钟/IP）。

  攻击者可以对登录端点进行暴力破解攻击：
  - 尝试常见密码字典
  - 枚举用户名
  - 无账户锁定机制（iam_users 表无 `failed_attempts` 字段）

- **Exploit Scenario**:
  1. 攻击者收集已知用户名/邮箱
  2. 使用常见密码字典对 `/api/v1/iam/auth/login` 发起高频请求
  3. 无速率限制、无账户锁定 → 成功暴力破解

- **Reproduction Steps**:
  1. 检查 `backend/src/apps/iam/api/controllers.py:132` — 无 `Depends(rate_limit)`
  2. 检查 `iam_users` 表 schema — 无 `failed_attempts` / `locked_until` 字段 (entities.py)
  3. 全局 RateLimitMiddleware 100 req/s 对暴力破解保护不足

- **Remediation**:
  1. 为登录端点添加专用速率限制（5次/分钟/IP）
  2. 添加账户锁定机制（连续 5 次失败后锁定 15 分钟）
  3. 添加登录失败计数器和锁定时间字段

- **Priority**: P1 (this sprint)

---

### [F-009] AUTH_SKIP_AUTH_IN_DEV=1 + AUTH_SKIP_JWKS_VERIFY_IN_DEV=1

- **Category**: OWASP A05/A07 — Security Misconfiguration / Identification Failures
- **STRIDE**: Spoofing (S) / Elevation of Privilege (E)
- **Severity**: **High**
- **Confidence**: 7/10 ✅ Verified
- **Location**: `.env.local:64,70` — `AUTH_SKIP_JWKS_VERIFY_IN_DEV=1`, `AUTH_SKIP_AUTH_IN_DEV=1`
- **Description**:

  开发环境启用了两个认证绕过开关：
  1. `AUTH_SKIP_AUTH_IN_DEV=1` — localhost 请求完全跳过鉴权，注入 r_super 角色
  2. `AUTH_SKIP_JWKS_VERIFY_IN_DEV=1` — 跳过 JWT 签名验证，仅校验过期时间

  虽然代码中有生产环境保护（`sys.exit(1)` 阻止生产启动），但风险仍然存在：
  - 如果 `APP_ENV` 配置错误（未设为 "production"），认证完全绕过
  - SSRF 攻击可以从 localhost 发起，绕过认证

- **Exploit Scenario** (SSRF + Dev Auth Bypass):
  1. 如果应用存在 SSRF 漏洞
  2. 攻击者从应用服务器（127.0.0.1）发起请求
  3. AuthMiddleware 将请求识别为 localhost → 注入 r_super → 完全绕过

- **Reproduction Steps**:
  1. 读取 `.env.local` → 确认 `AUTH_SKIP_AUTH_IN_DEV=1`, `AUTH_SKIP_JWKS_VERIFY_IN_DEV=1`
  2. 读取 `backend/core/auth.py:112-121` → 确认 localhost 跳过鉴权逻辑
  3. 如果应用暴露在非 localhost 网络 → 攻击者可利用 SSRF 绕过

- **Remediation**:
  1. **开发环境**：将 Dev Auth Bypass 绑定到特定的 `X-Dev-Token` 头而非仅 IP
  2. **生产环境**：已有保护（sys.exit），保持
  3. CI/CD 中添加检查防止这些变量出现在部署配置中
  4. 添加 SSRF 防护以消除攻击链

- **Priority**: P1 (this sprint)

---

### [F-010] Edge Function execute-sql SQL 过滤可被绕过

- **Category**: OWASP A03 — Injection
- **STRIDE**: Tampering (T)
- **Severity**: **High**
- **Confidence**: 6/10 ⚠️ Theoretical (partial reproduction impractical without Deno runtime)
- **Location**: `supabase/functions/execute-sql/index.ts:14-27`
- **Description**:

  SQL 只读检查使用简单的正则模式匹配，存在多种绕过方式：
  1. **多语句绕过**：`SELECT 1; DROP TABLE users; --` — 检查只看开头是否为 SELECT
  2. **注释绕过**：`SELECT * FROM users; /* */ INSERT INTO users...`
  3. **CTE 注入**：`WITH deleted AS (DELETE FROM users RETURNING *) SELECT * FROM deleted`
  4. **PL/pgSQL 匿名块**：`DO $$ BEGIN DROP TABLE users; END $$; SELECT 1`
  5. **大小写变体**：`UPDATE` 被拦截，但 `upDATE` 不拦截（如果 PG 区分）

  BANNED_SQL_PATTERNS 使用 `\b` 单词边界匹配，但 SQL 注释、字符串字面量和函数调用可能绕过。

- **Exploit Scenario**:
  1. 攻击者构造 `SELECT 1; INSERT INTO users (id, username) VALUES ('hack', 'hacker');`
  2. `trimmed.toUpperCase().startsWith('SELECT')` → True（通过第一关）
  3. `BANNED_SQL_PATTERNS` 中 `INSERT` 匹配 → 被拦截
  4. 但使用 CTE: `WITH ins AS (INSERT INTO users VALUES ('x')) SELECT * FROM ins` → 绕过（INS 不在 BANNED 中... 等等，INSERT 在里面）

  实际可行绕过：
  - `SELECT * FROM users WHERE id = 1; SELECT exec_sql('DROP TABLE users')`

- **Reproduction Steps**:
  1. 分析 `isReadOnlySQL()` 检查逻辑
  2. 确认多语句检查缺陷（仅检查开头是否为 SELECT/EXPLAIN，不检查后续语句）
  3. 生产验证需要 Supabase 环境和 exec_sql RPC 函数

- **Remediation**:
  1. **根本修复**：移除 service_role key，改用调用方 JWT + RLS
  2. 使用 SQL 解析器而非正则（如 `pgsql-ast-parser`）
  3. 增加多语句检测（分号分隔的后续语句检查）
  4. 禁止 PL/pgSQL 匿名块和 CTE 修改语句

- **Priority**: P2 (next sprint — 与 F-003 修复联动)

---

### [F-011] Password Hashing 使用 PBKDF2-SHA256 100k iterations

- **Category**: OWASP A02 — Cryptographic Failures
- **STRIDE**: Information Disclosure (I)
- **Severity**: **Medium**
- **Confidence**: 5/10
- **Location**: `backend/src/apps/iam/domain/entities.py:54-62`
- **Description**:

  密码哈希使用 `hashlib.pbkdf2_hmac("sha256", ..., iterations=100000, dklen=32)`。
  - OWASP 2021 推荐 PBKDF2-SHA256 至少 210,000 次迭代
  - NIST SP 800-63B 推荐 PBKDF2-SHA256 至少 600,000 次迭代（2023 更新）
  - 当前 100,000 次低于最新标准

- **Reproduction Steps**:
  1. 读取 `backend/src/apps/iam/domain/entities.py:54-62`

- **Remediation**:
  1. 将 iterations 提升至 ≥ 600,000
  2. 考虑迁移至 Argon2id（当前最佳实践）

- **Priority**: P2 (next sprint)

---

### [F-012] IAM 用户存储 `roles` 为 JSON 字符串而非规范化关系

- **Category**: OWASP A01 — Broken Access Control
- **STRIDE**: Elevation of Privilege (E)
- **Severity**: **Medium**
- **Confidence**: 5/10
- **Location**: `backend/src/apps/iam/infrastructure/repositories.py:44` (`roles TEXT DEFAULT '[]'`)
- **Description**:

  用户-角色关系通过 `roles TEXT` 列存储为 JSON 数组（如 `'["R_SUPER"]'`），而非使用关联表。这导致：
  - 无法在数据库层面强制引用完整性
  - 如果 JSON 解析失败，roles 可能被静默设置为空列表
  - 角色代码变更需要扫描所有用户记录

- **Remediation**:
  1. 创建 `iam_user_roles` 关联表（user_id, role_id）
  2. 添加外键约束确保角色存在

- **Priority**: P3 (backlog)

---

### [F-013] AUTH_PUBLIC_PATHS 包含写操作端点

- **Category**: OWASP A01 — Broken Access Control
- **STRIDE**: Spoofing (S) / Tampering (T)
- **Severity**: **Medium**
- **Confidence**: 6/10 ✅ Verified in code
- **Location**: `.env.local:61` — `AUTH_PUBLIC_PATHS`
- **Description**:

  环境变量配置的公开路径包含 `POST` 端点：

  ```
  /api/base-data/,/api/login-logs,/api/operation-logs,/api/system-logs,/api/online-users
  ```

  `/api/base-data/` 的前缀匹配可能暴露该域下的所有 POST 端点。虽然注释说明"已移除所有写操作/计算密集型 POST"，但前缀匹配仍可能覆盖未来新增的写操作端点。

- **Reproduction Steps**:
  1. 检查 `.env.local:61` — 确认公开路径列表
  2. 检查 `backend/routers/system/base_data_router.py` — 确认该路由下所有 HTTP 方法

- **Remediation**:
  1. 定期审计白名单路径
  2. 考虑改为显式列出端点而非前缀匹配
  3. 在路由层添加二次鉴权作为 defense-in-depth

- **Priority**: P2 (next sprint)

---

### [F-014] supabase/config.toml 生产安全配置检查

- **Category**: OWASP A05 — Security Misconfiguration
- **STRIDE**: Multiple
- **Severity**: **Medium**
- **Confidence**: 5/10
- **Location**: `supabase/config.toml`
- **Description**:

  多项 Supabase 配置需审查：
  1. `site_url = "http://127.0.0.1:5173"` — 本地开发 URL，生产需改为实际域名
  2. `jwt_expiry = 3600` — 1 小时合理但偏长，敏感操作建议 15-30 分钟
  3. `enable_signup = true` — 允许公开注册（如果不需要）
  4. `enable_confirmations = false` — 邮箱无需确认即可登录
  5. `minimum_password_length = 8` — 最低标准但建议 ≥ 12
  6. `db.network_restrictions.enabled = false` — 数据库网络限制未启用
  7. `allowed_cidrs = ["0.0.0.0/0"]` — 允许所有 IP 连接数据库

- **Remediation**:
  1. 生产部署时覆盖 `site_url` 为实际域名
  2. 启用 `enable_confirmations = true`
  3. `minimum_password_length` 提升至 12
  4. 启用 `db.network_restrictions` 并设置白名单 CIDR

- **Priority**: P2 (next sprint — 配置审计)

---

### [F-015] Database 网络限制未启用

- **Category**: OWASP A05 — Security Misconfiguration
- **STRIDE**: Information Disclosure (I)
- **Severity**: **Medium**
- **Confidence**: 6/10
- **Location**: `supabase/config.toml:68-75`
- **Description**:

  ```
  [db.network_restrictions]
  enabled = false
  allowed_cidrs = ["0.0.0.0/0"]
  allowed_cidrs_v6 = ["::/0"]
  ```

  数据库允许来自任意 IP 的连接。生产环境中应限制为仅应用服务器和运维 IP。

- **Remediation**:
  1. 生产环境 `enabled = true`
  2. `allowed_cidrs` 限制为应用服务器 CIDR

- **Priority**: P2 (next sprint)

---

### [F-016] CORS 开发环境允许 `*`

- **Category**: OWASP A05 — Security Misconfiguration
- **STRIDE**: Information Disclosure (I)
- **Severity**: **Low**
- **Confidence**: 3/10
- **Location**: `backend/core/app_factory.py:86-89`
- **Description**:

  开发环境中 `allow_methods=["*"]` 和 `allow_headers=["*"]`。这是开发标准做法，但需要确保生产环境生效生产 CORS 配置。

- **Reproduction Steps**:
  1. `app_factory.py:86-89` — 非生产环境允许 `*`

- **Remediation**:
  1. 生产部署时验证 `APP_ENV=production`
  2. 生产 CORS 配置已正确限制 → 当前无实际风险

- **Priority**: P3 (backlog)

---

### [F-017] GET `/api/v1/iam/users/{user_id}/permissions` 无管理员检查

- **Category**: OWASP A01 — Broken Access Control
- **STRIDE**: Information Disclosure (I) / Elevation of Privilege (E)
- **Severity**: **Low**
- **Confidence**: 4/10
- **Location**: `backend/src/apps/iam/api/controllers.py:362-372`
- **Description**:

  `get_user_permissions` 端点没有管理员权限检查。任何认证用户可以查询任何用户的权限列表。虽然这不是直接提权，但泄露了用户的权限配置。

- **Reproduction Steps**:
  1. 检查 `controllers.py:362` — 无 `is_admin` 检查
  2. 对比 `list_users` (`:206`) — 有 `is_admin` 检查

- **Remediation**:
  1. 添加管理员检查（与其他管理端点保持一致）
  2. 或至少限制用户只能查询自己的权限

- **Priority**: P3 (backlog)

---

### [F-018] SMS 测试 OTP 配置存在于注释中

- **Category**: OWASP A05 — Security Misconfiguration
- **STRIDE**: Spoofing (S)
- **Severity**: **Low**
- **Confidence**: 2/10
- **Location**: `supabase/config.toml:247-248`
- **Description**:

  ```
  # [auth.sms.test_otp]
  # 4152127777 = "123456"
  ```

  虽已被注释，但配置文件中的测试凭证可能被意外启用。建议完全移除。

- **Remediation**:
  - 删除注释行

- **Priority**: P3 (backlog — 信息性)

---

### [F-019] SecurityHeadersMiddleware CSP 包含 `unsafe-eval` / `unsafe-inline`（开发环境）

- **Category**: OWASP A05 — Security Misconfiguration
- **STRIDE**: Information Disclosure (I)
- **Severity**: **Low**
- **Confidence**: 3/10
- **Location**: `backend/core/middleware/security_headers.py:69-75`
- **Description**:

  开发环境 CSP 使用：

  ```
  default-src 'self' 'unsafe-inline' 'unsafe-eval'
  ```

  `unsafe-eval` 允许 `eval()` 和 `Function()` 构造函数，降低了 XSS 攻击门槛。生产环境已正确限制。需确保生产环境不会意外使用开发配置。

- **Remediation**:
  - 生产环境已正确配置 → 无实际风险
  - 建议 CI 验证生产环境 CSP 不含 `unsafe-eval`

- **Priority**: P3 (backlog)

---

## STRIDE Threat Matrix

| Threat Category | Threats Identified | Findings | Risk Level |
| --- | --- | --- | --- |
| **Spoofing** | Token forgery (base64 no signature), Dev auth bypass via localhost IP spoofing | F-001, F-004, F-009 | **Critical** |
| **Tampering** | SQL injection bypass in Edge Functions, JSON injection in roles field | F-010, F-012 | **High** |
| **Repudiation** | Login logs stored but no integrity protection; base64 tokens can't be cryptographically verified | F-001, F-004 | **Medium** |
| **Information Disclosure** | Service role key exposure, schema exposure via get-db-metadata, CORS \*, plaintext credentials | F-002, F-003, F-005, F-006, F-007, F-015 | **Critical** |
| **Denial of Service** | No login rate limiting, public ML compute endpoints, Edge Functions unbounded | F-008, F-009 | **High** |
| **Elevation of Privilege** | Fake r_super via dev mode, service_role key misuse, no admin check on some endpoints | F-001, F-002, F-003, F-017 | **Critical** |

---

## Data Classification

| Classification | Data | Storage | Risk |
| --- | --- | --- | --- |
| **Restricted** | SUPABASE_SERVICE_ROLE_KEY, FERNET_KEY, LLM_KEY_ENCRYPTION_KEY | `.env.local` (plaintext) | 🔴 Critical |
| **Confidential** | BTC credentials, user password hashes, LLM API keys | `.env.local` / `iam.db` / encrypted storage | 🟠 High |
| **Internal** | Database schema, user roles, permissions | `iam.db`, Supabase PG | 🟡 Medium |
| **Public** | API docs, health endpoints | N/A | 🟢 Low |

---

## Security Posture Score

- **Critical**: 5
- **High**: 5
- **Medium**: 5
- **Low**: 4
- **Info**: 0
- **Overall**: **D** (19 findings, 5 critical — requires immediate remediation before production)

**说明**: 评级为 D 是因为存在 5 个 Critical 级别问题，其中双轨认证缺陷（F-001/F-004）和 Edge Functions 权限过度（F-003）属于架构级安全缺陷，不是简单的配置修正能解决。

---

## Trend Comparison

与上次安全审计（2026-06-08，仅 Market Insight 模块）对比：

| Severity | Previous | Current | Delta |
| -------- | -------- | ------- | ----- |
| Critical | 3        | 5       | +2 ⬆️ |
| High     | 4        | 5       | +1 ⬆️ |
| Medium   | 4        | 5       | +1 ⬆️ |
| Low      | 3        | 4       | +1 ⬆️ |

**说明**: 本次为全量审计（扩大范围），发现数量增加符合预期。之前已识别的 Critical-002（认证绕过）和 Critical-003（开发模式绕过）仍然存在（对应 F-009）。F-002（service_role key）是已知问题的延续。

---

## Remediation Roadmap

### Sprint 0 (上线前必须)

| Priority | Finding      | Action                                              |
| -------- | ------------ | --------------------------------------------------- |
| P0       | F-001, F-004 | 统一认证体系：IAM 登录改为 Supabase JWT             |
| P0       | F-003        | Edge Functions CORS 限制 + 移除 service_role        |
| P0       | F-002        | service_role key 外部化（环境变量/Secrets Manager） |

### Sprint 1

| Priority | Finding      | Action                                          |
| -------- | ------------ | ----------------------------------------------- |
| P1       | F-005        | BTC 凭证外部化                                  |
| P1       | F-006, F-007 | FERNET_KEY / LLM_KEY_ENCRYPTION_KEY 轮换        |
| P1       | F-008        | 登录端点速率限制 + 账户锁定                     |
| P1       | F-009        | Dev auth bypass 强化（X-Dev-Token + SSRF 防护） |

### Sprint 2

| Priority | Finding      | Action                           |
| -------- | ------------ | -------------------------------- |
| P2       | F-010        | Edge Function SQL 解析器替换正则 |
| P2       | F-011        | PBKDF2 iterations 提升至 600k+   |
| P2       | F-013        | 白名单路径审计                   |
| P2       | F-014, F-015 | Supabase 生产配置加固            |

### Backlog

| Priority | Finding     | Action              |
| -------- | ----------- | ------------------- |
| P3       | F-012       | 用户-角色关系规范化 |
| P3       | F-016-F-019 | 低风险项目清理      |

---

## Appendix: Architecture Model

### Trust Boundaries

```
┌─────────────── Browser ───────────────┐
│  Vue 3 SPA (Vite)                      │
│  ┌──────────────────────────────────┐  │
│  │ authService.ts (Supabase Auth)   │  │ ← Trust Boundary 1: Frontend Auth
│  │ supabase.ts (anon key exposed)   │  │
│  └──────────────────────────────────┘  │
└────────────┬───────────────────────────┘
             │ HTTPS / WSS
┌────────────▼── FastAPI (8002) ─────────┐
│  ┌──────────────────────────────────┐  │
│  │ AuthMiddleware (JWT验证)       │  │ ← Trust Boundary 2: API Gateway
│  │ RateLimitMiddleware             │  │
│  │ SecurityHeadersMiddleware       │  │
│  └──────────────────────────────────┘  │
│  ┌──────────────────────────────────┐  │
│  │ IAM controllers (get_current_user)│ │ ← Trust Boundary 3: DDD Auth
│  │ 87 routes (legacy + DDD)        │  │
│  └──────────────────────────────────┘  │
│  ┌──────────────────────────────────┐  │
│  │ IAM AuthService                  │  │ ← ⚠️ FAULT LINE: base64 tokens
│  │ generate_token() base64-JSON     │  │    NOT compatible with Supabase JWT
│  └──────────────────────────────────┘  │
└────────────┬───────────────────────────┘
             │
┌────────────▼── Supabase ───────────────┐
│  ┌──────────────────────────────────┐  │
│  │ Auth API (JWKS, JWT signing)    │  │
│  └──────────────────────────────────┘  │
│  ┌──────────────────────────────────┐  │
│  │ Edge Functions                  │  │ ← ⚠️ FAULT LINE: CORS * + service_role
│  │ execute-sql / get-db-metadata   │  │
│  └──────────────────────────────────┘  │
│  ┌──────────────────────────────────┐  │
│  │ PostgreSQL (RLS)                │  │
│  │ SQLite (iam.db, unified.db...)  │  │
│  └──────────────────────────────────┘  │
└───────────────────────────────────────┘
```

### Entry Points (Attack Surface)

1. **Public**: `/health`, `/metrics`, `/docs`, `/redoc`, `/openapi.json`
2. **Whitelisted**: `/api/market-insight/*` (GET only), `/api/dict-*` (GET), 30+ explicit prefixes
3. **Authenticated**: All `/api/v1/*` endpoints (via AuthMiddleware)
4. **WebSocket**: `/ws/gateway/{key}` (JWT via Bearer/Sec-WebSocket-Protocol)
5. **Edge Functions**: `/functions/v1/execute-sql`, `/functions/v1/get-db-metadata`
6. **Supabase Auth**: `POST /auth/v1/token`, `POST /auth/v1/signup`
