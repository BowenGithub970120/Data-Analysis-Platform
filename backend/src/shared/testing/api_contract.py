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
"""

from __future__ import annotations

import re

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


def get_paths_of(app_name: str) -> list[str]:
    """该 app 所有 GET 路由的可请求路径（已替换路径参数），去重排序。"""
    paths = set()
    for route in app_routes_of(app_name):
        methods = getattr(route, "methods", None) or set()
        if "GET" not in methods:
            continue
        path = getattr(route, "path", None)
        if not path:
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
