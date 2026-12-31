#!/usr/bin/env python3
"""契约测试覆盖门禁 —— ADR-049 决策 1 的持续执行器（2026-12-31）。

规则
----
**凡是在 manifest（``app.yaml``）里声明了路由、且 ``api/`` 下确实定义了 ``APIRouter`` 的 app，
都必须有 ``tests/test_api_contract.py``。**

为什么
------
ADR-049 的跨 app 契约测试是「改 ``api/`` 必须过契约」的载体。2026-12-31 实测：
27 个 app 里已有 **22 个**具备契约测试；唯一「有 router 却没契约」的 ``data`` app，
其 manifest 写的是 ``kind: worker`` / ``routers: []`` / ``skip: [...]`` → **有意不装配路由**，
不需要契约。于是覆盖已是上限 —— 但「靠人记得」不可靠：将来新增 app 若忘了写契约，
跨 app 边界就静默失守。本门禁把这条纪律自动化（新增即红）。

用法
----
    python backend/scripts/contract_coverage_gate.py           # 门禁模式（有缺口 → exit 1）
    python backend/scripts/contract_coverage_gate.py --report   # 只打印覆盖清单
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
APPS_ROOT = REPO / "backend" / "src" / "apps"
ROUTER_RE = re.compile(r"APIRouter\s*\(")


def app_manifest_routers(app_dir: Path) -> list[str]:
    """读 app.yaml 的 routers 声明。

    注意：routers 既可能是内联列表（``routers: []``）也可能是**块状列表**
    （多行 ``- module``）→ 必须用 YAML 解析。2026-12-31 首版用正则只匹配内联形式，
    结果把 27 个 app 全判成「无路由」→ 门禁假绿（已修）。
    """
    manifest = app_dir / "app.yaml"
    if not manifest.is_file():
        return []
    text = manifest.read_text(encoding="utf-8", errors="ignore")
    try:
        import yaml

        data = yaml.safe_load(text) or {}
        routers = data.get("routers") or []
        if isinstance(routers, str):
            return [routers]
        return [str(r) for r in routers]
    except ImportError:
        # 无 PyYAML → 走**零依赖**解析（pre-commit / CI 的 python 未必带 PyYAML）
        return _parse_routers_text(text)


def _parse_routers_text(text: str) -> list[str]:
    """零依赖解析 app.yaml 的 routers 声明（支持内联与块状两种写法）。"""
    match = re.search(r"^routers://s*//[(.*?)//]", text, re.M | re.S)
    if match:
        return re.findall(r"[A-Za-z0-9_.]+", match.group(1))
    head = re.search(r"^routers:[ \t]*$", text, re.M)
    if not head:
        return []
    out: list[str] = []
    for line in text[head.end() :].splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("-"):
            item = stripped[1:].strip()
            # app.yaml 的实际写法是 ``- module: <dotted.path>``（YAML 列表的字典项）
            if item.startswith("module:"):
                item = item.split(":", 1)[1].strip().strip("'\"")
            else:
                item = item.strip("'\"")
            if item:
                out.append(item)
            continue
        # 遇到下一个键（形如 ``key:``）即结束
        if re.match(r"^[A-Za-z_][\w-]*\s*:", stripped):
            break
    return out


def has_router_def(app_dir: Path) -> bool:
    api_dir = app_dir / "api"
    if not api_dir.is_dir():
        return False
    for path in api_dir.rglob("*.py"):
        if path.name == "__init__.py":
            continue
        try:
            if ROUTER_RE.search(path.read_text(encoding="utf-8", errors="ignore")):
                return True
        except OSError:
            continue
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="契约测试覆盖门禁（ADR-049）")
    parser.add_argument("--report", action="store_true", help="只打印覆盖清单，不阻断")
    args = parser.parse_args()

    if not APPS_ROOT.is_dir():
        print(f"[contract-gate] app 根目录不存在：{APPS_ROOT}", file=sys.stderr)
        return 2

    covered: list[str] = []
    skipped: list[str] = []
    missing: list[str] = []
    for app_dir in sorted(p for p in APPS_ROOT.iterdir() if p.is_dir() and not p.name.startswith("_")):
        name = app_dir.name
        contract = (app_dir / "tests" / "test_api_contract.py").is_file()
        routers = app_manifest_routers(app_dir)
        if not routers or not has_router_def(app_dir):
            # manifest 声明无路由（worker 型）或 api/ 下没有 router 定义 → 不要求契约
            skipped.append(name)
            continue
        if contract:
            covered.append(name)
        else:
            missing.append(name)

    print("[contract-gate] 已有契约测试：", ", ".join(covered) if covered else "（无）")
    print(f"[contract-gate] 不需要契约（无装配路由）：{len(skipped)} 个")
    if not missing:
        print(f"[contract-gate] ✅ 无缺口（{len(covered)}/{len(covered) + len(missing)} 个有路由的 app 均有契约测试）")
        return 0
    if args.report:
        print("[contract-gate] 缺口：", ", ".join(missing))
        return 0
    print(f"[contract-gate] ❌ {len(missing)} 个 app 有装配路由但缺契约测试：")
    for name in missing:
        print(f"  - {name}：缺 backend/src/apps/{name}/tests/test_api_contract.py")
    print(
        "   修法：照 backend/src/apps/business/tests/test_api_contract.py 抄一份（用 shared/testing/api_contract.py 基建）"
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
