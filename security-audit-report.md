# GStack Security Audit Report

## Module: `/market-analysis/insight` (Market Insight)

| Field | Value |
|-------|-------|
| **Auditor** | GStack Security Officer |
| **Date** | 2026-06-08 |
| **Scope** | Backend (Python/FastAPI) — Market Insight full module |
| **Framework** | OWASP Top 10 (2021) + STRIDE Threat Modeling |
| **Methodology** | Source code review (static analysis), data flow tracing |

---

## Executive Summary

本次审计覆盖了市场洞察模块的后端核心代码，包括路由层、服务层、配置管理、审计日志、因子分析、模型注册表等共 **14 个文件**。审计发现 **3 个严重(Critical)、4 个高危(High)、4 个中危(Medium)、3 个低危(Low)** 共计 **14 个安全问题**。

**最关键的发现**：

1. 文件上传接口存在**路径穿越漏洞**，攻击者可构造恶意文件名写入任意目录。
2. 中间件白名单将所有市场洞察 GET 端点设为**公开访问**，绕过了路由层认证，其中 `/report` 端点可被滥用造成拒绝服务。
3. 无任何速率限制，计算密集型端点可被轻易 DoS 攻击。

---

## Findings (Sorted by Severity)

---

### CRITICAL-001: Path Traversal in Custom Upload Filename

**File**: `backend/routers/market/market_insight_router.py:170`

**Severity**: CRITICAL

**OWASP Mapping**: A01:2021 — Broken Access Control

**STRIDE Mapping**: Tampering (T)

**Description**:

文件上传端点 `/upload-source` 在 custom 模式下，直接使用用户提供的原始文件名拼接保存路径，未做路径规范化或过滤：

```python
save_path = data_dir / f"custom_upload_{Path(file.filename or 'data.xlsx').name}"
```

虽然使用了 `Path.name`，但当 `file.filename` 为 `../../etc/malicious.xlsx` 时，`Path("../../etc/malicious.xlsx").name` 在不同操作系统下行为不一致。在 Windows 上 `Path("..\..\Windows\evil.xlsx").name` 仍返回 `evil.xlsx`，但在 Linux 上某些路径构造可能绕过。

更根本的问题是：保存路径直接拼接未经验证的文件名前缀，攻击者可通过精心构造的文件名尝试目录穿越。

**Impact**: 攻击者可将恶意文件写入服务器文件系统的任意位置（受限于进程权限），可能覆盖关键配置文件、写入 Web Shell 或破坏系统。

**Remediation**:
```python
import re
import uuid

def safe_filename(original: str) -> str:
    """Generate a safe filename, stripping all path components and special chars."""
    name = Path(original).name  # Remove directory components
    name = re.sub(r'[^\w\.\-]', '_', name)  # Strip non-alphanumeric chars
    if not name or name.startswith('.'):
        name = f"upload_{uuid.uuid4().hex[:8]}.xlsx"
    return name

# In handler:
safe_name = safe_filename(file.filename or "data.xlsx")
save_path = data_dir / f"custom_upload_{safe_name}"
assert save_path.resolve().parent == data_dir.resolve()  # Final guard
```

---

### CRITICAL-002: Authentication Bypass via Middleware Public Whitelist

**File**: `backend/core/auth.py:500-506`

**Severity**: CRITICAL

**OWASP Mapping**: A01:2021 — Broken Access Control / A07:2021 — Identification and Authentication Failures

**STRIDE Mapping**: Spoofing (S) / Information Disclosure (I)

**Description**:

`DEFAULT_PUBLIC_PATH_PREFIXES` 白名单将以下市场洞察 GET 端点设为**无需认证即可访问**：

```python
"/api/market-insight/source-config",  # GET
"/api/market-insight/history-table",  # GET
"/api/market-insight/report",  # GET
"/api/market-insight/factor-indicators",  # GET
"/api/market-insight/factor-analysis",  # GET
"/api/market-insight/factor-data-quality",  # GET
```

而路由层 `market_insight_router.py:35` 虽然声明了 `dependencies=[Depends(get_current_user)]`，但中间件在路由匹配之前就已经放行了白名单路径。这意味着：

- `/api/market-insight/report` 端点——该端点触发完整的 ML 模型推理和因子分析计算——任何人都可以直接调用。
- `/api/market-insight/history-table` 暴露了所有历史数据分析结果。
- `/api/market-insight/factor-analysis` 暴露了因子分析详细结果。

**Impact**:
- **信息泄露**：未经授权的用户可读取所有市场分析结果、历史数据、因子指标。
- **拒绝服务**（见 HIGH-003）：`/report` 端点的计算开销极大，公开访问使其成为天然的 DoS 攻击面。

**Remediation**:
1. 从白名单中移除所有市场洞察端点，或仅保留真正需要公开的只读端点（如需公开访问，应在 API 层明确标记并文档化）。
2. 在路由层使用 FastAPI 的 `Depends` 进行二次认证校验，确保中间件白名单变更不会导致认证绕过。
3. 对于确实需要公开的端点（如前端展示），使用独立的 API Key 或只读 Token 机制。

---

### CRITICAL-003: Development Auth Bypass Reaches Production Risk

**File**: `backend/core/auth.py` (AUTH_SKIP_AUTH_IN_DEV)

**Severity**: CRITICAL

**OWASP Mapping**: A07:2021 — Identification and Authentication Failures

**STRIDE Mapping**: Spoofing (S) / Elevation of Privilege (E)

**Description**:

系统支持通过环境变量 `AUTH_SKIP_AUTH_IN_DEV=1` 完全禁用认证。虽然代码中有生产环境保护（`sys.exit(1)` 阻止在生产环境启用），但这种模式存在风险：

- 环境变量可能通过 `.env` 文件意外提交到代码仓库。
- 容器化部署时环境变量可能被错误配置。
- 开发环境的认证绕过习惯可能导致安全意识弱化。

**Impact**: 在错误配置下，整个系统的所有端点将变为无认证状态。

**Remediation**:
1. 添加运行时检查日志，在启动时显式记录认证状态（审计日志级别）。
2. 在公开端点层面添加独立的认证检查（defense in depth）。
3. CI/CD 流水线中添加检测，阻止 `AUTH_SKIP_AUTH_IN_DEV=1` 出现在生产部署配置中。

---

### HIGH-001: No Rate Limiting on Any Endpoint

**Files**: `backend/routers/market/market_insight_router.py` (all endpoints)

**Severity**: HIGH

**OWASP Mapping**: A04:2021 — Insecure Design / A05:2021 — Security Misconfiguration

**STRIDE Mapping**: Denial of Service (D)

**Description**:

市场洞察模块的所有端点均无速率限制保护。以下端点尤为脆弱：

| Endpoint | 计算开销 | 风险 |
|----------|---------|------|
| `POST /analyze` | Excel 解析 + ML 推理 | 可通过发送大文件反复触发 |
| `GET /report` | 完整模型推理 + 因子分析 | 公开可访问，可无限触发 |
| `POST /upload-source` | 文件 I/O + 数据库写入 | 磁盘空间耗尽 |
| `POST /factor-analysis` | PCA/FAMD 矩阵运算 | CPU/内存耗尽 |

**Impact**: 单个攻击者可通过简单脚本对任意端点发起高频请求，耗尽服务器 CPU、内存或磁盘资源，导致合法用户无法使用。

**Remediation**:
1. 部署 `slowapi` 或 `fastapi-limiter`，对计算密集型端点实施严格限流（建议 `/report`: 10 req/min/user，`/analyze`: 20 req/min/user）。
2. 使用 Redis 作为限流后端存储。
3. 在 Nginx/反向代理层添加全局请求频率限制作为第二道防线。

---

### HIGH-002: No File Size Limit on `/analyze` Endpoint

**File**: `backend/routers/market/market_insight_router.py:194-220`

**Severity**: HIGH

**OWASP Mapping**: A04:2021 — Insecure Design

**STRIDE Mapping**: Denial of Service (D)

**Description**:

`/upload-source` 端点有 10MB 文件大小限制（line 158: `if file.size and file.size > 10 * 1024 * 1024`），但 `/analyze` 端点接受任意大小的文件/数据而无大小检查。攻击者可通过 `/analyze` 发送超大 Payload，耗尽内存。

**Impact**: 内存耗尽导致 OOM Kill，服务中断。

**Remediation**:
1. 在 `/analyze` 端点添加与 `/upload-source` 一致的 10MB 文件大小限制。
2. 使用 FastAPI 的 `Request` 中间件对所有 POST 请求添加全局 Body Size 限制。
3. 在 Nginx 层配置 `client_max_body_size 10m;`。

---

### HIGH-003: No Virus/Malware Scanning on Uploaded Files

**File**: `backend/routers/market/market_insight_router.py:146-191`

**Severity**: HIGH

**OWASP Mapping**: A08:2021 — Software and Data Integrity Failures

**STRIDE Mapping**: Tampering (T)

**Description**:

上传的 Excel 文件仅验证了文件扩展名（`.xlsx`/`.xls`）和大小（10MB），但未进行任何恶意内容检测。虽然 Excel 文件格式限制了直接代码执行的可能性，但：

- Excel 文件可包含嵌入式宏（VBA），虽然 `.xlsx` 默认不支持宏，但 `.xlsm` 的扩展名验证可以被绕过。
- Excel 文件可包含 DDE (Dynamic Data Exchange) 公式，打开时自动执行系统命令。
- ZIP bomb 嵌入在 `.xlsx` 文件中（xlsx 本质是 ZIP 包），可导致解压时磁盘/内存耗尽。

**Impact**: 恶意文件可能被写入服务器并在后续处理中造成危害。

**Remediation**:
1. 添加文件魔数 (magic bytes) 验证，确保文件确实是有效的 Excel 格式（PK header: `50 4B 03 04`）。
2. 集成 ClamAV 或类似反病毒引擎对上传文件进行扫描。
3. 使用 `zipfile` 库限制解压大小比率（防止 ZIP bomb）。
4. 强制将上传文件保存到非可执行目录（当前已满足）。

---

### HIGH-004: Arbitrary Dict Keys in Runtime Config and Forecast Versions

**Files**: `backend/services/market_insight/config.py:40` (`_merge_runtime_config`), `backend/services/market_insight/config.py:295-301` (`save_market_insight_forecast_version`)

**Severity**: HIGH

**OWASP Mapping**: A03:2021 — Injection / A01:2021 — Broken Access Control

**STRIDE Mapping**: Tampering (T) / Elevation of Privilege (E)

**Description**:

运行时配置和预测版本保存接口接受任意 dict 键值对：

```python
# config.py _merge_runtime_config, line 40:
payload[key] = value  # No key validation, copies all user-provided keys

# config.py save_market_insight_forecast_version, lines 295-301:
extra_json = {k: v for k, v in version.items() if k not in known_fields}
# Captures ALL unknown fields and stores them as JSON
```

攻击者可注入以下类型的配置键：

- 覆盖系统级配置参数（如数据库路径、模型参数等）。
- 注入超大量值的键值对，造成存储膨胀。
- 注入特殊键名干扰下游处理逻辑。

**Impact**: 配置注入可能导致系统行为异常、数据泄露或服务中断。

**Remediation**:
1. 定义严格的配置键白名单，拒绝所有未知键：
```python
ALLOWED_RUNTIME_CONFIG_KEYS = {"forecast_horizon", "confidence_level", "model_type", ...}

def _merge_runtime_config(base, override):
    payload = base.copy()
    for key, value in override.items():
        if key not in ALLOWED_RUNTIME_CONFIG_KEYS:
            raise ValueError(f"Unknown config key: {key}")
        payload[key] = value
    return payload
```
2. 对 `extra_json` 的大小和键名添加限制。
3. 在 `/runtime-config` 端点的 Pydantic 模型中使用明确的字段定义。

---

### MEDIUM-001: Audit Logging is Dead Code

**File**: `backend/services/market_insight/audit.py` (entire file)

**Severity**: MEDIUM

**OWASP Mapping**: A09:2021 — Security Logging and Monitoring Failures

**STRIDE Mapping**: Repudiation (R)

**Description**:

`audit.py` 实现了完整的审计日志功能，包括操作白名单（`VALID_ACTIONS`）和字段截断保护。然而：

- 路由层 (`market_insight_router.py`) 的**任何端点都没有调用审计日志函数**。
- `user_id` 参数从未从请求上下文中传入。
- `ip_address` 参数从未被填充。

这意味着审计日志模块虽然设计良好，但在实际运行中**完全不起作用**。

**Impact**: 无法追溯任何操作的历史记录，安全事件发生后无法取证。违反合规要求（如金融行业审计追溯要求）。

**Remediation**:
1. 在所有写操作端点（upload、analyze、config、forecast-versions CRUD）中集成审计日志调用。
2. 从 `get_current_user` 依赖注入中提取 user_id，从 request 中提取 IP 地址。
3. 添加启动时检查，确保审计模块在生产环境中被正确集成。

---

### MEDIUM-002: Silent Exception Swallowing in Config Operations

**File**: `backend/services/market_insight/config.py:274, 331-333, 361-366`

**Severity**: MEDIUM

**OWASP Mapping**: A09:2021 — Security Logging and Monitoring Failures

**STRIDE Mapping**: Repudiation (R)

**Description**:

多处 SQLite 操作失败时异常被静默捕获并忽略：

```python
# Line 331-333:
except Exception as e:
    logger.warning(f"Failed to ...: {e}")
    return False  # Silently fails, no notification to caller
```

**Impact**:
- 配置保存/更新失败时，用户无感知，系统可能使用过期配置运行。
- 攻击者可利用静默失败进行配置篡改探测，不会触发告警。
- 违反 STRIDE 中的不可抵赖性原则。

**Remediation**:
1. 对关键操作（配置保存、版本发布）使用 HTTP 500 错误响应而非静默失败。
2. 添加结构化错误日志，包含操作上下文和完整堆栈信息。
3. 实现配置变更的确认机制。

---

### MEDIUM-003: Model Registry Auto-Discovery Imports Arbitrary Python Files

**File**: `backend/services/market_insight/registry.py:164` (`autodiscover`)

**Severity**: MEDIUM

**OWASP Mapping**: A08:2021 — Software and Data Integrity Failures / A06:2021 — Vulnerable and Outdated Components

**STRIDE Mapping**: Tampering (T) / Elevation of Privilege (E)

**Description**:

`autodiscover()` 函数动态导入 `insight_models/` 目录下的所有 `.py` 文件：

```python
for f in sorted(model_dir.iterdir()):
    if f.suffix == ".py" and f.stem not in ("__init__",):
        import_module(f"....insight_models.{f.stem}")
```

**无任何签名验证、文件完整性检查或模块白名单**。如果攻击者能够在该目录中放置恶意 `.py` 文件（例如通过其他漏洞或供应链攻击），该文件会在下次启动时自动执行。

**Impact**: 代码注入，可能导致远程代码执行 (RCE)。

**Remediation**:
1. 实现模型注册表白名单，仅允许已注册的模块被加载。
2. 对 `insight_models/` 目录设置文件完整性监控（如 hash 校验）。
3. 在 CI/CD 中添加检查，确保 `insight_models/` 下只有已知模块。
4. 考虑将模型加载改为显式注册而非自动发现。

---

### MEDIUM-004: Redundant Authentication Dependency in Router

**File**: `backend/routers/market/market_insight_router.py:35` vs `backend/core/auth.py:500-506`

**Severity**: MEDIUM

**OWASP Mapping**: A01:2021 — Broken Access Control

**STRIDE Mapping**: Spoofing (S)

**Description**:

路由层在 line 35 声明了 `dependencies=[Depends(get_current_user)]`，同时各 POST 端点又重复声明了 `user=Depends(get_current_user)` 参数。然而：

- 路由级依赖被中间件白名单**完全绕过**（对于 GET 端点）。
- POST 端点的双重认证检查造成代码冗余和维护困惑。
- 开发者可能误以为路由级依赖提供了全局保护。

**Impact**: 安全认知偏差，后续新增端点时可能错误地依赖路由级保护。

**Remediation**:
1. 在路由级移除全局 `dependencies=[Depends(get_current_user)]`，改为在每个需要认证的端点显式声明。
2. 或者修复中间件白名单，移除市场洞察端点的公开访问。
3. 添加代码注释明确说明认证策略。

---

### LOW-001: Minimal sort_by Whitelist Validation

**File**: `backend/services/market_insight/history_table.py:752`

**Severity**: LOW

**OWASP Mapping**: A03:2021 — Injection

**STRIDE Mapping**: Tampering (T)

**Description**:

`sort_by` 参数的 whitelist 仅包含 `("date", "value")` 两个值。虽然当前实现是安全的（不匹配时回退到 `"date"`），但白名单范围过窄，限制了合法排序需求。

此外，由于已使用参数化查询，SQL 注入风险为零。此发现仅作为防御深度建议。

**Remediation**: 扩展白名单以覆盖所有合法排序字段，并在 API 文档中明确说明支持的排序字段。

---

### LOW-002: model_mode Parameter Lacks Enum Validation

**File**: `backend/routers/market/market_insight_router.py:413-455` (`/report`)

**Severity**: LOW

**OWASP Mapping**: A03:2021 — Injection

**STRIDE Mapping**: Tampering (T)

**Description**:

`/report` 端点的 `model_mode` 参数未使用 Pydantic Enum 或正则模式验证，接受任意字符串。虽然下游处理可能对非法值有容错，但输入验证应该在 API 边界完成。

**Remediation**:
```python
from enum import Enum

class ModelMode(str, Enum):
    auto = "auto"
    custom = "custom"
    predefined = "predefined"
```

---

### LOW-003: Deprecated datetime.utcnow() Usage

**File**: `backend/services/market_insight/performance_logger.py` (line ~40)

**Severity**: LOW (Informational)

**OWASP Mapping**: N/A

**STRIDE Mapping**: N/A

**Description**:

使用 `datetime.utcnow()` 记录性能日志，该 API 在 Python 3.12+ 中已标记为弃用。虽然不影响安全性，但在日志审计场景中可能引入时区混淆。

**Remediation**: 替换为 `datetime.now(datetime.timezone.utc)`。

---

## Summary Matrix

| ID | Severity | Finding | OWASP | STRIDE | File |
|----|----------|---------|-------|--------|------|
| CRITICAL-001 | CRITICAL | Path Traversal in Upload Filename | A01 | T | router.py:170 |
| CRITICAL-002 | CRITICAL | Auth Bypass via Public Whitelist | A01/A07 | S/I | auth.py:500-506 |
| CRITICAL-003 | CRITICAL | Dev Auth Bypass Production Risk | A07 | S/E | auth.py |
| HIGH-001 | HIGH | No Rate Limiting | A04/A05 | D | router.py (all) |
| HIGH-002 | HIGH | No File Size Limit on /analyze | A04 | D | router.py:194-220 |
| HIGH-003 | HIGH | No Virus Scan on Uploads | A08 | T | router.py:146-191 |
| HIGH-004 | HIGH | Arbitrary Dict Keys in Config | A03/A01 | T/E | config.py:40,295-301 |
| MEDIUM-001 | MEDIUM | Audit Logging is Dead Code | A09 | R | audit.py |
| MEDIUM-002 | MEDIUM | Silent Exception Swallowing | A09 | R | config.py |
| MEDIUM-003 | MEDIUM | Registry Auto-Discovery RCE Risk | A08 | T/E | registry.py:164 |
| MEDIUM-004 | MEDIUM | Redundant Auth Dependency | A01 | S | router.py:35 |
| LOW-001 | LOW | Minimal sort_by Whitelist | A03 | T | history_table.py:752 |
| LOW-002 | LOW | model_mode No Enum Validation | A03 | T | router.py:413-455 |
| LOW-003 | LOW | Deprecated datetime.utcnow() | — | — | performance_logger.py |

---

## Positive Security Controls Identified

在审计中也发现了以下值得肯定的安全实践：

| Control | Location | Description |
|---------|----------|-------------|
| Parameterized SQL Queries | history_table.py, performance_logger.py | 所有数据库操作使用 `?` 或命名参数占位符，有效防止 SQL 注入 |
| Action Whitelist | audit.py:15 | `VALID_ACTIONS` 防止任意操作注入 |
| Field Truncation | audit.py:30-33 | `old_value[:2000]` 防止存储膨胀攻击 |
| Production Auth Guard | auth.py | `sys.exit(1)` 阻止生产环境禁用认证 |
| File Extension Validation | router.py:155-158 | 上传文件类型白名单 |
| Boundary Check on PCA | factor_service.py | `n_components` 限制在有效范围内 |
| Method Pattern Validation | router.py:472-495 | `/factor-analysis` 的 `method` 参数使用正则验证 |
| Hardcoded Storage Path | history_table.py:494 | Excel 存储路径硬编码，不受用户输入影响 |

---

## Remediation Priority Roadmap

### Phase 1 — Immediate (Week 1)
1. **Fix CRITICAL-001**: 实施文件名安全化处理 + 路径断言
2. **Fix CRITICAL-002**: 从公共白名单中移除市场洞察端点
3. **Fix HIGH-004**: 添加运行时配置键白名单

### Phase 2 — Short-term (Week 2-3)
4. **Fix HIGH-001**: 部署 `slowapi` 速率限制
5. **Fix HIGH-002**: 添加 `/analyze` 文件大小限制
6. **Fix HIGH-003**: 集成 ClamAV 文件扫描
7. **Fix MEDIUM-001**: 在所有写操作端点集成审计日志

### Phase 3 — Mid-term (Month 1)
8. **Fix MEDIUM-002**: 替换静默异常处理为显式错误响应
9. **Fix MEDIUM-003**: 改为显式模型注册表
10. **Fix MEDIUM-004**: 统一认证策略并添加文档
11. **Fix LOW-001/002**: 完善参数验证

---

## Scope Limitations

- **前端代码未审计**: 前端 API 层、Store、Composables 未包含在本次审计范围内。建议后续进行前端安全审计，重点关注 XSS、敏感数据本地存储、API Key 泄露等风险。
- **依赖项漏洞扫描未执行**: 本次仅做了代码层面的依赖使用分析，未执行 `pip audit`、`safety` 等自动化依赖漏洞扫描工具。
- **动态测试未执行**: 本次审计为静态代码审查，未包含渗透测试或模糊测试。
- **基础设施安全未覆盖**: Supabase 配置、网络策略、容器安全等不在本次审计范围内。

---

*Report generated by GStack Security Officer — 2026-06-08*
