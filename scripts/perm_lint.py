#!/usr/bin/env python
"""
perm_lint.py — 权限装饰器静态扫描器

扫描 backend/src/apps/**/api/controllers.py 中所有
POST/PUT/DELETE/PATCH 端点，验证是否挂载 @require_perm / @require_perm_async。

用法：
  python scripts/perm_lint.py                # 正常扫描
  python scripts/perm_lint.py --strict       # 严格模式：发现问题立即 exit 1
  python scripts/perm_lint.py --apps iam     # 只扫指定域

豁免规则：
  - 函数注释中包含 "# perm-lint: skip"  →  跳过
  - GET 路由                              →  不强制
  - 文件名包含 _public.py / _health.py    →  跳过
"""
from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path
from typing import Iterable, List, Set, Tuple

# ── 配置 ──────────────────────────────────────────────────────────────────────

# 写方法：必须挂装饰器
WRITE_METHODS: Set[str] = {"POST", "PUT", "DELETE", "PATCH"}

# 必须挂的装饰器
REQUIRED_DECORATORS: Set[str] = {"require_perm", "require_perm_async"}

# 路径豁免
SKIP_PATH_SUBSTRINGS: Tuple[str, ...] = ("/health", "/docs", "/redoc", "/openapi.json")

# 文件名豁免
SKIP_FILE_SUFFIXES: Tuple[str, ...] = ("_public.py", "_health.py", "_test.py")

# 后端根目录
BACKEND_ROOT = Path(__file__).resolve().parent.parent / "backend" / "src" / "apps"


# ── 扫描 ──────────────────────────────────────────────────────────────────────


def find_controller_files(apps_filter: Iterable[str] | None = None) -> List[Path]:
    """扫描所有 controllers.py（可按域过滤）"""
    if not BACKEND_ROOT.exists():
        return []
    targets: List[Path] = []
    for app_dir in sorted(BACKEND_ROOT.iterdir()):
        if not app_dir.is_dir():
            continue
        if apps_filter and app_dir.name not in apps_filter:
            continue
        for ctrl in app_dir.glob("api/controllers*.py"):
            if any(ctrl.name.endswith(suf) for suf in SKIP_FILE_SUFFIXES):
                continue
            targets.append(ctrl)
    return targets


def collect_write_routes(tree: ast.AST) -> List[Tuple[ast.FunctionDef, str]]:
    """
    收集所有写路由（带 @router.<method>(...) 装饰器）。
    返回 [(func_node, method)]
    """
    routes: List[Tuple[ast.FunctionDef, str]] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for dec in node.decorator_list:
            if not isinstance(dec, ast.Call):
                continue
            func = dec.func
            if not isinstance(func, ast.Attribute):
                continue
            method = func.attr.upper()
            if method not in WRITE_METHODS:
                continue
            # 解析路径参数
            path = ""
            if dec.args and isinstance(dec.args[0], ast.Constant):
                path = str(dec.args[0].value)
            if any(skip in path for skip in SKIP_PATH_SUBSTRINGS):
                continue
            # 检查函数注释豁免
            docstring = ast.get_docstring(node) or ""
            if "perm-lint: skip" in docstring:
                continue
            routes.append((node, method))
    return routes


def has_required_decorator(func: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """检查函数是否挂载 @require_perm / @require_perm_async"""
    for dec in func.decorator_list:
        target = dec.func if isinstance(dec, ast.Call) else dec
        if isinstance(target, ast.Name) and target.id in REQUIRED_DECORATORS:
            return True
        if isinstance(target, ast.Attribute) and target.attr in REQUIRED_DECORATORS:
            return True
    return False


def lint_file(path: Path) -> List[str]:
    """扫描单个文件，返回问题列表"""
    issues: List[str] = []
    try:
        source = path.read_text(encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        return [f"{path}: 读取失败：{exc}"]

    try:
        tree = ast.parse(source, filename=str(path))
    except SyntaxError as exc:  # noqa: PERF203
        return [f"{path}: 语法错误：{exc}"]

    for func, method in collect_write_routes(tree):
        if has_required_decorator(func):
            continue
        lineno = func.lineno
        rel = path.relative_to(path.parents[3]) if len(path.parents) >= 3 else path
        issues.append(
            f"{rel}:{lineno}  {method}  {func.name}  → 缺少 @require_perm / @require_perm_async 装饰器"
        )
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description="权限装饰器静态扫描器")
    parser.add_argument("--strict", action="store_true", help="发现问题立即 exit 1")
    parser.add_argument("--apps", nargs="*", default=None, help="只扫指定域（空格分隔）")
    args = parser.parse_args()

    targets = find_controller_files(args.apps)
    if not targets:
        print(f"[perm_lint] 未找到 controllers 文件（路径：{BACKEND_ROOT}）")
        return 0 if not args.strict else 1

    print(f"[perm_lint] 扫描 {len(targets)} 个 controllers 文件（域：{args.apps or 'all'}）")

    all_issues: List[str] = []
    for path in targets:
        issues = lint_file(path)
        all_issues.extend(issues)

    if all_issues:
        print(f"\n[perm_lint] 发现 {len(all_issues)} 个问题：")
        for issue in all_issues:
            print(f"  - {issue}")
        if args.strict:
            print("\n[perm_lint] --strict 模式：exit 1")
            return 1
        return 0
    print("[perm_lint] 0 errors ✓")
    return 0


if __name__ == "__main__":
    sys.exit(main())
