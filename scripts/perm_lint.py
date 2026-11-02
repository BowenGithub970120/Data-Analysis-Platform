#!/usr/bin/env python
"""
perm_lint.py — 权限装饰器静态扫描器

扫描 backend/src/apps/**/api/ 下所有模块中的 POST/PUT/DELETE/PATCH 端点，
验证是否挂载 @require_perm / @require_perm_async。

用法：
  python scripts/perm_lint.py                # 正常扫描
  python scripts/perm_lint.py --strict       # 严格模式：发现**新增**违规立即 exit 1
  python scripts/perm_lint.py --apps iam     # 只扫指定域
  python scripts/perm_lint.py --write-baseline  # 冻结当前存量违规为基线（逃生口）

扫描范围为什么扩大（2026-11-02）
--------------------------------
此前只扫 ``api/controllers*.py`` 这一个**文件名模式** —— 于是 ``*_router.py``
里的写端点完全不在检查范围内：策略域 ``strategy_router.py`` 的 8 个写端点
（创建/更新/删除/推进/存版本/回滚/删版本/比版本）长期「裸奔」，CI 也拦不住。
机制性漏洞不能靠逐个补装饰器来填，必须先让扫描覆盖到这些文件。

存量豁免（baseline）
--------------------
扩大扫描范围会一次性暴露 175 个历史写端点没有装饰器。**不**在本次把全仓
存量补齐（那是另一个量级的工程，且涉及每个域的授权语义），而是：

  · 把当前存量冻结成基线（``scripts/perm_lint_baseline.json``）；
  · 基线内的条目只报告、不阻断；
  · **新增**违规（基线里没有的）一律 exit 1 —— 从此新增写端点必须挂装饰器；
  · 基线里已修复的条目会被标为「可收缩」，提示收缩基线（基线只减不增）。

豁免规则：
  - 函数注释中包含 "# perm-lint: skip"  →  跳过
  - GET 路由                              →  不强制
  - 文件名包含 _public.py / _health.py    →  跳过
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from collections.abc import Iterable
from pathlib import Path

# ── 配置 ──────────────────────────────────────────────────────────────────────

# 写方法：必须挂装饰器
WRITE_METHODS: set[str] = {"POST", "PUT", "DELETE", "PATCH"}

# 必须挂的装饰器
REQUIRED_DECORATORS: set[str] = {"require_perm", "require_perm_async"}

# 路径豁免
SKIP_PATH_SUBSTRINGS: tuple[str, ...] = ("/health", "/docs", "/redoc", "/openapi.json")

# 文件名豁免
SKIP_FILE_SUFFIXES: tuple[str, ...] = ("_public.py", "_health.py", "_test.py")

# 后端根目录
BACKEND_ROOT = Path(__file__).resolve().parent.parent / "backend" / "src" / "apps"

# 存量基线文件
BASELINE_FILE = Path(__file__).resolve().parent / "perm_lint_baseline.json"


# ── 扫描 ──────────────────────────────────────────────────────────────────────


def find_api_files(apps_filter: Iterable[str] | None = None) -> list[Path]:
    """扫描所有 api/ 目录下的 Python 模块（可按域过滤）。

    ⚠️ 2026-11-02：此前只 glob ``api/controllers*.py``，``*_router.py`` 完全不在
    范围内 —— 这正是策略域写端点长期裸奔却不被 CI 拦下的机制性原因。
    """
    if not BACKEND_ROOT.exists():
        return []
    targets: list[Path] = []
    for app_dir in sorted(BACKEND_ROOT.iterdir()):
        if not app_dir.is_dir():
            continue
        if apps_filter and app_dir.name not in apps_filter:
            continue
        api_dir = app_dir / "api"
        if not api_dir.is_dir():
            continue
        for mod in sorted(api_dir.rglob("*.py")):
            if any(mod.name.endswith(suf) for suf in SKIP_FILE_SUFFIXES):
                continue
            if mod.name == "__init__.py":
                continue
            targets.append(mod)
    return targets


def collect_write_routes(tree: ast.AST) -> list[tuple[ast.FunctionDef | ast.AsyncFunctionDef, str]]:
    """
    收集所有写路由（带 @router.<method>(...) 装饰器）。
    返回 [(func_node, method)]
    """
    routes: list[tuple[ast.FunctionDef | ast.AsyncFunctionDef, str]] = []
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


def _rel_key(path: Path, func_name: str) -> str:
    """基线条目键：相对仓库根的路径::函数名。

    刻意**不含行号** —— 行号会随文件增删行漂移，函数名才是稳定标识。
    """
    try:
        rel = path.relative_to(BACKEND_ROOT.parents[2])
    except ValueError:
        rel = path
    return f"{rel.as_posix()}::{func_name}"


def lint_file(path: Path) -> list[tuple[str, str]]:
    """扫描单个文件，返回 [(基线键, 描述)] 列表"""
    issues: list[tuple[str, str]] = []
    try:
        source = path.read_text(encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        return [(_rel_key(path, "<read-error>"), f"{path}: 读取失败：{exc}")]

    try:
        tree = ast.parse(source, filename=str(path))
    except SyntaxError as exc:  # noqa: PERF203
        return [(_rel_key(path, "<syntax-error>"), f"{path}: 语法错误：{exc}")]

    for func, method in collect_write_routes(tree):
        if has_required_decorator(func):
            continue
        key = _rel_key(path, func.name)
        rel = path.relative_to(BACKEND_ROOT.parents[2]) if len(path.parents) >= 3 else path
        issues.append(
            (key, f"{rel}:{func.lineno}  {method}  {func.name}  → 缺少 @require_perm / @require_perm_async 装饰器")
        )
    return issues


# ── 基线 ──────────────────────────────────────────────────────────────────────


def load_baseline() -> set[str]:
    """读取存量基线（不存在则为空集）"""
    if not BASELINE_FILE.exists():
        return set()
    try:
        data = json.loads(BASELINE_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return set()
    return set(data.get("entries", []))


def write_baseline(entries: set[str], note: str) -> None:
    """写入存量基线。

    ⚠️ 逃生口：随手 --write-baseline 会把新写的违规也洗进基线，门禁随即失效。
    与 backend_gate 同样的纪律 —— 写入后必须在 commit 里说明理由。
    """
    payload = {
        "note": note,
        "count": len(entries),
        "entries": sorted(entries),
    }
    BASELINE_FILE.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


# ── 主流程 ────────────────────────────────────────────────────────────────────


def main() -> int:
    parser = argparse.ArgumentParser(description="权限装饰器静态扫描器")
    parser.add_argument("--strict", action="store_true", help="发现新增违规立即 exit 1")
    parser.add_argument("--apps", nargs="*", default=None, help="只扫指定域（空格分隔）")
    parser.add_argument(
        "--write-baseline",
        action="store_true",
        help="把当前存量违规冻结为基线（逃生口；基线只应随修复而收缩）",
    )
    args = parser.parse_args()

    targets = find_api_files(args.apps)
    if not targets:
        print(f"[perm_lint] 未找到 api 文件（路径：{BACKEND_ROOT}）")
        return 0 if not args.strict else 1

    all_issues: list[tuple[str, str]] = []
    for path in targets:
        all_issues.extend(lint_file(path))

    if args.write_baseline:
        keys = {k for k, _ in all_issues}
        write_baseline(
            keys,
            "存量豁免：扩大扫描范围至 api/** 后暴露的历史写端点。"
            "基线内的条目只报告不阻断；新增写端点必须挂 @require_perm*。"
            "基线应随逐批补齐而收缩，不可新增。",
        )
        print(f"[perm_lint] 已写入基线：{len(keys)} 条 → {BASELINE_FILE}")
        return 0

    baseline = load_baseline()
    legacy = [(k, d) for k, d in all_issues if k in baseline]
    fresh = [(k, d) for k, d in all_issues if k not in baseline]
    stale = sorted(k for k in baseline if k not in {k2 for k2, _ in all_issues})

    print(f"[perm_lint] 扫描 {len(targets)} 个 api 文件（域：{args.apps or 'all'}）")
    print(f"[perm_lint] 写端点缺装饰器：存量豁免 {len(legacy)} 条 / 新增违规 {len(fresh)} 条")

    if legacy:
        print(f"\n[perm_lint] 存量豁免（基线内，不阻断，共 {len(legacy)} 条）：")
        for _key, desc in legacy:
            print(f"  · {desc}")

    if stale:
        print(f"\n[perm_lint] 基线中已修复、可收缩的条目（{len(stale)} 条）：")
        for key in stale:
            print(f"  · {key}")

    if fresh:
        print(f"\n[perm_lint] 新增违规（{len(fresh)} 条）：")
        for _key, desc in fresh:
            print(f"  - {desc}")
        if args.strict:
            print("\n[perm_lint] --strict 模式：exit 1")
            return 1
        return 0

    print("\n[perm_lint] 0 新增违规 ✓")
    return 0


if __name__ == "__main__":
    sys.exit(main())
