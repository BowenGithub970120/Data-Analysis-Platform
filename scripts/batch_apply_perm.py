#!/usr/bin/env python
"""
batch_apply_perm.py — 批量补 @require_perm / @require_perm_async 装饰器

流程：
  1. 读 perm_lint 报告（/tmp/perm_lint_initial.txt）或重新扫描
  2. 解析每个缺失接口 → 推导 perm_key（domain:resource:action）
  3. AST 编辑 controllers.py：
       - 找到 @router.<METHOD>(...) 装饰器下的第一个 async def / def
       - 在其前插入 @require_perm_async('xxx')（async）/ @require_perm('xxx')（sync）
       - 若已有同 perm_key 装饰器，跳过（幂等）
  4. 写入文件（保留原缩进/格式/中文注释）

命名规范：<domain>:<resource>:<action>
  - domain   = controllers.py 所在 apps/{domain} 段
  - resource = 路径第 2 段（去除变量和 -global 等后缀）→ 推不出时退回函数名
  - action   = 动词映射 add/edit/delete/publish/run/cancel/...

用法：
  python scripts/batch_apply_perm.py --dry-run /tmp/perm_lint_initial.txt  # 预览
  python scripts/batch_apply_perm.py --apply    /tmp/perm_lint_initial.txt  # 真改
  python scripts/batch_apply_perm.py --apply --domain iam trading            # 仅限域
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_ROOT = PROJECT_ROOT / "backend" / "src" / "apps"

# 动词 → action 标准化
ACTION_MAP = {
    "create": "add",
    "add": "add",
    "new": "add",
    "register": "add",
    "register_": "add",
    "update": "edit",
    "edit": "edit",
    "modify": "edit",
    "patch": "edit",
    "set": "edit",
    "delete": "delete",
    "remove": "delete",
    "clear": "delete",
    "destroy": "delete",
    "publish": "publish",
    "archive": "archive",
    "enable": "enable",
    "disable": "disable",
    "run": "run",
    "start": "start",
    "stop": "stop",
    "cancel": "cancel",
    "pause": "pause",
    "activate": "activate",
    "deactivate": "deactivate",
    "promote": "promote",
    "save": "save",
    "submit": "save",
    "upsert": "save",
    "update_config": "edit",
    "sync": "sync",
    "import_": "import",
    "export": "export",
    "download": "download",
    "upload": "upload",
    "build": "build",
    "preview": "preview",
    "execute": "execute",
    "force_logout": "forceLogout",
    "reset_password": "resetPassword",
    "assign_role": "assignRole",
    "assign_permission_to_role": "assignPermissionToRole",
    "batch_save_field_perms": "batchSave",
    "assign_users": "assignUser",
    "assign_users_to_role": "assignUser",
    "create_field_perm": "add",
    "update_field_perm": "edit",
    "delete_field_perm": "delete",
    "batch_delete_articles": "batchDelete",
    "batch_delete": "batchDelete",
    "open_mooket_browser": "openBrowser",
    "capture_after_scan": "capture",
    "create_table": "add",
    "sync_fields": "syncFields",
    "execute_ddl": "executeDDL",
    "save_config": "save",
    "delete_config": "delete",
    "preview_code": "preview",
    "build_code": "build",
    "cancel_order": "cancel",
}

# 资源名 → perm 的 resource 段
RESOURCE_OVERRIDE: dict[str, str] = {
    "create_article": ("article", "article"),
    "update_article": ("article", "article"),
    "publish_article": ("article", "article"),
    "archive_article": ("article", "article"),
    "delete_article": ("article", "article"),
    "create_category": ("article", "category"),
    "update_category": ("article", "category"),
    "delete_category": ("article", "category"),
    "enable_category": ("article", "category"),
    "disable_category": ("article", "category"),
    "create_backtest": ("backtest", "backtest"),
    "run_backtest": ("backtest", "backtest"),
    "cancel_backtest": ("backtest", "backtest"),
    "delete_backtest": ("backtest", "backtest"),
    "create_business_record": ("business", "business"),
    "update_business_record": ("business", "business"),
    "delete_business_record": ("business", "business"),
    "save_draft": ("business", "draft"),
    "delete_draft": ("business", "draft"),
    "create_strategy": ("strategies", "strategy"),
    "update_strategy": ("strategies", "strategy"),
    "activate_strategy": ("strategies", "strategy"),
    "pause_strategy": ("strategies", "strategy"),
    "delete_strategy": ("strategies", "strategy"),
    "promote_strategy": ("strategies", "strategy"),
    "create_order": ("trading", "order"),
    "cancel_order": ("trading", "order"),
    "create_user": ("iam", "user"),
    "update_user": ("iam", "user"),
    "delete_user": ("iam", "user"),
    "assign_role": ("iam", "user"),
    "create_role": ("iam", "role"),
    "update_role": ("iam", "role"),
    "delete_role": ("iam", "role"),
    "assign_permission_to_role": ("iam", "role"),
    "create_permission": ("iam", "permission"),
    "update_permission": ("iam", "permission"),
    "delete_permission": ("iam", "permission"),
    "create_field_perm": ("iam", "field-perm"),
    "update_field_perm": ("iam", "field-perm"),
    "delete_field_perm": ("iam", "field-perm"),
    "batch_save_field_perms": ("iam", "field-perm"),
}


def parse_lint_line(line: str) -> tuple[str, int, str, str] | None:
    """
    解析 perm_lint.py 的一行，例：
      - apps\article\api\\controllers.py:101  POST  create_article  → 缺少装饰器
    返回 (relative_path, lineno, method, func_name) 或 None
    """
    m = re.match(
        r"\s*-\s+(?P<path>\S+):(?P<lineno>\d+)\s+(?P<method>[A-Z]+)\s+(?P<func>\S+)\s+→",
        line,
    )
    if not m:
        return None
    rel = m.group("path").replace("\\", "/").replace("apps/", "")
    return (rel, int(m.group("lineno")), m.group("method"), m.group("func"))


def derive_perm_key(relative_path: str, method: str, func_name: str) -> str:
    """
    推导 perm_key。

    优先级：
      1. RESOURCE_OVERRIDE 显式映射（业务命名差异）
      2. domain = 路径第一段
         resource = 路径第二段（去掉 -global 等后缀）
         action = 动词归一
    """
    if func_name in RESOURCE_OVERRIDE:
        d, r = RESOURCE_OVERRIDE[func_name]
        action = ACTION_MAP.get(func_name, _verb(func_name))
        return f"{d}:{r}:{action}"

    parts = relative_path.split("/")
    domain = parts[0] if parts else "unknown"
    resource = parts[1] if len(parts) >= 3 else domain
    resource = re.sub(r"-(global|mgr|mgr|api)$", "", resource)
    action = ACTION_MAP.get(func_name, _verb(func_name))
    return f"{domain}:{resource}:{action}"


def _verb(name: str) -> str:
    """从函数名提取动词"""
    for k in ACTION_MAP:
        if name == k or name.startswith(k + "_"):
            return ACTION_MAP[k]
    # 兜底：函数名去掉下划线部分取首段
    return re.split(r"[_-]", name)[0] or "manage"


def build_decorator_line(perm_key: str, is_async: bool, indent: str = "    ") -> str:
    deco = "@require_perm_async" if is_async else "@require_perm"
    return f"{indent}{deco}('{perm_key}')\n"


def insert_decorator(file_path: Path, func_name: str, perm_key: str, is_async: bool) -> bool:
    """
    在 controllers.py 中找到 func_name 对应的 async def / def，在其上方插入装饰器行。
    幂等：若该函数上已挂同 perm_key 装饰器，跳过。
    注意：不同函数可以共用 perm_key（一个 perm_key 描述一类操作），
    但同一函数不能挂两次同 perm_key。

    返回 True 表示修改了文件，False 表示跳过。
    """
    try:
        source = file_path.read_text(encoding="utf-8")
    except Exception:  # noqa: BLE001
        return False
    try:
        tree = ast.parse(source, filename=str(file_path))
    except SyntaxError:
        return False

    # 找到目标函数
    target: ast.AST | None = None
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == func_name:
            target = node
            break
    if target is None:
        return False

    # 幂等：若该函数上的装饰器列表里已有同 perm_key，跳过
    for dec in target.decorator_list:
        call = dec
        if not isinstance(call, ast.Call):
            continue
        f = call.func
        name = None
        if isinstance(f, ast.Name):
            name = f.id
        elif isinstance(f, ast.Attribute):
            name = f.attr
        if name not in ("require_perm", "require_perm_async"):
            continue
        if not call.args:
            continue
        arg0 = call.args[0]
        if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
            if arg0.value == perm_key:
                return False  # 同一函数已挂该 perm_key，跳过

    # 找函数定义所在行（1-based）
    func_lineno = target.lineno  # 指向 def 关键字所在行

    # 用字节级切分在 func_lineno 前一行插入装饰器
    lines = source.splitlines(keepends=True)
    # 找函数上方第一个非空行的位置（避免在 `@router.post` 之前插造成两次插入到同一处）
    insert_idx = func_lineno - 2
    if insert_idx < 0 or insert_idx >= len(lines):
        return False

    # 推断缩进：取 def 行的前导空白
    def_line = lines[func_lineno - 1]
    m = re.match(r"^(\s*)", def_line)
    indent = m.group(1) if m else "    "

    # 装饰器仅用一个四空格的固定缩进（与 def 同级）
    new_line = f"{indent}@require_perm_async('{perm_key}')\n" if is_async else f"{indent}@require_perm('{perm_key}')\n"
    lines.insert(insert_idx + 1, new_line)
    file_path.write_text("".join(lines), encoding="utf-8")
    return True


def is_async_function(file_path: Path, func_name: str) -> bool:
    try:
        source = file_path.read_text(encoding="utf-8")
    except Exception:  # noqa: BLE001
        return True
    try:
        tree = ast.parse(source, filename=str(file_path))
    except SyntaxError:
        return True
    for node in ast.walk(tree):
        if isinstance(node, (ast.AsyncFunctionDef, ast.FunctionDef)) and node.name == func_name:
            return isinstance(node, ast.AsyncFunctionDef)
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("report", nargs="?", default="/tmp/perm_lint_initial.txt")
    parser.add_argument("--apply", action="store_true", help="真改文件（默认 dry-run）")
    parser.add_argument("--domain", nargs="*", default=None, help="仅处理指定域")
    args = parser.parse_args()

    report_path = Path(args.report)
    if not report_path.exists():
        print(f"[batch_apply_perm] 报告文件不存在：{report_path}")
        return 1

    lines = report_path.read_text(encoding="utf-8").splitlines()
    targets: list[tuple[str, int, str, str]] = []
    for ln in lines:
        parsed = parse_lint_line(ln)
        if parsed:
            targets.append(parsed)

    if not targets:
        print("[batch_apply_perm] 报告内未发现可解析的装饰器缺失条目")
        return 0

    print(f"[batch_apply_perm] 准备处理 {len(targets)} 个缺失装饰器")
    print(f"[batch_apply_perm] 模式：{'APPLY 真改' if args.apply else 'DRY-RUN 预览'}\n")

    succeeded = 0
    skipped = 0
    failed = 0
    for rel, lineno, method, func in targets:
        if args.domain and rel.split("/")[0] not in args.domain:
            continue
        file_path = BACKEND_ROOT / rel
        if not file_path.exists():
            print(f"  ✗ 找不到文件 {file_path}")
            failed += 1
            continue

        perm_key = derive_perm_key(rel, method, func)
        is_async = is_async_function(file_path, func)
        if not args.apply:
            print(f"  · {rel}:{lineno} {method:6s} {func:30s} → {perm_key}  [dry-run]")
            continue

        ok = insert_decorator(file_path, func, perm_key, is_async)
        if ok:
            print(f"  ✓ {rel}:{lineno} {method:6s} {func:30s} → {perm_key}")
            succeeded += 1
        else:
            print(f"  ⤴ {rel}:{lineno} {method:6s} {func:30s} → {perm_key}  [跳过:已挂/未找到]")
            skipped += 1

    print()
    print(f"[batch_apply_perm] 统计：插入 {succeeded} / 跳过 {skipped} / 失败 {failed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
