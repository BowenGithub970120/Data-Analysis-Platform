#!/usr/bin/env python
"""
sync_perm_registry.py — 权限注册表同步工具

扫描 backend/src/apps/**/api/ 下所有模块中的
@require_perm / @require_perm_async 装饰器，提取 perm 码，
与 PERM_REGISTRY 比对，生成 INSERT/UPDATE 语句以同步到 Supabase iam_permissions。

⚠️ 2026-11-02：扫描范围此前只覆盖 ``api/controllers*.py`` 这一个文件名模式，
``*_router.py`` 里的 perm 码（如策略域 ``strategy_router.py`` 的 7 条）完全不会
进入同步 SQL —— 授权数据即使落地也缺这批码。现改为覆盖整个 ``api/`` 目录。

用法：
  python scripts/sync_perm_registry.py                       # 扫描 + 打印 diff
  python scripts/sync_perm_registry.py --apply               # 写入 Supabase
  python scripts/sync_perm_registry.py --write-sql PATH     # 把 SQL 写到指定文件
  python scripts/sync_perm_registry.py --apps iam trading    # 只扫指定域
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent.parent / "backend" / "src" / "apps"
# 兼容 domain 含下划线（code_generator, futures_discount, llm_settings 等）
VALID_PERM_PATTERN = re.compile(r"^[a-z][a-z0-9_-]*:[a-zA-Z][\w-]*:[a-zA-Z][\w-]*$")


def find_controllers() -> list[Path]:
    """扫描所有 api/ 目录下的模块（不限 controllers*.py 文件名模式）。"""
    if not BACKEND_ROOT.exists():
        return []
    targets: list[Path] = []
    for app_dir in sorted(BACKEND_ROOT.iterdir()):
        api_dir = app_dir / "api"
        if not api_dir.is_dir():
            continue
        for mod in sorted(api_dir.rglob("*.py")):
            if mod.name == "__init__.py" or mod.name.endswith("_test.py"):
                continue
            targets.append(mod)
    return targets


def _app_name(path: Path) -> str:
    """取所属域（apps/<domain>/... 的 <domain> 段）"""
    try:
        return path.relative_to(BACKEND_ROOT).parts[0]
    except ValueError:
        return ""


def extract_perms(path: Path) -> list[tuple[str, int, str]]:
    """
    提取文件中所有 @require_perm('xxx') 中的 perm 码。
    返回 [(perm, lineno, method)]
    """
    found: list[tuple[str, int, str]] = []
    try:
        source = path.read_text(encoding="utf-8")
    except Exception:  # noqa: BLE001
        return found
    try:
        tree = ast.parse(source, filename=str(path))
    except SyntaxError:
        return found

    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for dec in node.decorator_list:
            target = dec
            target_func = target.func if isinstance(target, ast.Call) else target
            name = None
            if isinstance(target_func, ast.Name):
                name = target_func.id
            elif isinstance(target_func, ast.Attribute):
                name = target_func.attr
            if name not in ("require_perm", "require_perm_async"):
                continue
            if not isinstance(target, ast.Call):
                continue
            if not target.args:
                continue
            arg0 = target.args[0]
            if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
                perm = arg0.value
                if not VALID_PERM_PATTERN.match(perm):
                    print(f"  ⚠️  非法 perm 格式 {path}:{target.lineno} → {perm}")
                    continue
                # 找同函数上最近的 router 装饰器确定 method
                method = _resolve_method(node)
                found.append((perm, target.lineno, method))
    return found


def _resolve_method(func: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    for dec in func.decorator_list:
        if not isinstance(dec, ast.Call):
            continue
        f = dec.func
        if isinstance(f, ast.Attribute) and f.attr.upper() in {"POST", "PUT", "DELETE", "PATCH", "GET"}:
            return f.attr.upper()
    return "POST"


def scan(apps_filter: list[str] | None = None) -> set[str]:
    """返回全量 perm 码集合"""
    perms: set[str] = set()
    files = find_controllers()
    if apps_filter:
        files = [f for f in files if _app_name(f) in apps_filter]
    for f in files:
        for perm, _, _ in extract_perms(f):
            perms.add(perm)
    return perms


def build_sql(perms: set[str]) -> str:
    """生成幂等 INSERT ... ON CONFLICT DO UPDATE 语句"""
    lines = [
        "-- sync_perm_registry.py 生成的 SQL",
        "-- 幂等：重复执行安全",
        "",
        "INSERT INTO iam_permissions (code, name, domain, resource, action, method) VALUES",
    ]
    rows = []
    for perm in sorted(perms):
        domain, resource, action = perm.split(":", 2)
        # name 暂用 resource 的人类可读形式
        rows.append(f"  ('{perm}', '{resource}', '{domain}', '{resource}', '{action}', 'POST')")
    lines.append(",\n".join(rows))
    lines.append("")
    lines.append("ON CONFLICT (code) DO UPDATE SET")
    lines.append("  name = EXCLUDED.name,")
    lines.append("  domain = EXCLUDED.domain,")
    lines.append("  resource = EXCLUDED.resource,")
    lines.append("  action = EXCLUDED.action;")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apps", nargs="*", default=None)
    parser.add_argument("--write-sql", default=None, help="SQL 输出文件路径")
    parser.add_argument("--apply", action="store_true", help="直接写入 Supabase（需 supabase-py）")
    args = parser.parse_args()

    perms = scan(args.apps)
    if not perms:
        print("[sync_perm_registry] 未发现 @require_perm 装饰器（可能阶段 0 基础设施尚未接入）")
        return 0

    print(f"[sync_perm_registry] 共发现 {len(perms)} 个 perm_key：")
    for p in sorted(perms):
        print(f"  - {p}")

    sql = build_sql(perms)
    if args.write_sql:
        out = Path(args.write_sql)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(sql, encoding="utf-8")
        print(f"\n[sync_perm_registry] SQL 已写入 {out}")
    else:
        print("\n" + sql)

    if args.apply:
        print("[sync_perm_registry] --apply 模式暂未实现（需要 Supabase service role key）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
