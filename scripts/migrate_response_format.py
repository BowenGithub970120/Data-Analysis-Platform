"""
自动迁移响应格式到 backend.core.responses

扫描 all routers/controllers，报告不合规的 return 语句和 raise HTTPException。
支持三种模式：--dry-run（默认，仅扫描）、--report（输出 Markdown 报告）、--apply（暂未实现）。

用法：
    # 扫描牛肉路由
    python scripts/migrate_response_format.py backend/routers/

    # 输出完整 Markdown 报告
    python scripts/migrate_response_format.py backend/routers/ --report

    # 扫描所有路由和控制器
    python scripts/migrate_response_format.py backend/ --all
"""

import argparse
import ast
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent

BEEF_PATTERN = {"code", "data"}          # {"code": 0, "data": ..., "msg"/"message": "..."}
DDD_PATTERN = {"success"}                # {"success": True, "data": ..., "message": "..."}
QUANT_PATTERN = {"ApiResponse"}          # ApiResponse(data=...)

MIGRATION_TIPS: dict[str, str] = {
    "beef_success": 'success(data=...)',
    "beef_error": 'bad_request(message="...") 或 error(code=..., message="...")',
    "beef_unknown": "需人工判断",
    "ddd_style": "需人工判断 - 改用 success() 或保留 DDD 格式",
    "http_exception": "not_found() / forbidden() / unauthorized() / bad_request() / error()",
}


def _get_keys(node: ast.Dict) -> list[str | None]:
    """提取字典字面量的 key 列表"""
    keys: list[str | None] = []
    for k in node.keys:
        if isinstance(k, ast.Constant):
            keys.append(str(k.value) if k.value is not None else None)
        elif k is None:
            keys.append(None)
        else:
            keys.append(None)
    return keys


def _get_constant_arg(call: ast.Call, index: int) -> str | None:
    """提取函数调用的常量参数值"""
    if index < len(call.args) and isinstance(call.args[index], ast.Constant):
        return str(call.args[index].value)
    for kw in call.keywords:
        if kw.arg == "status_code" and index == 0:
            if isinstance(kw.value, ast.Constant):
                return str(kw.value.value)
    return None


def _guess_migration(vtype: str, code: str) -> str:
    """根据违规类型猜测迁移建议"""
    if vtype == "beef_error":
        return 'bad_request(message="...") 或 error(code=..., message="...")'
    if vtype == "beef_success":
        return "success(data=...)"
    if vtype == "http_exception":
        if "404" in code:
            return 'not_found(message="...")'
        if "400" in code:
            return 'bad_request(message="...")'
        if "403" in code:
            return 'forbidden(message="...")'
        if "401" in code:
            return 'unauthorized(message="...")'
        if "500" in code:
            return 'error(code=500, message="...")'
        return "error(code=..., message=...)"
    return "需人工判断"


def find_violations(file_path: Path) -> list[tuple[int, str, str]]:
    """扫描单个文件，返回 (行号, 违规类型, 代码片段) 列表"""
    violations: list[tuple[int, str, str]] = []
    try:
        text = file_path.read_text(encoding="utf-8")
        tree = ast.parse(text)
    except (SyntaxError, UnicodeDecodeError):
        return violations

    # 1. 扫描 return 字典字面量
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Return) and isinstance(node.value, ast.Dict)):
            continue
        keys = _get_keys(node.value)

        if "code" in keys and "data" in keys:
            # Beef 风格: {"code": 0, "data": ...}
            code_str = ast.unparse(node.value)[:200]
            if '"code": 0' in code_str or "'code': 0" in code_str:
                violations.append((node.lineno, "beef_success", code_str))
            elif '"-1"' in code_str or "'-1'" in code_str or "code': -1" in code_str or 'code": -1' in code_str:
                violations.append((node.lineno, "beef_error", code_str))
            else:
                violations.append((node.lineno, "beef_unknown", code_str))
        elif "code" in keys and ("msg" in keys or "message" in keys):
            # Beef 错误风格（无 data 字段）: {"code": -1, "msg": "..."}
            code_str = ast.unparse(node.value)[:200]
            violations.append((node.lineno, "beef_error", code_str))
        elif "success" in keys:
            # DDD 风格: {"success": True, ...}
            violations.append((node.lineno, "ddd_style", ast.unparse(node.value)[:200]))

    # 2. 扫描 raise HTTPException
    for node in ast.walk(tree):
        if not isinstance(node, ast.Raise) or node.exc is None:
            continue
        exc = node.exc
        if isinstance(exc, ast.Call):
            func_name = None
            if isinstance(exc.func, ast.Name):
                func_name = exc.func.id
            elif isinstance(exc.func, ast.Attribute):
                func_name = exc.func.attr
            if func_name == "HTTPException":
                violations.append((node.lineno, "http_exception", ast.unparse(node)[:200]))

    return violations


def scan_directory(
    target: Path,
    *,
    include_ddd: bool = False,
    include_quant: bool = False,
) -> dict[str, list[tuple[str, int, str, str]]]:
    """扫描目录，返回按违规类型分组的 (文件路径, 行号, 类型, 代码) 列表"""
    results: dict[str, list[tuple[str, int, str, str]]] = defaultdict(list)

    for py_file in sorted(target.rglob("*.py")):
        # 跳过测试文件和非目标目录
        rel = str(py_file.relative_to(target))

        if "test" in py_file.name.lower() or py_file.name.startswith("_"):
            continue
        if "__pycache__" in rel:
            continue

        # 默认只扫描 beef 路由
        if not include_ddd and "src/apps" in rel:
            continue
        if not include_quant and "routers/quant" in rel:
            continue

        for lineno, vtype, code in find_violations(py_file):
            results[vtype].append((rel, lineno, vtype, code))

    return dict(results)


def print_terminal_report(results: dict[str, list], target: Path):
    """在终端打印扫描报告"""
    total = sum(len(v) for v in results.values())
    print(f"\n{'=' * 60}")
    print(f"  响应格式扫描报告")
    print(f"  目标: {target}")
    print(f"  时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'=' * 60}")

    type_labels = {
        "beef_success": "Beef 成功响应 ({code: 0, data: ...})",
        "beef_error": "Beef 错误响应 ({code: -1, msg: ...})",
        "beef_unknown": "Beef 其他格式",
        "ddd_style": "DDD 风格 ({success: True, ...})",
        "http_exception": "raise HTTPException",
    }

    print(f"\n  总违规点: {total}\n")

    for vtype, label in type_labels.items():
        items = results.get(vtype, [])
        if not items:
            continue
        print(f"\n  [{label}]  →  {len(items)} 处")
        print(f"  {'-' * 50}")
        for i, (f, ln, _, code) in enumerate(items):
            if i >= 15:
                print(f"  ... 还有 {len(items) - 15} 处省略")
                break
            snippet = code.replace("\n", " ")[:120]
            print(f"  {f}:{ln}")
            print(f"    {snippet}")

    print(f"\n{'=' * 60}")
    print(f"  迁移建议: Beef → success(data=...)  /  BeefError → bad_request(msg=...)")
    print(f"           HTTPException → not_found() / forbidden() / error()")
    print(f"{'=' * 60}\n")


def print_markdown_report(results: dict[str, list], target: Path):
    """输出 Markdown 格式报告"""
    total = sum(len(v) for v in results.values())
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    print(f"# 响应格式扫描报告\n")
    print(f"**生成时间**: {now}  ")
    print(f"**扫描目标**: `{target}`  \n")

    print(f"## 概览\n")
    print(f"| 违规类型 | 数量 |")
    print(f"|----------|------|")

    type_labels = {
        "beef_success": "Beef 成功响应",
        "beef_error": "Beef 错误响应",
        "beef_unknown": "Beef 其他格式",
        "ddd_style": "DDD 风格",
        "http_exception": "raise HTTPException",
    }
    for vtype, label in type_labels.items():
        count = len(results.get(vtype, []))
        if count:
            print(f"| {label} | {count} |")
    print(f"| **总计** | **{total}** |")

    for vtype, label in type_labels.items():
        items = results.get(vtype, [])
        if not items:
            continue
        print(f"\n## {label} ({len(items)} 处)\n")
        for f, ln, _, code in items:
            snippet = code.replace("\n", " ")[:150]
            migration = _guess_migration(vtype, code)
            print(f"- `{f}:{ln}`")
            print(f"  ```python")
            print(f"  {snippet}")
            print(f"  ```")
            print(f"  → 建议: `{migration}`")
            print()

    print(f"---")
    print(f"*报告由 `scripts/migrate_response_format.py` 自动生成*")


def main():
    parser = argparse.ArgumentParser(
        description="扫描并报告不合规的响应格式",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s backend/routers/                  # 仅扫描 Beef 路由（默认）
  %(prog)s backend/routers/ --report         # 输出 Markdown 报告
  %(prog)s backend/ --all                    # 扫描所有 (含 DDD + Quant)
        """,
    )
    parser.add_argument(
        "target",
        type=Path,
        nargs="?",
        default=PROJECT_ROOT / "backend" / "routers",
        help="扫描目标目录 (默认: backend/routers/)",
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="输出 Markdown 格式报告（可重定向到文件）",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="扫描所有目录（含 DDD controllers 和 Quant 路由）",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="（暂未实现）自动应用迁移",
    )

    args = parser.parse_args()

    if args.apply:
        print("错误: --apply 模式尚未实现，本次仅支持扫描模式。", file=sys.stderr)
        sys.exit(1)

    target = args.target.resolve()
    if not target.exists():
        print(f"错误: 目标路径不存在: {target}", file=sys.stderr)
        sys.exit(1)

    results = scan_directory(
        target,
        include_ddd=args.all,
        include_quant=args.all,
    )

    if args.report:
        print_markdown_report(results, target)
    else:
        print_terminal_report(results, target)


if __name__ == "__main__":
    main()
