"""I02（造壳）：真包扫描器 + manifest/registry 三方 route 集合 diff 校验。

目的（排期表 I02，"极高"优先级造壳）：装配切换（I04，🔴）之前，必须先有一个
**不改任何装配行为**的只读校验器，回答三个集合是否一致：

    1. 真扫描集 —— pkgutil 发现 apps 下所有模块，AST 找顶层 ``x = APIRouter(...)`` 定义
       （不 import：零副作用、毫秒级），排除 _SKIP_MODULES 后即"客观上存在路由的模块"。
    2. registry 集 —— router_registry 的 _DDD_ROUTER_MODULES + _LEGACY_ROUTER_MODULES。
    3. manifest 集 —— apps/*/app.yaml 的 routers[].module。

diff 类别：
    - ``scan_not_registered``  真扫描有、registry 没有 → I03 工作清单（决定注册或加 skip）
    - ``registry_dead``        registry 有、真扫描没有（模块不存在/已无路由）→ 死条目，I03 清理
    - ``manifest_vs_registry`` manifest 与 registry 不一致 → I01 产物过期，重新生成
    - ``missing_yaml``         有 api 层的 app 缺 app.yaml

结束状态判据（roadmap）：``verify_manifest.py`` 输出 **diff = 0**。
"""

from __future__ import annotations

import argparse
import ast
import json
import pkgutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from backend.src.shared.core.paths import BACKEND_SRC_DIR

APPS_PKG = "backend.src.apps"


# ── 1. 真扫描（pkgutil 发现 + AST 检测，不 import 业务模块）───────────────────


def scan_router_modules(apps_root: Path, skip: set[str]) -> tuple[set[str], list[str]]:
    """返回 (定义了 APIRouter 的模块集合, 扫描错误列表)。

    只考虑 ``apps.<app>.api`` 层及其子包 —— registry/manifest 的语义边界就在 api 层。
    发现用 **pkgutil.iter_modules 逐目录**（不 import 任何业务模块：零副作用、毫秒级；
    注意不能用 walk_packages —— 它为下钻会 import 中间包，把 backtrader/rate-limiter
    全部初始化一遍）。AST 判定：模块顶层 ``<name> = APIRouter(...)``。
    """
    routers: set[str] = set()
    errors: list[str] = []
    root = Path(apps_root)
    for d in sorted(root.rglob("*")):
        if not d.is_dir() or d.name.startswith(("_", "__")):
            continue
        for mi in pkgutil.iter_modules([str(d)]):
            if mi.ispkg:
                continue
            rel_parts = [*d.relative_to(root).parts, mi.name]
            dotted = APPS_PKG + "." + ".".join(rel_parts)
            if ".api." not in f".{dotted}.":
                continue
            if dotted in skip:
                continue
            py = d / f"{mi.name}.py"
            try:
                tree = ast.parse(py.read_text(encoding="utf-8-sig", errors="ignore"))
            except SyntaxError as exc:
                errors.append(f"{dotted}: SyntaxError {exc}")
                continue
            for node in tree.body:
                targets: list[ast.expr] = []
                if isinstance(node, ast.Assign):
                    targets = node.targets
                elif isinstance(node, ast.AnnAssign) and node.value is not None:
                    targets = [node.target]
                for t in targets:
                    if isinstance(t, ast.Name) and isinstance(node.value, ast.Call):
                        f = node.value.func
                        if isinstance(f, ast.Name) and f.id == "APIRouter":
                            routers.add(dotted)
    return routers, errors


# ── 2. 集合读取 ───────────────────────────────────────────────────────────────


@dataclass
class DiffReport:
    scan_not_registered: list[str] = field(default_factory=list)
    registry_dead: list[str] = field(default_factory=list)
    registry_aggregated: list[str] = field(default_factory=list)  # import 后确有路由（聚合/re-export），非死条目
    manifest_vs_registry: list[str] = field(default_factory=list)
    missing_yaml: list[str] = field(default_factory=list)
    scan_errors: list[str] = field(default_factory=list)

    @property
    def total(self) -> int:
        return (
            len(self.scan_not_registered)
            + len(self.registry_dead)
            + len(self.manifest_vs_registry)
            + len(self.missing_yaml)
        )

    @property
    def ok(self) -> bool:
        return self.total == 0 and not self.scan_errors


def _has_router_instances(module_name: str) -> bool | None:
    """运行时兜底（只对 AST 扫描未命中的 registry 条目调用）：
    import 模块并检查是否有 APIRouter 实例属性（聚合/re-export 场景，
    如 easyxt 包 __init__、llm_settings.controllers 的 from .x import router）。
    返回 None = import 失败（真死条目）。"""
    import importlib

    try:
        from fastapi import APIRouter
    except ImportError:  # pragma: no cover
        return None
    try:
        mod = importlib.import_module(module_name)
    except Exception:
        return None
    return any(isinstance(v, APIRouter) for v in vars(mod).values())


def manifest_router_modules(apps_dir: Path) -> tuple[set[str], set[str]]:
    """读全部 app.yaml → (routers 模块集合, 缺 yaml 的 app 列表由调用方算)。"""
    mods: set[str] = set()
    for p in sorted(apps_dir.glob("*/app.yaml")):
        data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        for r in data.get("routers") or []:
            if isinstance(r, dict) and r.get("module"):
                mods.add(r["module"])
            elif isinstance(r, str):
                mods.add(r)
    return mods


def registry_sets(registry: object) -> tuple[set[str], set[str]]:
    """(registered 路由模块集合, skip 集合)。"""
    ddd = set(registry._DDD_ROUTER_MODULES)
    legacy = {m for m in registry._LEGACY_ROUTER_MODULES if m}
    return ddd | legacy, set(registry._SKIP_MODULES)


def verify(registry: object, apps_dir: Path | None = None) -> DiffReport:
    apps_dir = apps_dir or (BACKEND_SRC_DIR / "apps")
    registered, skip = registry_sets(registry)
    scanned, errors = scan_router_modules(apps_root=apps_dir, skip=skip)
    manifest_mods = manifest_router_modules(apps_dir)

    yaml_apps = {p.parent.name for p in apps_dir.glob("*/app.yaml")}
    ddd_apps = {m.split(".")[3] for m in registered if m.startswith(APPS_PKG + ".")}

    missing = sorted(registered - scanned)
    dead: list[str] = []
    aggregated: list[str] = []
    for m in missing:
        has = _has_router_instances(m)
        (aggregated if has else dead).append(m)

    return DiffReport(
        scan_not_registered=sorted(scanned - registered),
        registry_dead=dead,
        registry_aggregated=aggregated,
        manifest_vs_registry=sorted(manifest_mods ^ registered),
        missing_yaml=sorted(ddd_apps - yaml_apps),
        scan_errors=errors,
    )


# ── 3. CLI ────────────────────────────────────────────────────────────────────


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="I02：真扫描 + manifest/registry 三方 diff 校验（只读）")
    ap.add_argument("--json", action="store_true", help="JSON 输出（供 CI/脚本消费）")
    args = ap.parse_args(argv)

    from backend.src.bootstrap import router_registry as registry

    report = verify(registry)

    if args.json:
        print(
            json.dumps(
                {
                    "ok": report.ok,
                    "total": report.total,
                    **{k: list(v) for k, v in report.__dict__.items()},
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if report.ok else 1

    print("═" * 72)
    print(" 装配三方校验（真扫描 vs registry vs manifest）—— 只读，不改装配行为")
    print("═" * 72)
    print(f"  scan_not_registered   {len(report.scan_not_registered):3d}  真扫描有、registry 没注册（I03 清单）")
    for m in report.scan_not_registered:
        print(f"      + {m}")
    print(
        f"  registry_dead         {len(report.registry_dead):3d}  registry 有、真扫描没有且 import 后也无路由（死条目）"
    )
    for m in report.registry_dead:
        print(f"      - {m}")
    print(
        f"  registry_aggregated   {len(report.registry_aggregated):3d}  经聚合/re-export 提供路由（import 已证实，非死条目）"
    )
    for m in report.registry_aggregated:
        print(f"      ~ {m}")
    print(f"  manifest_vs_registry  {len(report.manifest_vs_registry):3d}  manifest 与 registry 不一致")
    for m in report.manifest_vs_registry:
        print(f"      ± {m}")
    print(f"  missing_yaml          {len(report.missing_yaml):3d}  有路由的 app 缺 app.yaml")
    for m in report.missing_yaml:
        print(f"      ! {m}")
    for e in report.scan_errors:
        print(f"  ⚠️ 扫描错误: {e}")
    print()
    if report.ok:
        print("✅ diff = 0 —— 三方一致，I04（切换）的前置校验通过")
        return 0
    print(
        f"❌ diff 共 {report.total} 处（+{len(report.scan_errors)} 个扫描错误）—— 这是 I03 的工作清单，不是运行时错误"
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
