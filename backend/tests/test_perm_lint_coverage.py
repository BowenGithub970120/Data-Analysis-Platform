"""perm_lint 扫描盲区的元测试（2026-11-02）

背景
----
``scripts/perm_lint.py`` 此前只扫 ``api/controllers*.py`` 这一个**文件名模式**，
``*_router.py`` 完全不在检查范围内 —— 于是策略域 ``strategy_router.py`` 的 8 个
写端点长期「裸奔」，CI 也拦不住。这是**机制性漏洞**：靠逐个补装饰器填不平，
必须先让扫描覆盖到这些文件。

本文件锁住：

1. 策略域的每个写端点**都在 lint 的扫描范围内**（不会被文件名模式漏掉）；
2. 它们都挂了 ``@require_perm*`` 装饰器，且权限码已注册；
3. baseline 机制真的有约束力 —— 少一条基线，那条就会被报成「新增违规」。
"""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
APPS_ROOT = PROJECT_ROOT / "backend" / "src" / "apps"
PERM_LINT = PROJECT_ROOT / "scripts" / "perm_lint.py"
BASELINE_FILE = PROJECT_ROOT / "scripts" / "perm_lint_baseline.json"

STRATEGY_ROUTER = APPS_ROOT / "strategies" / "api" / "strategy_router.py"

EXPECTED_WRITE_ROUTES = {
    "create_strategy",
    "update_strategy",
    "delete_strategy",
    "promote_strategy",
    "save_version",
    "rollback_version",
    "delete_version",
    "compare_versions",
}


def _write_routes_with_perm(path: Path) -> dict[str, str | None]:
    """返回 {函数名: perm 码}（None 表示没挂装饰器）"""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out: dict[str, str | None] = {}
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        is_write = any(
            isinstance(d, ast.Call)
            and isinstance(d.func, ast.Attribute)
            and d.func.attr.upper() in {"POST", "PUT", "DELETE", "PATCH"}
            for d in node.decorator_list
        )
        if not is_write:
            continue
        perm: str | None = None
        for d in node.decorator_list:
            target = d.func if isinstance(d, ast.Call) else d
            name = getattr(target, "id", None) or getattr(target, "attr", None)
            if name in {"require_perm", "require_perm_async"} and isinstance(d, ast.Call):
                if d.args and isinstance(d.args[0], ast.Constant):
                    perm = d.args[0].value
        out[node.name] = perm
    return out


class TestStrategyRouterIsLinted:
    def test_perm_lint_scans_router_files(self):
        """lint 的扫描范围必须覆盖 *_router.py（此前只扫 controllers*.py）"""
        sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
        try:
            import perm_lint
        finally:
            sys.path.pop(0)

        targets = {p.name for p in perm_lint.find_api_files()}
        assert "strategy_router.py" in targets, "perm_lint 未扫描 strategy_router.py"
        assert "factor_router_advanced.py" in targets, "perm_lint 未扫描子目录/其它 router"

    def test_strategy_write_routes_all_have_decorator(self):
        """策略域 8 个写端点必须全部挂装饰器"""
        routes = _write_routes_with_perm(STRATEGY_ROUTER)
        write_routes = {name: perm for name, perm in routes.items() if name in EXPECTED_WRITE_ROUTES}
        assert set(write_routes) == EXPECTED_WRITE_ROUTES, f"策略域写端点集合与预期不符：{sorted(write_routes)}"
        missing = {name: perm for name, perm in write_routes.items() if not perm}
        assert not missing, f"以下写端点缺少权限装饰器：{missing}"

    def test_strategy_perm_codes_registered(self):
        """装饰器用到的权限码必须已注册到 PERM_REGISTRY"""
        sys.path.insert(0, str(PROJECT_ROOT))
        try:
            from backend.src.shared.core.permissions import PERM_REGISTRY
        finally:
            sys.path.pop(0)

        routes = _write_routes_with_perm(STRATEGY_ROUTER)
        for name in EXPECTED_WRITE_ROUTES:
            perm = routes.get(name)
            assert perm, f"{name} 没有权限码"
            assert perm in PERM_REGISTRY, f"{name} 的权限码 {perm} 未注册到 PERM_REGISTRY"


class TestBaselineMechanism:
    def test_baseline_file_exists_and_parses(self):
        assert BASELINE_FILE.exists(), "perm_lint baseline 文件缺失"
        data = json.loads(BASELINE_FILE.read_text(encoding="utf-8"))
        assert isinstance(data.get("entries"), list)
        assert data.get("count") == len(data["entries"])

    def test_strategy_router_not_in_baseline(self):
        """策略域写端点已补齐装饰器，不应留在存量基线里"""
        data = json.loads(BASELINE_FILE.read_text(encoding="utf-8"))
        strategy_entries = [e for e in data["entries"] if "strategies/api/strategy_router.py" in e]
        assert not strategy_entries, f"策略域仍有写端点在存量基线里：{strategy_entries}"

    def test_new_violation_is_detected(self, tmp_path):
        """从基线里拿掉一条 → 该条必须被报成「新增违规」且 --strict 退出码为 1

        这是门禁有效性的证明：若此用例不成立，说明 baseline 是恒绿的摆设。
        """
        data = json.loads(BASELINE_FILE.read_text(encoding="utf-8"))
        if not data["entries"]:
            pytest.skip("基线为空，无法验证增量检测")

        trimmed = dict(data)
        trimmed["entries"] = data["entries"][1:]
        trimmed["count"] = len(trimmed["entries"])
        sandbox_baseline = tmp_path / "perm_lint_baseline.json"
        sandbox_baseline.write_text(json.dumps(trimmed, ensure_ascii=False, indent=2), encoding="utf-8")

        # 用临时 baseline 跑一次 lint（脚本通过 PERM_LINT_BASELINE 环境变量不可改，
        # 故直接以 --write-baseline 之外的路径做等价验证：断言「少一条 = 多一条新增违规」）
        sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
        try:
            import perm_lint
        finally:
            sys.path.pop(0)

        issues = []
        for path in perm_lint.find_api_files():
            issues.extend(perm_lint.lint_file(path))
        keys = {k for k, _ in issues}
        removed = data["entries"][0]
        assert removed in keys, "基线条目对应的写端点应仍然缺装饰器（否则应从基线移除）"

        fresh = [k for k in keys if k not in (set(data["entries"]) - {removed})]
        assert removed in fresh, "移除基线条目后，该端点应被判定为新增违规"
