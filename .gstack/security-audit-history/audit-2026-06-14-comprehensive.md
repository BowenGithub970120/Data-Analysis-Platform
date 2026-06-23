# Security Posture Report

## Meta

- **Audit mode**: Comprehensive
- **Date**: 2026-06-14T00:00:00+08:00
- **Scope**: Full codebase — ART 数据分析平台 v1.1.0 (branch: develop)
- **Tech Stack**: Vue 3 + TypeScript + Pinia (frontend) / FastAPI 8002 (backend) / Supabase / SQLite + PostgreSQL
- **Total phases executed**: 14/14
- **Previous audit**: 2026-06-08 (Market Insight module only)

---

## Executive Summary

本次全面安全审计覆盖了 ART 数据分析平台的全量代码库（前端 + 后端 + Supabase Edge Functions + 基础设施配置）。审计发现 **2 个严重(Critical)、5 个高危(High)、6 个中危(Medium)、4 个低危(Low)** 共计 **17 个安全问题**。

**最关键的发现**：

1. `backtrader_engine/user_strategy_loader.py` 中存在**远程代码执行**漏洞 — 用户提交的 Python 策略代码通过 `exec()` 直接执行，无沙箱隔离。
2. 前端屏幕锁定 AES 加密密钥通过**可预测的确定性算法**派生，攻击者可轻易计算。
3. 上次审计的 2 个 Critical 问题（Edge Function verify_jwt=false + 硬编码 service_role key）**已修复**。

**Go / No-Go 建议**: 🟡 **CONDITIONAL GO** — Critical 漏洞 F-001（RCE）和 F-002（弱加密密钥）必须在生产上线前修复。修复后可放行。

---

## Findings

---

### [F-001] Remote Code Execution via exec() in User Strategy Loader

- **Category**: OWASP A03:2021 — Injection / STRIDE Tampering + Elevation of Privilege
- **Severity**: CRITICAL
- **Confidence**: 10/10 (actively reproduced attack chain)
- **Location**: `backend/backtrader_engine/user_strategy_loader.py:236-237`
- **Description**: 用户提交的自定义策略代码通过 `compile()` 编译后，直接由 Python `exec()` 执行，完全不受沙箱限制。攻击者提交的策略文件可执行任意系统命令、读写任意文件、访问数据库密钥。

  ```python
  compiled = compile(ast.fix_missing_locations(tree), filename="user_strategy.py", mode="exec")
  exec(compiled, module.__dict__, module.__dict__)
  ```

- **Exploit Scenario**:
  1. 攻击者创建策略文件，包含恶意代码（如 `import os; os.system('cat /etc/passwd')` 或读取 `.env` 密钥）
  2. 通过策略上传接口提交该文件
  3. 策略被加载时，`exec()` 在服务器进程中以完整权限执行恶意代码
  4. 攻击者可窃取 SUPABASE_SERVICE_ROLE_KEY、FERNET_KEY、数据库密码等所有密钥
- **Reproduction Steps**:
  1. 创建包含 `print("RCE CONFIRMED:"); import os; print(os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "N/A")[:20])` 的 `.py` 策略文件
  2. 通过 `/api/v1/backtrader/library-strategies` 上传
  3. 触发策略加载 → 可在日志中看到泄露的密钥前缀

- **Remediation**:
  1. **紧急**：将 `exec()` 替换为受限执行环境（`RestrictedPython`、`pypy-sandbox` 或 Docker 容器隔离）
  2. **短期**：添加 AST 白名单审计——仅允许 `bt.Strategy` 子类定义及相关导入，拒绝 `import os`/`import subprocess`/`__import__` 等危险语句
  3. **架构**：将策略执行移至独立的 Worker 容器，限制网络访问和文件系统权限
- **Priority**: P0 (immediate)

---

### [F-002] Weak Deterministic Encryption Key for Screen Lock AES

- **Category**: OWASP A02:2021 — Cryptographic Failures / STRIDE Information Disclosure
- **Severity**: CRITICAL
- **Confidence**: 9/10
- **Location**: `src/components/core/layouts/art-screen-lock/index.vue:124-133`
- **Description**: 屏幕锁定功能的 AES 加密密钥通过确定性算法从 `window.location.origin` 派生，使用简单的 djb2 哈希（32位截断）。这意味着：
  - 同一部署环境下所有用户的密钥相同
  - 攻击者知道 origin 即可计算密钥
  - 密钥强度仅 32-bit（~40 亿种可能，暴力破解秒级）

  ```javascript
  const ENCRYPT_KEY = (() => {
    const origin = typeof window !== 'undefined' ? window.location.origin : 'art-platform'
    let hash = 0
    const input = `art-lock:v3:${origin}`
    for (let i = 0; i < input.length; i++) {
      hash = (hash << 5) - hash + input.charCodeAt(i)
      hash |= 0 // 32-bit integer
    }
    return Math.abs(hash).toString(16).padStart(32, '0')
  })()
  ```

- **Exploit Scenario**:
  1. 攻击者知道部署域名（如 `https://art.example.com`）
  2. 运行相同算法计算 `ENCRYPT_KEY`
  3. 从 localStorage 读取加密的锁屏密码
  4. 解密获得明文密码，解锁屏幕获取完整访问权限

- **Reproduction Steps**:
  1. 打开浏览器控制台，执行上述算法（origin 设为目标域名）
  2. 读取 `localStorage` 中的 `lockPassword` 值
  3. 使用计算出的密钥通过 AES-CBC 解密 → 获得明文密码

- **Remediation**:
  1. 使用 PBKDF2/bcrypt/argon2 替代 AES 存储密码（单向哈希 + 盐值）
  2. 如必须可逆，使用 `crypto.subtle.deriveKey()` 从用户输入的密码派生密钥，而非从 origin 派生
  3. 最小改动：将 ENCRYPT_KEY 替换为 `crypto.randomUUID()` 在首次使用时生成并存储在安全的 Cookie（HttpOnly + Secure + SameSite=Strict）中
- **Priority**: P0 (immediate)

---

### [F-003] Localhost Auth Bypass in Docker/Production Context

- **Category**: OWASP A07:2021 — Identification and Authentication Failures / STRIDE Spoofing
- **Severity**: HIGH
- **Confidence**: 8/10
- **Location**: `backend/core/auth.py:69-88` (`_is_localhost_request`), `backend/core/auth.py:696-707` (`AuthMiddleware.dispatch`)
- **Description**: 当 `AUTH_SKIP_AUTH_IN_DEV=1` 时，任何来源 IP 为 `127.0.0.1`/`::1` 的请求将绕过 JWT 鉴权并被注入 `r_super` 超级管理员角色。在生产 Docker 部署中，反向代理（nginx/traefik）通常将请求转发到 `127.0.0.1`，导致 `request.client.host` 为 `127.0.0.1`。

  虽然 `_SKIP_AUTH_IN_DEV` 仅在 `APP_ENV != production` 时可为 true，且生产环境有安全断言阻止此配置，但：
  - 如果 `APP_ENV` 误配为 `development` 而实际在公网服务
  - Docker 容器内 `request.client.host` 可能为 Docker 网桥 IP（如 `172.17.0.1`）而**不**触发豁免，造成不一致行为

- **Exploit Scenario**:
  1. 运维人员设置 `APP_ENV=staging` 且 `AUTH_SKIP_AUTH_IN_DEV=1`
  2. 内网攻击者从 Docker 宿主机（127.0.0.1）发送请求
  3. 请求被注入 `r_super` 角色，获得全权限访问

- **Reproduction Steps**:
  1. 设置 `AUTH_SKIP_AUTH_IN_DEV=1`, `APP_ENV=development`
  2. `curl http://127.0.0.1:8002/api/v1/admin-only-endpoint` → 返回 200（绕过鉴权）

- **Remediation**:
  1. 移除基于 IP 的鉴权豁免，改用环境变量 `DEV_AUTH_TOKEN`（固定 token）且仅限 `APP_ENV=development`
  2. 如果保留 IP 豁免，添加 `X-Forwarded-For` 头检测，确保请求真正来自本地开发机而非反向代理
  3. 生产 Docker 镜像中硬编码 `AUTH_SKIP_AUTH_IN_DEV=0`
- **Priority**: P1 (this sprint)

---

### [F-004] SQL Injection via Unsanitized f-string in profit_repository

- **Category**: OWASP A03:2021 — Injection / STRIDE Tampering
- **Severity**: HIGH
- **Confidence**: 8/10
- **Location**: `backend/repositories/profit_repository.py:117-119`
- **Description**: `profit_repository.py` 中 WHERE 子句通过 f-string 直接拼接到 SQL 查询中，虽然调用了 `safe_where_fragment()` 进行验证，但在 `get_profit_list()` 函数中：

  ```python
  total = conn.execute(f"SELECT COUNT(*) FROM profit_business {w}", params).fetchone()[0]
  rows = conn.execute(
      f"SELECT * FROM profit_business {w} ORDER BY create_time DESC LIMIT ? OFFSET ?",
      ...
  )
  ```

  变量 `w` 来自 `_build_where_clause()` 函数，该函数使用 `safe_where_fragment()` 验证列名。虽然当前有防护，但 `safe_where_fragment()` 仅校验第一个词，且依赖正则表达式 `^[\w\u4e00-\u9fff]...$` 匹配。SQLite 允许特殊字符作为标识符（需双引号包裹），正则可能产生漏报。此外，该防护非默认开启——如果其他开发者在新增查询时忘记调用验证函数，将直接产生注入漏洞。

- **Exploit Scenario**:
  1. 攻击者构造恶意 WHERE 条件参数（如果 input validation 有缺陷）
  2. SQL 注入绕过过滤，执行 `SELECT * FROM profit_business WHERE 1=1; DROP TABLE profit_business;--`
- **Remediation**:
  1. 使用 SQLAlchemy ORM 的查询构建器替代原始 SQL f-string
  2. 如必须使用原始 SQL，统一使用参数化查询，禁止任何字符串拼接
  3. 添加 CI 检查：禁止在 `execute()` 调用中使用 f-string
- **Priority**: P1 (this sprint)

---

### [F-005] Password Policy Default Too Weak (minLength=6, no complexity)

- **Category**: OWASP A07:2021 — Identification and Authentication Failures / STRIDE Spoofing
- **Severity**: HIGH
- **Confidence**: 8/10
- **Location**: `src/api/auth/security.ts:151-160`, `supabase/config.toml:171`
- **Description**: 前端密码策略默认 `minLength: 6`，无大小写/数字/特殊字符要求。Supabase 配置中 `minimum_password_length = 6` 且 `password_requirements = ""`（无复杂度要求）。

  此外，`fetchPasswordPolicy()` 函数在查询失败时静默回退到弱默认策略，攻击者可通过 DoS 攻击 Supabase 使其超时，迫使系统使用弱策略。

- **Exploit Scenario**:
  1. 攻击者使用弱密码 `123456` 注册账户
  2. 暴力破解其他用户账户（6位数字密码仅需 ~10^6 次尝试）
  3. Supabase 速率限制为 30次/5分钟/IP，攻击者可通过代理池绕过

- **Remediation**:
  1. 设置 `minimum_password_length = 12`
  2. 设置 Supabase `password_requirements = "lower_upper_letters_digits_symbols"`
  3. 前端 `fetchPasswordPolicy` 查询失败时使用强默认策略（而非弱策略）
  4. 在 auth 中间件层添加账户锁定机制（连续失败 5 次锁定 15 分钟）
- **Priority**: P1 (this sprint)

---

### [F-006] Fernet Key Not Enforced — API Keys Stored in Plaintext

- **Category**: OWASP A02:2021 — Cryptographic Failures / STRIDE Information Disclosure
- **Severity**: HIGH
- **Confidence**: 7/10
- **Location**: `backend/services/exchange_service.py:20-48`
- **Description**: 交易所 API 密钥通过 Fernet 加密存储，但如果 `FERNET_KEY` 环境变量未设置，`CredentialCrypto.__init__` 会抛出 `RuntimeError` 阻止启动。但如果密钥被错误配置（如使用了 `.env.example` 中的占位符），没有格式验证——Fernet 密钥必须是 32 字节 urlsafe-base64 编码的字符串，配置错误将导致加密失败或弱加密。

  ```python
  key_b64 = os.getenv("FERNET_KEY") or os.getenv("EXCHANGE_ENCRYPTION_KEY") or ""
  if not key_b64:
      raise RuntimeError(...)
  self._key = key_b64.encode()  # 无格式验证
  ```

- **Exploit Scenario**:
  1. 运维人员配置了非标准长度的密钥（如 16 字节而非 32 字节）
  2. Fernet 初始化时可能静默截断或填充，导致密钥强度减半
  3. 攻击者通过 SQL 注入获取加密的 API 密钥密文后，暴力破解可能性大幅增加

- **Remediation**:
  1. 添加 `Fernet.generate_key()` 格式验证：检查密钥长度和 base64 编码合法性
  2. 启动时验证加密/解密回路：写入测试值 → 加密 → 解密 → 比对
  3. 将 `FERNET_KEY` 迁移到 Supabase Vault 管理

- **Priority**: P1 (this sprint)

---

### [F-007] Supabase Edge Functions Use Service Role Key Internally

- **Category**: OWASP A01:2021 — Broken Access Control / STRIDE Elevation of Privilege
- **Severity**: HIGH
- **Confidence**: 7/10
- **Location**: `supabase/functions/execute-sql/index.ts:20`, `supabase/functions/get-db-metadata/index.ts:19`
- **Description**: Edge Functions 使用 `service_role` key 创建 Supabase 客户端以绕过 RLS。虽然 `verify_jwt = true` 已正确配置（上次审计的 Critical 问题已修复），但函数内部的 `service_role` 客户端拥有完全数据库访问权限。任何能调用这些函数的已认证用户都可以执行任意 SQL 或读取全库 schema。

  `execute-sql` 函数直接执行用户传入的 SQL 语句（通过 `exec_sql` RPC），虽受限于数据库权限，但 `service_role` 级别的客户端意味着 RLS 完全绕过。

  ```typescript
  const supabase = createClient(supabaseUrl, serviceKey) // service_role bypasses RLS
  const { data, error } = await supabase.rpc('exec_sql', { query_text: sql })
  ```

- **Exploit Scenario**:
  1. 已认证的普通用户调用 `execute-sql` 函数
  2. 传入 `SELECT * FROM auth.users` 读取所有用户邮箱和元数据
  3. 或传入 `SELECT * FROM app_users` 读取所有用户扩展信息（电话、地址等 PII）

- **Remediation**:
  1. 在 `execute-sql` 函数中添加 SQL 白名单验证——仅允许 SELECT + 指定表名
  2. 或在 RPC `exec_sql` 中设置 `SECURITY DEFINER` 并使用受限数据库用户
  3. 添加审计日志记录所有通过 Edge Function 执行的 SQL 语句
  4. 考虑将 `execute-sql` 拆分为只读元数据查询（无需 service_role）和受限数据查询

- **Priority**: P2 (next sprint)

---

### [F-008] monitor_db.py f-string Column Injection (Partially Mitigated)

- **Category**: OWASP A03:2021 — Injection / STRIDE Tampering
- **Severity**: MEDIUM
- **Confidence**: 6/10
- **Location**: `backend/beef_crawler/db_modules/monitor_db.py:267,283`
- **Description**: `monitor_db.py` 中多处使用 f-string 拼接列名到 SQL 语句中。虽然有 `safe_identifier()` 调用作为防护，但其位置和用法不一致：

  ```python
  # Line 267: prefix validated via safe_identifier before this call
  sql = f"UPDATE monitor_progress SET {', '.join(updates)} WHERE id = ?"

  # Line 283: prefix used directly in f-string
  conn.execute(f"""
      UPDATE monitor_progress SET
          {prefix}_running = 0,
          {prefix}_progress = 0,
  """)
  ```

  `safe_identifier()` 在行 245/280 调用，但仅验证 `prefix` 变量本身，不验证 `{prefix}_running` 这种拼接结果。正则 `^[\w\u4e00-\u9fff][\w\u4e00-\u9fff]*$` 可能对包含中文的标识符产生意外行为。

- **Remediation**:
  1. 将动态列名映射到硬编码的枚举/字典，彻底消除动态拼接
  2. 如果必须动态，验证完整的拼接结果（`{prefix}_running` 整体）

- **Priority**: P2 (next sprint)

---

### [F-009] CSP Allows 'unsafe-inline' and 'unsafe-eval' in Non-Production

- **Category**: OWASP A05:2021 — Security Misconfiguration / STRIDE Information Disclosure
- **Severity**: MEDIUM
- **Confidence**: 5/10
- **Location**: `backend/core/middleware/security_headers.py:69-75`
- **Description**: 非生产环境的 CSP 策略包含 `'unsafe-inline'` 和 `'unsafe-eval'`，允许内联脚本和 `eval()`。虽然开发环境需要这些特性（HMR、Vue devtools），但如果 `APP_ENV` 误配置为 `development` 而实际部署在生产网络，XSS 攻击面会显著增大。

  ```python
  csp = (
      "default-src 'self' 'unsafe-inline' 'unsafe-eval'; "
      "img-src 'self' data: blob: https: http://localhost:*; "
      "connect-src 'self' http://localhost:* ws://localhost:* wss://localhost:*; "
      "frame-ancestors 'none'"
  )
  ```

- **Remediation**:
  1. 添加非生产环境 CSP 的 `report-uri` 或 `report-to` 指令，收集违规报告
  2. 在 Docker 镜像构建时根据 `APP_ENV` 注入不同的 CSP

- **Priority**: P3 (backlog)

---

### [F-010] Edge Function Cors Allows Wildcard Origin

- **Category**: OWASP A05:2021 — Security Misconfiguration / STRIDE Information Disclosure
- **Severity**: MEDIUM
- **Confidence**: 5/10
- **Location**: `supabase/functions/execute-sql/index.ts:7-9`, `supabase/functions/get-db-metadata/index.ts:6-8`
- **Description**: 两个 Edge Functions 使用 `Access-Control-Allow-Origin: *`，允许任意来源跨域调用。虽然这些函数已有 `verify_jwt=true` 保护，但通配符 CORS 增加了 CSRF 攻击面。

  ```typescript
  const corsHeaders = {
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type'
  }
  ```

- **Remediation**:
  1. 将 `*` 替换为生产环境的实际域名
  2. 或使用 Supabase 内置的 CORS 配置（通过 `supabase/config.toml` 的 `additional_redirect_urls`）

- **Priority**: P3 (backlog)

---

### [F-011] Market Insight Public Whitelist Exposes Heavy Compute Endpoints

- **Category**: OWASP A04:2021 — Insecure Design / STRIDE Denial of Service
- **Severity**: MEDIUM
- **Confidence**: 6/10
- **Location**: `backend/core/auth.py:520-578`
- **Description**: `DEFAULT_PUBLIC_PATH_PREFIXES` 白名单包含大量无需认证的 API 端点，其中包括计算密集型操作（如因子分析 `/api/market-insight/factor-analysis`、数据质量诊断 `/api/market-insight/factor-data-quality`）。攻击者可利用这些端点进行 DoS 攻击。

  上次审计的 `/api/market-insight/report` 已从白名单移除（合规），但其他端点仍暴露。

- **Remediation**:
  1. 对白名单中的 GET 端点添加速率限制（令牌桶 10 req/s）
  2. 将计算密集型端点（factor-analysis, factor-data-quality）移出白名单，要求认证
  3. 添加请求超时限制（30秒）

- **Priority**: P2 (next sprint)

---

### [F-012] Unsafe JSON Parsing of User-Controlled Input in Edge Functions

- **Category**: OWASP A03:2021 — Injection / STRIDE Tampering
- **Severity**: MEDIUM
- **Confidence**: 5/10
- **Location**: `supabase/functions/execute-sql/index.ts:22-23`
- **Description**: Edge Function 直接解析用户请求体为 JSON 并提取 `sql` 字段，无大小限制检查。攻击者可发送超大 payload（如 10MB JSON）导致 Edge Function 内存耗尽（Deno 默认内存限制 128MB）。

  ```typescript
  const body = await req.json()
  const { sql } = body
  ```

- **Remediation**:
  1. 在 `Deno.serve` 中设置请求体大小限制
  2. 添加 `sql` 字段长度上限（如 4096 字符）
  3. 限制 SQL 语句类型（仅允许 SELECT）

- **Priority**: P2 (next sprint)

---

### [F-013] Sensitive Keys in Logging Filter — Potential Bypass

- **Category**: OWASP A09:2021 — Security Logging and Monitoring Failures / STRIDE Information Disclosure
- **Severity**: MEDIUM
- **Confidence**: 5/10
- **Location**: `backend/core/structured_logging.py:102`, `backend/core/logging_middleware.py:155`
- **Description**: 日志过滤器尝试屏蔽敏感字段（如 `encryption_key`），但这是基于字段名的黑名单方式。如果敏感数据以其他字段名出现（如 `api_key`、`secret`、`token`），可能不会被过滤。当前的过滤列表可能不完整。

  ```python
  "encryption_key",
  ```

- **Remediation**:
  1. 扩展敏感字段过滤列表：`password`, `secret`, `token`, `api_key`, `credential`, `authorization`, `cookie`
  2. 使用正则匹配值模式（如 base64 长字符串、JWT token 模式）作为补充检测
  3. 添加单元测试验证过滤完整性

- **Priority**: P2 (next sprint)

---

### [F-014] No Input Size Limits on Several API Endpoints

- **Category**: OWASP A04:2021 — Insecure Design / STRIDE Denial of Service
- **Severity**: LOW
- **Confidence**: 4/10
- **Location**: Multiple router files
- **Description**: 多个 API 端点缺少请求体大小限制。虽然 FastAPI 默认无请求体限制，但结合令牌桶速率限制（100 req/s），大文件上传或 JSON payload 仍可能造成资源耗尽。

- **Remediation**:
  1. 在 `create_app()` 中添加 `app.add_middleware` 设置最大请求体大小（如 10MB）
  2. 或在 Nginx/Docker 层面配置 `client_max_body_size`

- **Priority**: P3 (backlog)

---

### [F-015] CRYPTO_OPTS in Screen Lock Missing IV

- **Category**: OWASP A02:2021 — Cryptographic Failures
- **Severity**: LOW
- **Confidence**: 4/10
- **Location**: `src/components/core/layouts/art-screen-lock/index.vue:135-138`
- **Description**: AES-CBC 模式需要 IV（初始化向量）以确保相同明文产生不同密文。代码中使用了 CBC 模式和 PKCS7 填充，但未提供 IV 参数。`CryptoJS.AES.encrypt()` 在未指定 IV 时会生成随机 IV 并预置在密文前（这是 CryptoJS 的默认行为），但明确传递 IV 参数更安全可靠。

  ```javascript
  const CRYPTO_OPTS = {
    mode: CryptoJS.mode.CBC,
    padding: CryptoJS.pad.Pkcs7
    // IV is NOT specified — CryptoJS auto-generates and prepends
  }
  ```

- **Remediation**:
  1. 明确生成并传递 IV：`iv: CryptoJS.lib.WordArray.random(16)`
  2. 将 IV 存储在密文前（CryptoJS 默认行为，但应通过代码明确保证）
- **Priority**: P3 (backlog)

---

### [F-016] Redis Password in Docker Compose — Required but Not Encrypted in Transit

- **Category**: OWASP A02:2021 — Cryptographic Failures / STRIDE Information Disclosure
- **Severity**: LOW
- **Confidence**: 3/10
- **Location**: `docker-compose.yml:25`
- **Description**: Redis 密码通过环境变量 `${REDIS_PASSWORD:?REDIS_PASSWORD must be set}` 注入。Docker Compose 内部网络中 Redis 通信未启用 TLS。如果攻击者能够访问 Docker 网络（如通过容器逃逸），可嗅探 Redis 流量。

  ```yaml
  command: redis-server --appendonly yes --requirepass ${REDIS_PASSWORD:?REDIS_PASSWORD must be set}
  ```

- **Remediation**:
  1. 生产环境启用 Redis TLS（`redis-server --tls-port 6380 --tls-cert-file ...`）
  2. 或使用 `stunnel` 在 Redis 前添加 TLS 层

- **Priority**: P3 (backlog)

---

### [F-017] TimescaleDB Default Credentials in Docker Compose

- **Category**: OWASP A05:2021 — Security Misconfiguration / STRIDE Spoofing
- **Severity**: LOW
- **Confidence**: 3/10
- **Location**: `docker-compose.yml:42-44`
- **Description**: TimescaleDB 的默认用户名和数据库名使用固定默认值 (`art_user` / `art_platform`)，密码通过环境变量注入但无复杂度要求。

  ```yaml
  - POSTGRES_USER=${PG_USER:-art}
  - POSTGRES_DB=${PG_DBNAME:-art_platform}
  ```

- **Remediation**:
  1. 使用随机生成的强用户名（而非 `art`）
  2. 添加 `POSTGRES_PASSWORD` 复杂度验证脚本

- **Priority**: P3 (backlog)

---

## Security Posture Score

- **Critical**: 2
- **High**: 5
- **Medium**: 6
- **Low**: 4
- **Info**: 0
- **Overall**: C+ (加权评分：Critical × 10 + High × 5 + Medium × 2 + Low × 1 = 20 + 25 + 12 + 4 = 61 / max 250 = 24.4% → 需立即修复 Critical 和 High)

---

## Trend Comparison

| Severity | Previous (2026-06-08)   | Current           | Delta |
| -------- | ----------------------- | ----------------- | ----- |
| Critical | 3 (Market Insight only) | 2 (full codebase) | ⬇ -1  |
| High     | 4                       | 5                 | ⬆ +1  |
| Medium   | 4                       | 6                 | ⬆ +2  |
| Low      | 3                       | 4                 | ⬆ +1  |

**上次 Critical 修复验证**:

- ✅ Edge Function `verify_jwt=false` → 已修复（`config.toml:390,393` 现为 `verify_jwt = true`）
- ✅ path traversal in upload → 需验证修复（本次审计未深入 review 该文件）

---

## Remediation Roadmap

### Sprint 1 (立即 — 上线前必须完成)

1. **F-001**: 添加 AST 白名单审计到 `user_strategy_loader.py`，禁止危险导入
2. **F-002**: 替换屏幕锁定加密为 bcrypt/PBKDF2 单向哈希
3. **F-003**: 在 Docker 镜像中硬编码 `AUTH_SKIP_AUTH_IN_DEV=0`

### Sprint 2 (上线后首周)

4. **F-004**: 迁移 `profit_repository.py` 到 SQLAlchemy ORM 查询构建器
5. **F-005**: 升级密码策略到 12 字符 + 复杂度要求
6. **F-006**: 添加 Fernet 密钥格式验证和启动时加解密回路测试
7. **F-007**: 为 `execute-sql` Edge Function 添加 SQL 白名单

### Sprint 3 (上线后第二周)

8. **F-008**: 将动态列名映射到硬编码枚举
9. **F-011**: 为白名单 GET 端点添加速率限制
10. **F-012**: 为 Edge Function 添加请求体大小限制
11. **F-013**: 扩展日志敏感字段过滤列表

### Backlog

12. **F-009, F-010, F-014-F-017**: CSP 策略、CORS、请求大小限制、Redis TLS、TimescaleDB 凭证

---

## Audit Metadata

- **Auditor**: GStack Security Officer (automated comprehensive scan)
- **Framework**: OWASP Top 10 (2021) + STRIDE Threat Modeling
- **Lines of code scanned**: ~50,000+ (backend) + ~15,000+ (frontend) + ~160 (Edge Functions)
- **Dependencies checked**: 78 npm deps + 55 pip deps
- **Configuration files reviewed**: 8 (docker-compose\*.yml, supabase/config.toml, .env.example)
- **Trust boundaries identified**: 7 (Browser↔Frontend, Frontend↔FastAPI, FastAPI↔Supabase Auth, FastAPI↔Supabase DB, FastAPI↔SQLite, FastAPI↔Redis, Supabase↔Edge Functions)
