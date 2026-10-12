"""API 契约冒烟 —— 跨 app 复用的测试支撑代码（L05）。

背景：14 个 app 的 ``tests/test_api.py`` 原本是一份 25 行的**同一份占位存根**：
请求 ``/api/v1/health`` 并接受 ``200/401/404``。问题在于：

  · 它校验的是**全局健康端点**，与本 app 没有任何关系；
  · 它接受 ``404``，所以**即使本 app 的路由全部消失，这个测试照样通过**。

结果是"每个 app 都有 API 层测试"这个印象是假的 —— 加数据源/加功能时，
API 层实际上没有回归网（体检报告把它列为 🟠）。

本模块提供两件事：
  1. ``app_routes_of(app_name)``：从真实 FastAPI 应用里按**endpoint 的模块归属**
     筛出属于该 app 的路由。不依赖任何手写的"app → 路径前缀"映射表
     （那种表会随重构漂移，正是本项目反复踩的坑）。
  2. ``assert_contract_smoke(client, app_name)``：对该 app 的每条 GET 路由发一次
     真实请求，断言**不出现 5xx**。401/403/404/422 都是可接受结果
     （说明路由存在、只是缺鉴权 / 资源不存在 / 参数不对）；5xx 才是真问题
     （路由存在但崩了，本次 DDL 收口要防的正是这个）。

这里只做"契约层"冒烟（路由存在 + 不崩），不替代业务行为测试。

⚠️ 已知局限（务必知道，别把它当成"handler 已经没问题"的证明）：
    测试环境下 ``AUTH_SKIP_AUTH_IN_DEV=0``（见 backend/tests/conftest.py），
    请求会在鉴权层被拦下并返回 401，**进不到 handler**。所以本冒烟实际证明的是：

      ✅ 路由已装配（路径取自应用自身挂载表，能匹配到 handler）
      ✅ 鉴权层没有把路由打崩
      ❌ 不等于 handler 内部不崩 —— 那需要各 app 的业务测试覆盖

    实测：在 pytest 里 iam 各路由返回 401（通过）；而在开发默认配置下
    （AUTH_SKIP_AUTH_IN_DEV=1 放行本地请求）请求会真的进 handler 并因
    本机无 Supabase 而报 500。这两个环境的差别正好说明上面的局限。

    若要让冒烟真正打到 handler，需要给测试环境提供 Supabase / 外部依赖的假实现
    （见 docs/NEXT.md 的后续项）。在此之前，不要因为这个冒烟全绿
    就认为 API 层"已经没问题"。

    本模块末尾另有 **handler 级契约层**（``open_contract_client`` /
    ``assert_contract_response`` / ``assert_handler_smoke``，ADR-049 决策 1）：
    复用开发模式同一条鉴权豁免路径，让请求以 dev 用户真正进入 handler，
    并锁状态码 + 响应信封键。新增 app 的契约测试应优先使用那一层。
"""

from __future__ import annotations

import re
from contextlib import asynccontextmanager

_APP_MODULE_PREFIX = "backend.src.apps."


def _app_app():
    from backend.main import app

    return app


def app_routes_of(app_name: str) -> list:
    """返回属于 ``app_name`` 的路由对象列表。

    判定依据：路由 handler 的 ``__module__`` 以 ``backend.src.apps.<app_name>`` 开头。
    这比维护"app → URL 前缀"表更稳 —— 前缀会随重构改，模块归属不会。
    """
    app = _app_app()
    prefix = f"{_APP_MODULE_PREFIX}{app_name}"
    out = []
    for route in app.routes:
        endpoint = getattr(route, "endpoint", None)
        module = getattr(endpoint, "__module__", "") or ""
        if module == prefix or module.startswith(prefix + "."):
            out.append(route)
    return out


def _path_with_probe_params(path: str) -> str:
    """把 ``/x/{id}`` 里的路径参数替换成探针值，使其可被真实请求。"""
    return re.sub(r"\{[^}]+\}", "1", path)


def get_paths_of(app_name: str, path_prefix: str = "") -> list[str]:
    """该 app 所有 GET 路由的可请求路径（已替换路径参数），去重排序。

    ``path_prefix`` 非空时只保留该前缀的路径——用于 app 内多路由面
    按 URL 空间收窄契约范围（如 crawler 的 DDD ``/api/v1/crawler/``
    与 legacy cattle_global 面分离）。
    """
    paths = set()
    for route in app_routes_of(app_name):
        methods = getattr(route, "methods", None) or set()
        if "GET" not in methods:
            continue
        path = getattr(route, "path", None)
        if not path:
            continue
        if path_prefix and not path.startswith(path_prefix):
            continue
        paths.add(_path_with_probe_params(path))
    return sorted(paths)


async def assert_contract_smoke(client, app_name: str) -> dict:
    """对该 app 的每条 GET 路由发一次真实请求，返回统计。

    失败判据（只有这一条会 FAIL）：
      · 5xx —— 路由存在但崩了（本次 DDL 收口要防的正是这个）

    可接受：200 / 401 / 403 / 404 / 422。注意：本冒烟只探测**已挂载**路由，
    因此出现的 404 只可能来自 handler 返回的「资源不存在」（空库按 id 查询的常态），
    而不是路由装配失败——装配失败表现为路由根本不在 ``app.routes`` 里，不在本探针范围。
    """
    paths = get_paths_of(app_name)
    assert paths, (
        f"{app_name} 未挂载任何 GET 路由。"
        "若该 app 确实只有 POST/PUT，请改用别的冒烟方式；"
        "否则说明路由没装配上（见 router_registry 的装配统计）。"
    )

    server_errors: list[str] = []
    not_found: list[str] = []
    results: dict[str, int] = {}

    for path in paths:
        resp = await client.get(path)
        results[path] = resp.status_code
        if resp.status_code >= 500:
            server_errors.append(f"{path} → {resp.status_code}")
        elif resp.status_code == 404:
            not_found.append(f"{path} → 404")

    problems = []
    if server_errors:
        problems.append("路由返回 5xx（路由存在但崩了）:\n    " + "\n    ".join(server_errors))
    # 注：已挂载路由的 404 仅来自 handler 的「资源不存在」（空库按 id 查询常态），
    # 不视为失败；装配失败会在路由不匹配层暴露，不在本探针范围。
    assert not problems, f"{app_name} API 契约冒烟失败：\n  - " + "\n  - ".join(problems)

    return results


# ── 契约层（ADR-049 决策 1）：打进 handler 的响应契约 ────────────────────────
#
# assert_contract_smoke 止步于鉴权层：测试环境 AUTH_SKIP_AUTH_IN_DEV=0
# （backend/tests/conftest.py 的 autouse fixture），请求 401 返回，
# handler 内部从未被执行 —— 它证明的是"路由在"，不是"handler 对"。
#
# 本层补上 handler 级契约，复用开发模式同一条豁免路径（auth.py:650/705）：
#   · open_contract_client()：patch auth 模块级 _SKIP_AUTH_IN_DEV=True，
#     并以 127.0.0.1 为 Host 发请求（_is_localhost_request 的 Host 头判定），
#     请求以 R_SUPER dev 用户真正进入 handler；退出时还原开关；
#   · assert_contract_response()：锁状态码 + 响应信封键，schema 漂移即红。
#
# ⚠️ 外部依赖仍需测试自行打桩（Supabase/第三方 HTTP 等）：本 harness 只解决
# "进不去 handler"，不解决"handler 依赖外部世界"。


@asynccontextmanager
async def open_contract_client(app=None):
    """打开一个能真正打进 handler 的契约客户端。

    绕过路径与 pnpm dev 完全一致（auth.py:650 中间件 / :705 依赖注入）：
    模块级 ``_SKIP_AUTH_IN_DEV = True`` + 请求 Host 为 127.0.0.1。
    退出时还原开关原值，不污染后续测试（conftest 的 autouse fixture
    每个测试前会把它重置为 False，这里只保证上下文期间为 True）。
    """
    from httpx import ASGITransport, AsyncClient

    from backend.src.shared.core import auth as auth_module

    target_app = app if app is not None else _app_app()
    prev = auth_module._SKIP_AUTH_IN_DEV
    auth_module._SKIP_AUTH_IN_DEV = True
    try:
        transport = ASGITransport(app=target_app)
        async with AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
            yield client
    finally:
        auth_module._SKIP_AUTH_IN_DEV = prev


def _safe_json(resp):
    try:
        return resp.json()
    except Exception:  # noqa: BLE001 - 契约断言自行组织错误信息
        return None


def assert_contract_response(
    resp,
    *,
    allowed: tuple[int, ...] = (200,),
    required_keys=(),
    app_name: str = "",
    expect_type: type | None = None,
):
    """断言单次响应符合契约，返回解析后的 JSON（解析失败返回 None）。

    契约三项（任一不满足 → AssertionError 带漂移明细）：
      1. 状态码在 ``allowed`` 内；
      2. ``expect_type`` 非空时 body 必须是该类型；
      3. body 为 dict 时必含 ``required_keys`` 全部键（缺键 = schema 漂移）。
    """
    label = f"{app_name} " if app_name else ""
    path = getattr(getattr(resp, "request", None), "url", None)
    path_s = f"（路径 {path.path}）" if path else ""
    assert resp.status_code in allowed, (
        f"{label}契约违反：期望状态码 {sorted(allowed)}，实际 {resp.status_code}{path_s}"
    )
    if resp.status_code != 200 and 200 not in allowed:
        return _safe_json(resp)
    if expect_type is None and not required_keys:
        return _safe_json(resp)

    body = _safe_json(resp)
    if expect_type is not None:
        assert isinstance(body, expect_type), (
            f"{label}契约违反：期望 body 类型 {expect_type.__name__}，实际 {type(body).__name__}{path_s}"
        )
    if isinstance(body, dict) and required_keys:
        missing = [k for k in required_keys if k not in body]
        assert not missing, (
            f"{label}契约违反：响应缺少键 {missing}（schema 漂移？）{path_s}\n实际键：{sorted(body.keys())}"
        )
    return body


async def assert_handler_smoke(
    client,
    app_name: str,
    *,
    allowed: tuple[int, ...] = (200, 404, 422),
    forbidden: tuple[int, ...] = (401, 403),
    envelope_keys: dict[str, list[str]] | None = None,
    exclude_substr: tuple[str, ...] = (),
) -> dict[str, int]:
    """对该 app 每条 GET 路由发**已过鉴权**的真实请求，返回 {path: status}。

    失败判据：
      · ``forbidden`` 内的状态码 —— 请求没打进 handler（鉴权绕过失效）；
      · 5xx —— handler 崩溃（DDL 收口/重构要防的正是这个）；
      · 200 且路径在 ``envelope_keys`` 里 —— 信封缺键（schema 漂移）。

    ``exclude_substr``：路径包含任一子串则跳过探测。用于 SSE/流式端点——
    httpx ``ASGITransport`` 全缓冲响应体，遇不结束的流会挂死测试；
    其装配正确性由路由表保证（在 ``app.routes`` 里即已挂载），
    行为由 app 自有测试覆盖。workflow 的 ``/run/{id}/progress`` 即此例。
    """
    paths = get_paths_of(app_name)
    assert paths, (
        f"{app_name}未挂载任何 GET 路由。"
        "若该 app 确实只有 POST/PUT，请改用别的冒烟方式；"
        "否则说明路由没装配上（见 router_registry 的装配统计）。"
    )
    envelope_keys = envelope_keys or {}
    results: dict[str, int] = {}
    for path in paths:
        if any(s in path for s in exclude_substr):
            continue
        resp = await client.get(path)
        results[path] = resp.status_code
        assert resp.status_code not in forbidden, (
            f"{path} → {resp.status_code}：请求未打进 handler（鉴权绕过失效？见 open_contract_client 的前提条件）"
        )
        assert resp.status_code < 500, f"{path} → {resp.status_code}：handler 崩溃"
        assert resp.status_code in allowed, f"{path} → {resp.status_code}：不在允许状态 {sorted(allowed)} 内"
        if resp.status_code == 200 and path in envelope_keys:
            assert_contract_response(
                resp,
                allowed=(200,),
                required_keys=envelope_keys[path],
                app_name=app_name,
            )
    return results
