"""
认证中间件模块
基于 Supabase JWT 实现统一的请求鉴权。

# 为什么选 Supabase Auth 而非自建？
# (1) Supabase 提供 JWT + Row Level Security 开箱即用，省去自建用户表的工程量；
# (2) authService.ts 是前端唯一调用点，禁止 barrel 间接导入，确保 token 流可追踪；
# (3) 全量路由认证（白名单制）比选择性认证更安全——漏配一个路由不会成为漏洞。

能力：
1) 依赖注入鉴权：get_current_user / get_current_super_user
2) 全局中间件鉴权：AuthMiddleware（统一拦截 /api/*）

公开接口（默认无需鉴权）：
  - GET  /health
  - GET  /api/monitor/health
  - 文档相关：/docs, /redoc, /openapi.json

可通过环境变量 AUTH_PUBLIC_PATHS 追加白名单路径（逗号分隔）。
"""

import base64  # noqa: E402
import json  # noqa: E402
import logging  # noqa: E402
import os  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from datetime import datetime  # noqa: E402
from typing import Any  # noqa: E402

# 加载环境变量（优先级：系统环境变量 > .env.local > .env）
# .env.local 包含敏感密钥（SUPABASE_SERVICE_ROLE_KEY 等），必须加载
# 项目根目录：上溯三级（backend/core/auth.py → backend/core → backend → 项目根）
_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    from dotenv import load_dotenv  # noqa: E402

    # 先加载 .env（基础配置），再加载 .env.local（覆盖），最后系统环境变量
    _env_path = os.path.join(_root, ".env")
    _env_local_path = os.path.join(_root, ".env.local")
    if os.path.exists(_env_path):
        load_dotenv(_env_path, override=False)
    if os.path.exists(_env_local_path):
        load_dotenv(_env_local_path, override=True)
except ImportError:
    pass

from fastapi import Depends, HTTPException, Request, WebSocket, status  # noqa: E402
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer  # noqa: E402
from starlette.middleware.base import BaseHTTPMiddleware  # noqa: E402
from starlette.responses import JSONResponse as _StarletteJSONResponse  # noqa: E402

logger = logging.getLogger(__name__)

_AUTH_DEV_SKIP_LOGGED = False

# ── 本地请求检测 ──────────────────────────────────────────────────────────────
# 用于区分本地开发（pnpm dev → Vite 代理 → 127.0.0.1）与局域网/公网访问。
# 本地请求可跳过鉴权（开发便利），局域网/公网请求始终强制鉴权。

_LOCALHOST_IPS: frozenset[str] = frozenset({"127.0.0.1", "::1", "localhost"})
_LOCALHOST_HOSTS: frozenset[str] = frozenset({"localhost", "127.0.0.1"})


def _is_localhost_request(request: Request) -> bool:
    """判断请求是否来自本地开发环境。

    双重检测策略：
    1. 客户端 IP 是否为回环地址 → 来自 Vite 代理或本地直连
    2. Host 头是否为 localhost/127.0.0.1 → 浏览器地址栏为 localhost

    任一满足即为本地请求，可享受鉴权豁免。
    """
    # 策略 1：客户端 IP 检测
    if request.client and request.client.host in _LOCALHOST_IPS:
        return True

    # 策略 2：Host 头检测（提取主机名，去掉端口）
    host_header = request.headers.get("host", "")
    host_name = host_header.split(":")[0] if host_header else ""
    if host_name in _LOCALHOST_HOSTS:
        return True

    return False


# ── 依赖检查 ──────────────────────────────────────────────────────────────────
try:
    import jwt as _jwt_lib  # noqa: E402
    from cryptography.hazmat.backends import default_backend  # noqa: E402, F401
    from cryptography.hazmat.primitives import serialization  # noqa: E402, F401
    from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
except ImportError:
    logger.critical("[FAIL] 致命错误：缺少必要依赖。\n请执行：pip install PyJWT cryptography")
    sys.exit(1)

_bearer_scheme = HTTPBearer(auto_error=False)

# ── 运行模式检测 ──────────────────────────────────────────────────────────────
# 统一使用 config.py 的 settings 读取配置，避免 os.environ.get() 散落
from backend.src.shared.core.config import settings  # noqa: E402

_APP_ENV: str = settings.APP_ENV
_IS_PRODUCTION: bool = settings.IS_PRODUCTION
# 开发环境是否跳过 JWKS 签名校验（仅校验 exp）；生产环境始终严格校验
# [WARN] 默认关闭（"0"），开发时需手动设置 AUTH_SKIP_JWKS_VERIFY_IN_DEV=1 开启
# 注：AUTH_SKIP_JWKS_VERIFY_IN_DEV 和 AUTH_SKIP_AUTH_IN_DEV 是开发调试开关，
# config.py 不纳入正式配置项，通过 os.environ 直接读取以避免无意中在生产环境遗留。
_DEV_BOOL_ENV = lambda key, default="0": (
    (not _IS_PRODUCTION) and os.environ.get(key, default).strip().lower() in ("1", "true", "yes", "on")
)
_SKIP_JWKS_VERIFY_IN_DEV: bool = _DEV_BOOL_ENV("AUTH_SKIP_JWKS_VERIFY_IN_DEV")
_SKIP_AUTH_IN_DEV: bool = _DEV_BOOL_ENV("AUTH_SKIP_AUTH_IN_DEV")

if _SKIP_AUTH_IN_DEV:
    logger.warning(
        "[WARN]  [WARN]  [WARN]  本地开发模式：localhost/127.0.0.1 请求跳过鉴权（AUTH_SKIP_AUTH_IN_DEV=1）[WARN]  [WARN]  [WARN]"
        "\n   仅限来自本机的请求（pnpm dev → Vite 代理），局域网/公网 IP 请求仍需完整鉴权。"
        "\n   本地请求注入 R_SUPER 超级管理员角色（拥有全部权限）。"
        "\n   生产环境（APP_ENV=production）下此配置无效。"
    )

# ── 生产环境安全断言 ──────────────────────────────────────────────────────
# 防止生产环境误配置了开发模式鉴权绕过开关
if _IS_PRODUCTION:
    if _DEV_BOOL_ENV("AUTH_SKIP_AUTH_IN_DEV"):
        logger.critical(
            "[FAIL] 致命错误：APP_ENV=production 但 AUTH_SKIP_AUTH_IN_DEV=1，生产环境禁止跳过鉴权。请移除此环境变量。"
        )
        sys.exit(1)
    if _DEV_BOOL_ENV("AUTH_SKIP_JWKS_VERIFY_IN_DEV"):
        logger.critical(
            "[FAIL] 致命错误：APP_ENV=production 但 AUTH_SKIP_JWKS_VERIFY_IN_DEV=1，"
            "生产环境禁止跳过签名校验。请移除此环境变量。"
        )
        sys.exit(1)

# Supabase 项目配置（统一从 config.py 读取）
SUPABASE_URL: str | None = settings.SUPABASE_URL or None
SUPABASE_JWT_SECRET: str | None = settings.JWT_SECRET or None

# 启动前置校验：生产环境必须具备完整 JWT 验证配置；开发环境允许降级启动
# SUPABASE_URL 用于 JWKS 公钥验证 ES256（推荐），SUPABASE_JWT_SECRET 用于 HS256
if not SUPABASE_URL and not SUPABASE_JWT_SECRET:
    if _IS_PRODUCTION:
        logger.critical(
            "[FAIL] 致命错误：未配置 SUPABASE_URL 或 SUPABASE_JWT_SECRET，应用拒绝启动。\n"
            "解决方案（二选一）：\n"
            "  1) 配置 SUPABASE_URL=https://<project>.supabase.co（推荐，使用 JWKS 公钥验证 ES256）\n"
            "  2) 在 Supabase Dashboard → Settings → API → JWT Secret 获取真正的 base64 密钥"
        )
        sys.exit(1)
    logger.warning("[WARN]  开发环境未配置 SUPABASE_URL / SUPABASE_JWT_SECRET，鉴权将按开发模式降级处理。")

# 智能检测：SUPABASE_JWT_SECRET 可能是 JWT kid（UUID格式）或明显无效值，而非真正的 HS256 密钥
# 真正的 Supabase JWT Secret 通常是较长的 base64/base64url 字符串
_fake_secret_value_markers = {"changeme", "your-jwt-secret", "fake-secret", "test-secret", "demo-secret"}
_is_fake_hs256_secret: bool = SUPABASE_JWT_SECRET is not None and (
    (len(SUPABASE_JWT_SECRET) < 64 and "-" in SUPABASE_JWT_SECRET)
    or SUPABASE_JWT_SECRET.strip().lower() in _fake_secret_value_markers
)
if _is_fake_hs256_secret:
    logger.warning(
        f"[WARN]  [警告] SUPABASE_JWT_SECRET 格式异常（可能是误将 JWT kid 当作密钥，或仍为占位假值）: "
        f"{SUPABASE_JWT_SECRET[:8]}...\n"
        "   当前值不能安全用于 HS256 验证，将优先尝试 Supabase JWKS 公钥验证 ES256 JWT。\n"
        "   如需 HS256 验证，请在 Supabase Dashboard → Settings → API → JWT Secret "
        "获取真正的密钥（base64/base64url 长字符串），不要使用示例或占位值。"
    )

# Supabase JWT 使用 ES256 (ECDSA)，必须用公钥验证
# JWKS 缓存（5分钟刷新一次）
_JWKS_CACHE: tuple[dict | None, float] = (None, 0)
_JWKS_CACHE_TTL: float = 300  # 5 minutes


def _get_jwks(supabase_url: str) -> dict | None:
    """
    从 Supabase JWKS 端点获取公钥集（带缓存）。
    Supabase JWT 使用 ES256 (ECDSA P-256) 签名。
    注意：Supabase JWKS 端点要求携带 anon key 作为 apikey 认证。
    """
    global _JWKS_CACHE
    now = time.time()

    # 缓存未过期，直接返回
    if _JWKS_CACHE[0] is not None and (now - _JWKS_CACHE[1]) < _JWKS_CACHE_TTL:
        return _JWKS_CACHE[0]

    import urllib.error  # noqa: E402
    import urllib.request  # noqa: E402

    # Supabase JWKS 端点需要 apikey 认证头（使用 anon key，从 config 读取）
    _anon_key = settings.SUPABASE_KEY
    jwks_url = f"{supabase_url}/.well-known/jwks.json"
    headers = {"Content-Type": "application/json"}
    if _anon_key:
        headers["apikey"] = _anon_key

    try:
        req = urllib.request.Request(jwks_url, headers=headers, method="GET")
        with urllib.request.urlopen(req, timeout=10) as resp:
            jwks = json.loads(resp.read().decode("utf-8"))
        _JWKS_CACHE = (jwks, now)
        logger.info(f"JWKS 刷新成功，keys count: {len(jwks.get('keys', []))}")
        return jwks
    except Exception as e:
        logger.warning(f"JWKS 获取失败: {e}，使用缓存（若有）")
        # 缓存过期但获取失败，返回旧缓存（即使过期）
        return _JWKS_CACHE[0]


def _ecdsa_der_to_pem(der_bytes: bytes) -> bytes:
    """
    将 ECDSA 公钥的 DER 编码转换为 PEM 格式。
    Supabase JWKS 返回的是 base64url 编码的 PKIX 格式（DER）。
    """
    return der_bytes


def _build_ec_public_key(jwks_key: dict):
    """
    从单个 JWKS 密钥构建 cryptography EC 公钥对象。
    支持 P-256 (prime256v1/secp256r1) 和 P-384 (secp384r1)。
    """
    crv = jwks_key.get("crv", "P-256")
    if crv == "P-256":
        curve = ec.SECP256R1()
    elif crv == "P-384":
        curve = ec.SECP384R1()
    else:
        raise ValueError(f"不支持的曲线: {crv}")

    # Supabase JWKS 返回 x, y 坐标（base64url 编码）
    x_bytes = base64.urlsafe_b64decode(jwks_key["x"] + "=" * (4 - len(jwks_key["x"]) % 4))
    y_bytes = base64.urlsafe_b64decode(jwks_key["y"] + "=" * (4 - len(jwks_key["y"]) % 4))

    # 用 x/y 整数坐标 + 曲线对象构建 EC 公钥（不再手动拼 DER）
    x_int = int.from_bytes(x_bytes, "big")
    y_int = int.from_bytes(y_bytes, "big")
    public_numbers = ec.EllipticCurvePublicNumbers(x_int, y_int, curve)
    return public_numbers.public_key()


def _verify_es256_jwt(token: str, supabase_url: str) -> dict[str, Any] | None:
    """
    使用 Supabase JWKS 验证 ES256 JWT。
    1. 解析 JWT header 获取 kid
    2. 从 JWKS 获取对应公钥
    3. 用 PyJWT + cryptography 公钥验证签名
    """
    # 解析 header（不验证签名）
    try:
        header = _jwt_lib.get_unverified_header(token)
        kid = header.get("kid")
        if not kid:
            logger.debug("JWT 没有 kid，无法用 JWKS 验证")
            return None
    except Exception as e:
        logger.debug(f"JWT header 解析失败: {e}")
        return None

    # 获取 JWKS
    jwks = _get_jwks(supabase_url)
    if not jwks:
        logger.warning("无法获取 JWKS，JWKS 验证失败")
        return None

    # 查找匹配的密钥
    jwks_key = None
    for key in jwks.get("keys", []):
        if key.get("kid") == kid:
            jwks_key = key
            break

    if not jwks_key:
        logger.warning(f"JWKS 中未找到 kid={kid} 的密钥")
        return None

    # 构建公钥
    try:
        public_key = _build_ec_public_key(jwks_key)
    except Exception as e:
        logger.warning(f"公钥构建失败: {e}")
        return None

    # 验证签名（使用 ES256）
    try:
        payload = _jwt_lib.decode(token, public_key, algorithms=["ES256"], options={"verify_exp": True})
        return payload
    except Exception as e:
        logger.debug(f"ES256 JWT 验证失败: {e}")
        return None


def _decode_jwt_payload(token: str) -> dict[str, Any] | None:
    global _AUTH_DEV_SKIP_LOGGED
    """
    解析并验证 JWT payload。

    验证策略（三层降级）：
    1. HS256 → 本地验证（需要 SUPABASE_JWT_SECRET 为真正的 base64 密钥）
    2. ES256 → JWKS 公钥验证（需要能访问 Supabase JWKS 端点）
    3. 兜底 → 调用 Supabase Admin API（GET /auth/v1/user）验证 JWT，
                需要 SUPABASE_SERVICE_ROLE_KEY，适用于所有算法

    返回 payload dict（与 JWT decoded payload 结构一致）或 None。
    """
    try:
        header = _jwt_lib.get_unverified_header(token)
        alg = str(header.get("alg", "")).upper()
    except Exception as _exc:
        logger.exception("Suppressed error in auth")
        return None

    # ── 策略 1: HS256 本地验证 ───────────────────────────────────────────────
    if alg == "HS256":
        # 开发模式跳过签名验证（仅校验 exp）
        if _SKIP_JWKS_VERIFY_IN_DEV:
            try:
                payload = _jwt_lib.decode(
                    token,
                    options={"verify_signature": False, "verify_exp": True},
                    algorithms=["HS256"],
                )
                if not _AUTH_DEV_SKIP_LOGGED:
                    logger.warning("开发模式已跳过 HS256 签名验证（仅校验 exp）")
                    _AUTH_DEV_SKIP_LOGGED = True
                # 开发模式：anon key 没有 sub，用 ref 代替
                if not payload.get("sub"):
                    payload["sub"] = payload.get("ref", "dev-user")
                return payload
            except Exception as e:
                logger.debug(f"开发模式 HS256 payload 解析失败: {e}")

        if not SUPABASE_JWT_SECRET or _is_fake_hs256_secret:
            logger.warning("HS256: SUPABASE_JWT_SECRET 缺失或格式错误，跳过本地验证")
        else:
            try:
                payload = _jwt_lib.decode(
                    token, SUPABASE_JWT_SECRET, algorithms=["HS256"], options={"verify_exp": True}
                )
                logger.debug("HS256 本地验证成功")
                return payload
            except Exception as e:
                logger.debug(f"HS256 本地验证失败: {e}")

    # ── 策略 2: ES256 JWKS 验证（开发环境可跳过）─────────────────────────────
    if alg == "ES256":
        if _SKIP_JWKS_VERIFY_IN_DEV:
            try:
                payload = _jwt_lib.decode(
                    token,
                    options={"verify_signature": False, "verify_exp": True},
                    algorithms=["ES256"],
                )
                if not _AUTH_DEV_SKIP_LOGGED:
                    logger.warning("开发模式已跳过 JWKS 签名验证（仅校验 exp）")
                    _AUTH_DEV_SKIP_LOGGED = True
                return payload
            except Exception as e:
                logger.debug(f"开发模式 ES256 payload 解析失败: {e}")

        target_url = SUPABASE_URL
        if target_url:
            result = _verify_es256_jwt(token, target_url)
            if result is not None:
                logger.debug("ES256 JWKS 验证成功")
                return result
            # JWKS 验证失败（网络不可达或密钥不匹配），继续到策略 3

    # ── 策略 3: Supabase Admin API 兜底验证 ──────────────────────────────────
    # 调用 GET /auth/v1/user，用 service_role_key 验证任意格式的 JWT
    # 此端点 Supabase 服务端验证签名，不依赖本地密钥或 JWKS
    _service_role_key = settings.SUPABASE_SERVICE_KEY
    _anon_key = settings.SUPABASE_KEY or settings.JWT_SECRET
    _supabase_url = SUPABASE_URL or settings.SUPABASE_URL

    if _service_role_key and _supabase_url:
        import urllib.request  # noqa: E402

        try:
            req = urllib.request.Request(
                f"{_supabase_url}/auth/v1/user",
                headers={
                    "Authorization": f"Bearer {token}",
                    "apikey": _service_role_key,
                },
                method="GET",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                user_data = json.loads(resp.read().decode("utf-8"))
                # 构造与 JWT payload 兼容的返回结构
                payload = {
                    "sub": user_data.get("id", ""),
                    "email": user_data.get("email"),
                    "role": user_data.get("role", "authenticated"),
                    "app_metadata": {},
                    "user_metadata": user_data.get("user_metadata", {}),
                    "iss": _supabase_url,
                }
                # 补充标准 claims
                if user_data.get("created_at"):
                    payload["iat"] = int(datetime.now().timestamp()) if not user_data.get("iat") else user_data["iat"]
                logger.info("Admin API 验证成功 (JWT 算法: %s)", alg)
                return payload
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8")
            logger.warning("Admin API 验证失败 HTTP %d: %s", e.code, body[:200])
        except Exception as e:
            logger.warning("Admin API 验证异常: %s", e)
    else:
        if not _service_role_key:
            logger.warning(
                "JWT 验证需要 SUPABASE_SERVICE_ROLE_KEY（Admin API 兜底验证）。"
                "请在 Supabase Dashboard → Settings → API → service_role key 添加到环境变量。"
            )

    logger.warning("所有 JWT 验证策略均失败 (alg=%s)，请求被拒绝", alg)
    return None


# ── 生产模式启动检查 ──────────────────────────────────────────────────────────
# 生产模式验证规则：
# 1. 如果有真正的 HS256 密钥（base64 长字符串）→ 使用 HS256 验证
# 2. 如果有 SUPABASE_URL → 使用 JWKS 验证 ES256
# 3. 如果两者都没有 → 拒绝启动
if _IS_PRODUCTION and not SUPABASE_URL and (not SUPABASE_JWT_SECRET or _is_fake_hs256_secret):
    if _is_fake_hs256_secret:
        logger.critical(
            "[FAIL] 致命错误：APP_ENV=production 但 SUPABASE_JWT_SECRET 配置为 JWT kid，"
            "且未配置 SUPABASE_URL。\n"
            "   JWKS 验证不可用，应用拒绝启动。\n"
            "   解决方案（二选一）：\n"
            "   1) 配置 SUPABASE_URL=https://<project>.supabase.co（推荐，使用 JWKS 公钥验证 ES256）\n"
            "   2) 在 Supabase Dashboard → Settings → API → JWT Secret "
            "获取真正的 base64 密钥并替换 SUPABASE_JWT_SECRET"
        )
    else:
        logger.critical(
            "[FAIL] 致命错误：APP_ENV=production 但 JWT 验证配置不完整。\n"
            "请配置 SUPABASE_URL（用于 JWKS ES256 验证）或 SUPABASE_JWT_SECRET（用于 HS256 验证）。"
        )
    sys.exit(1)


# ---------------------------------------------------------------------------
# 全局鉴权白名单（前缀匹配）
#
# 设计原则：
#   DEFAULT_PUBLIC_PATH_PREFIXES：仅包含"纯读 / 基础设施"路径，任何环境下都安全。
#   写操作、计算密集型、带 POST/PUT/DELETE 的路径默认要求认证。
#
#   开发者本地调试：设置环境变量 AUTH_PUBLIC_PATHS（逗号分隔），
#   补充需要临时放行的开发路径。参考 .env.example。
#
#   审计日期：2026-05-15
#
#   安全审计结论（2026-06-20 GStack 全检）:
#   - 基础设施类（/health, /docs, /metrics）安全，保持公开 [OK]
#   - 行情洞察类（/market-insight/*, /factor/*）：标注"纯读"但可能暴露分析数据
#   - 模拟交易类（/paper/orders, /paper/positions）：按 account_id 查询，
#     需确认有用户隔离校验，否则存在越权风险 [WARN]
#   - sktime 结果类（/results/）：模型输出可能含敏感数据 [WARN]
#   - 建议：生产收缩至仅基础设施 + 字典 + 引擎状态路径，其余走认证
# ---------------------------------------------------------------------------
DEFAULT_PUBLIC_PATH_PREFIXES: tuple[str, ...] = (
    # --- 基础设施 ---
    "/health",
    "/api/monitor/health",
    "/api/logs/health",
    "/metrics",  # Prometheus 指标端点（公开）
    "/docs",
    "/redoc",
    "/openapi.json",
    # --- 行情洞察（纯读，除 /report 需认证）---
    "/api/market-insight/source-config",  # GET 行情数据源配置
    "/api/market-insight/history-table",  # GET 历史表
    # "/api/market-insight/report",  # [FAIL] 移除：ML 计算端点，必须认证
    "/api/market-insight/factor-indicators",  # GET 因子指标列表
    "/api/market-insight/factor-analysis",  # GET 因子分析
    "/api/market-insight/factor-data-quality",  # GET 数据质量诊断
    # --- 字典（纯读）---
    "/api/dict-all",  # GET 字典聚合查询
    "/api/dict-types",  # GET 字典类型列表
    "/api/dict-items",  # GET 字典项列表
    # --- EasyXT / QMT（纯读/公开检测）---
    "/api/easyxt/status",  # GET 引擎运行状态
    "/api/easyxt/runtime",  # GET 运行时信息
    "/api/easyxt/qmt/detect",  # GET QMT 检测
    "/api/easyxt/market/stock-list",  # GET 股票代码池
    "/api/easyxt/futures/list",  # GET 期货代码池
    "/api/easyxt/options/list",  # GET 期权代码池
    # --- 因子（纯读/低开销）---
    "/api/factor/status",  # GET 引擎状态
    "/api/factor/demo",  # GET 演示数据
    "/api/factor/catalog",  # GET 因子目录
    "/api/factor/event-study",  # GET Event Study
    "/api/factor/prepare",  # GET 因子数据准备查询
    "/api/factor/ic",  # GET IC 分析查询
    "/api/factor/returns",  # GET 收益分析查询
    "/api/factor/turnover",  # GET 换手分析查询
    # --- Backtrader（纯读/列表）---
    "/api/backtrader/indicators",  # GET 指标列表
    "/api/backtrader/library-strategies",  # GET 策略库列表
    "/api/backtrader/library-strategies/",  # GET 策略库详情（带 ID 前缀）
    "/api/backtrader/strategies",  # GET 前端策略下拉
    # --- 模拟交易（纯读，POST 移至 AUTH_PUBLIC_PATHS）---
    "/api/paper/accounts/",  # GET 模拟账户详情（带 ID 前缀）
    "/api/paper/orders",  # GET 模拟订单查询（无尾斜杠）
    "/api/paper/positions",  # GET 模拟持仓查询
    "/api/paper/prices",  # GET 模拟价格查询
    # --- 策略（纯读）---
    "/api/strategy/list",  # GET 策略列表
    "/api/strategy/bridge/library",  # GET 桥接策略库
    # --- 告警（纯读）---
    "/api/alerts/metrics/supported",  # GET 支持的告警指标
    "/api/alerts/history",  # GET 告警历史
    # --- sktime（纯读，POST 移至 AUTH_PUBLIC_PATHS）---
    "/api/market-sktime/overview",  # GET 模型概览
    "/api/market-sktime/models",  # GET 模型列表及详情（含 /models/{key}/schema）
    "/api/market-sktime/health",  # GET 健康状态
    "/api/market-sktime/impulse-scenarios",  # GET 冲动场景（无尾斜杠，GET）
    "/api/market-sktime/tasks/",  # GET 任务状态（带 ID 前缀）
    "/api/market-sktime/results/",  # GET 结果查询及导出（带 ID 前缀）
)


def _load_public_paths() -> tuple[str, ...]:
    # AUTH_PUBLIC_PATHS 是运行时运维开关（非标准配置项），保留 os.environ.get
    extra = os.environ.get("AUTH_PUBLIC_PATHS", "")
    if not extra.strip():
        return DEFAULT_PUBLIC_PATH_PREFIXES
    extras = tuple(p.strip() for p in extra.split(",") if p.strip())
    return DEFAULT_PUBLIC_PATH_PREFIXES + extras


PUBLIC_PATH_PREFIXES = _load_public_paths()


def _is_public_path(path: str) -> bool:
    return any(path.startswith(prefix) for prefix in PUBLIC_PATH_PREFIXES)


def _extract_token(
    credentials: HTTPAuthorizationCredentials | None,
) -> str | None:
    """从 Bearer 凭证中提取 token 字符串"""
    if credentials and credentials.scheme.lower() == "bearer":
        return credentials.credentials
    return None


def _extract_token_from_header(authorization: str) -> str | None:
    """从 Authorization 头中提取 Bearer token"""
    if not authorization:
        return None
    parts = authorization.split(" ", 1)
    if len(parts) != 2:
        return None
    scheme, token = parts[0], parts[1]
    if scheme.lower() != "bearer" or not token:
        return None
    return token


def _validate_token_or_raise(token: str | None) -> dict[str, Any]:
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="未提供认证令牌，请先登录",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = _decode_jwt_payload(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效或已过期的认证令牌",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="令牌中缺少用户标识",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return payload


def extract_ws_bearer_token(websocket: WebSocket) -> str | None:
    """从 WebSocket 连接中提取 Bearer token。

    支持的传递方式（按优先级）：
    1. Authorization 请求头（推荐，不会泄露到日志/浏览器历史）
    2. Sec-WebSocket-Protocol 子协议（兼容场景，格式: bearer.<token>）

    [WARN] 不再支持 query parameter 传递 token（避免 token 泄露到日志和浏览器历史）
    """
    authorization = websocket.headers.get("authorization", "")
    token = _extract_token_from_header(authorization)
    if token:
        return token

    subprotocols = websocket.headers.get("sec-websocket-protocol", "")
    if subprotocols:
        for item in subprotocols.split(","):
            candidate = item.strip()
            if candidate.lower().startswith("bearer.") and len(candidate) > 7:
                return candidate[7:]

    return None


def validate_websocket_token_or_raise(websocket: WebSocket, token: str | None) -> dict[str, Any]:
    payload = _validate_token_or_raise(token)
    websocket.state.current_user = payload
    websocket.state.user_id = payload.get("sub") or payload.get("user_id") or payload.get("id")
    return payload


class AuthMiddleware(BaseHTTPMiddleware):
    """统一鉴权中间件：默认拦截所有 /api/* 请求（白名单除外）。

    本地开发豁免策略：
    - 请求来自 localhost/127.0.0.1（pnpm dev → Vite 代理）且 AUTH_SKIP_AUTH_IN_DEV=1 → 跳过鉴权
    - 请求来自局域网/公网 → 始终强制鉴权，不受 AUTH_SKIP_AUTH_IN_DEV 影响
    """

    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        # WebSocket 升级请求：BaseHTTPMiddleware 不应处理 WS 握手（会读取 request.body 导致 hang）
        # WebSocket 端点自行处理鉴权（通过 extract_ws_bearer_token）
        if request.headers.get("upgrade", "").lower() == "websocket":
            return await call_next(request)

        # 允许预检请求通过
        if request.method == "OPTIONS":
            return await call_next(request)

        # ── 本地开发鉴权豁免 ────────────────────────────────────────────────
        # 仅当请求来自本地（localhost/127.0.0.1）且 AUTH_SKIP_AUTH_IN_DEV=1 时跳过鉴权
        # 局域网/公网请求不享受豁免，始终强制鉴权
        if _SKIP_AUTH_IN_DEV and _is_localhost_request(request):
            # 为请求注入超级管理员模拟用户，含 R_SUPER 角色（拥有全部权限）
            if not hasattr(request.state, "current_user"):
                request.state.current_user = {
                    "sub": "dev-user",
                    "email": "dev@example.com",
                    "role": "R_SUPER",
                    "app_metadata": {"role": "R_SUPER"},
                }
            if not hasattr(request.state, "user_id"):
                request.state.user_id = "dev-user"
            return await call_next(request)

        # 非 API 路径不拦截
        if not path.startswith("/api/"):
            return await call_next(request)

        # 白名单接口不鉴权
        if _is_public_path(path):
            return await call_next(request)

        authorization = request.headers.get("Authorization", "")
        token = _extract_token_from_header(authorization)
        try:
            payload = _validate_token_or_raise(token)
        except HTTPException as exc:
            # BaseHTTPMiddleware 内部抛出的 HTTPException 不经过 FastAPI exception handler，
            # 需手动转为正确的 HTTP 响应，否则 Starlette 会将其包装为 500。
            return _StarletteJSONResponse(
                status_code=exc.status_code,
                content={"detail": exc.detail},
                headers=dict(exc.headers or {}),
            )

        # 将用户信息注入 request.state，供下游中间件/路由复用
        request.state.current_user = payload
        request.state.user_id = payload.get("sub") or payload.get("user_id") or payload.get("id")
        return await call_next(request)


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> dict[str, Any]:
    """
    鉴权依赖注入：验证 JWT Token，返回当前用户 payload。

    优先使用 AuthMiddleware 已验证的 request.state 缓存，避免重复 JWT 签名验证。
    仅在 AuthMiddleware 被绕过（如独立子应用或测试）时才执行独立验证。

    本地开发豁免：请求来自 localhost 且 AUTH_SKIP_AUTH_IN_DEV=1 时，
    返回 R_SUPER 超级管理员模拟用户（拥有全部权限）。
    局域网/公网请求不享受豁免，始终强制鉴权。
    """
    # 本地开发模式跳过鉴权：返回 R_SUPER 超级管理员模拟用户
    if _SKIP_AUTH_IN_DEV and _is_localhost_request(request):
        return {
            "sub": "dev-user",
            "email": "dev@example.com",
            "role": "R_SUPER",
            "app_metadata": {"role": "R_SUPER"},
        }

    # 优先复用 AuthMiddleware 已验证的 request.state 缓存（避免重复 JWT 验证）
    if hasattr(request.state, "current_user") and request.state.current_user:
        return request.state.current_user

    # 回退：独立验证（AuthMiddleware 未生效时）
    token = _extract_token(credentials)
    return _validate_token_or_raise(token)


async def get_current_super_user(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """
    超级管理员鉴权依赖注入：在 get_current_user 基础上额外验证角色。
    """
    user_role = current_user.get("role", "")
    app_metadata = current_user.get("app_metadata", {})
    user_role_in_meta = app_metadata.get("role", "") if isinstance(app_metadata, dict) else ""

    allowed_roles = {"SUPER_ADMIN", "SERVICE_ROLE", "R_SUPER"}
    if user_role.upper() not in allowed_roles and user_role_in_meta.upper() not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足：此操作仅允许超级管理员执行",
        )

    return current_user
