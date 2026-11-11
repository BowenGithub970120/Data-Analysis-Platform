"""ADR-057 D3 最小止血 · 端点级写门禁契约锁（2026-11-11）。

A6 已按 ADR-052:21 归档分支把 quant_backtests 清成 0 行。本锁保证：
1. 4 个 DDD 写端点（create / run / cancel / delete）都不再落库，返回 410；
2. 2 个 GET 端点不受门禁影响（契约测试要求 GET 可达且不 401/403/5xx）；
3. 6 条路由全部保留（MIN_ROUTES=41 基线不减，不能靠删路由「实现」下线）；
4. 门禁 detail 指回生产活路径 /api/backtrader/run，避免调用方踩空。

纯 handler / 源码级断言，不连数据库、不伪造鉴权、不依赖 async 插件。
"""

from __future__ import annotations

import ast
import inspect

import pytest
from fastapi import HTTPException

from backend.src.apps.backtest.api import controllers

WRITE_HANDLERS = (
    "create_backtest",
    "run_backtest",
    "cancel_backtest",
    "delete_backtest",
)
READ_HANDLERS = ("list_backtests", "get_backtest")


def _unguarded(fn):
    """剥掉 require_perm_async / functools.wraps 外壳，拿到原 handler 源码。"""
    return inspect.getsource(getattr(fn, "__wrapped__", fn))


def _first_statement_after_docstring(src: str) -> ast.stmt | None:
    tree = ast.parse(inspect.cleandoc(src))
    fn = next((n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))), None)
    assert fn is not None
    body = list(fn.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        body = body[1:]
    return body[0] if body else None


class TestDddWriteGuard:
    def test_guard_helper_raises_410(self):
        with pytest.raises(HTTPException) as exc:
            controllers._reject_ddd_write()
        assert exc.value.status_code == 410
        assert "/api/backtrader/run" in str(exc.value.detail)
        assert "ADR-057 D3" in str(exc.value.detail)

    @pytest.mark.parametrize("name", WRITE_HANDLERS)
    def test_write_handler_invokes_guard_as_first_statement(self, name):
        fn = getattr(controllers, name)
        src = _unguarded(fn)
        assert "_reject_ddd_write()" in src, f"{name} 缺少 D3 写门禁"
        first = _first_statement_after_docstring(src)
        assert first is not None
        is_guard = (
            isinstance(first, ast.Expr)
            and isinstance(first.value, ast.Call)
            and isinstance(first.value.func, ast.Name)
            and first.value.func.id == "_reject_ddd_write"
        )
        assert is_guard, f"{name} 的门禁不在函数体首行，写操作可能先落库"

    @pytest.mark.parametrize("name", READ_HANDLERS)
    def test_read_handler_not_guarded(self, name):
        fn = getattr(controllers, name)
        assert "_reject_ddd_write()" not in _unguarded(fn), f"{name} 是读端点，不得加写门禁"

    def test_all_six_routes_preserved(self):
        paths = {(r.path, tuple(sorted(getattr(r, "methods", ()) or ()))) for r in controllers.router.routes}
        assert len(controllers.router.routes) == 6, "D3 不得删路由（MIN_ROUTES 基线会红）"
        assert any(m and "GET" in m for _, m in paths), "列表 GET 消失"
        assert any(m and "POST" in m for _, m in paths), "POST 路由被误删"
        assert any(m and "DELETE" in m for _, m in paths), "DELETE 路由被误删"

    def test_guard_is_endpoint_level_not_router_level(self):
        """回归锁：门禁绝不能挂到 router 级 dependencies（会连带挡住 2 个 GET）。"""
        deps = controllers.router.dependencies
        assert not any(getattr(d, "call", None) is controllers._reject_ddd_write for d in deps)
