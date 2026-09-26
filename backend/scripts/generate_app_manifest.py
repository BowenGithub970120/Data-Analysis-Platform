"""I01：从 router_registry.py 反向生成 apps/*/app.yaml（manifest）。

目的（排期表 I01 / ADR 装配线）：装配路径目前有四张硬编码表
（``_SKIP_MODULES`` / ``_LEGACY_ROUTER_MODULES`` / ``_DDD_ROUTER_MODULES`` / ``_ROUTER_OVERRIDES``）。
本脚本把它们**忠实**反向生成到每个 app 的 ``app.yaml``，使 manifest 先与 registry 达成一致；
之后的 I03（消 diff）/ I04（切换真扫描+manifest）都以本产物为基线。

用法::

    python backend/scripts/generate_app_manifest.py            # 生成/覆盖 app.yaml
    python backend/scripts/generate_app_manifest.py --check    # 校验已生成的与重算结果一致

铁律：
- **只读 registry、只写 app.yaml** —— 不改任何装配行为。
- 生成结果必须确定性（同输入同输出），否则 --check 无法工作。
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from backend.src.shared.core.paths import BACKEND_SRC_DIR


@dataclass
class RouterEntry:
    module: str
    overrides: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        d: dict = {"module": self.module}
        if self.overrides:
            d["overrides"] = self.overrides
        return d


@dataclass
class AppManifest:
    app: str
    kind: str  # ddd（有路由）| worker（无路由，J 线拆分目标）
    routers: list[RouterEntry]
    skip: list[str]

    def to_yaml_dict(self) -> dict:
        return {
            "app": self.app,
            "kind": self.kind,
            "routers": [r.to_dict() for r in self.routers],
            "skip": list(self.skip),
        }


@dataclass
class RootManifest:
    """非 app 范围的 skip 条目（backend.routers / backend.src.apps 等）。"""

    skip_global: list[str]

    def to_yaml_dict(self) -> dict:
        return {"skip_global": list(self.skip_global)}


def collect_from_registry(registry: object) -> tuple[dict[str, AppManifest], RootManifest]:
    """从已导入的 router_registry 模块读取四张表，归类成 per-app manifest。

    返回 ``(app_name -> AppManifest, RootManifest)``。纯函数（不碰文件系统）。
    """
    ddd: list[str] = list(registry._DDD_ROUTER_MODULES)
    legacy: list[str] = [m for m in registry._LEGACY_ROUTER_MODULES if m]
    skip: set[str] = set(registry._SKIP_MODULES)
    overrides: dict[tuple[str, str], dict[str, str]] = dict(registry._ROUTER_OVERRIDES)

    overrides_by_module: dict[str, list[dict]] = {}
    for (module, router_var), cfg in overrides.items():
        overrides_by_module.setdefault(module, []).append({"router": router_var, **cfg})

    apps: dict[str, AppManifest] = {}

    def app_of(module: str) -> str | None:
        parts = module.split(".")
        # backend.src.apps.<app>....
        if len(parts) >= 4 and parts[:3] == ["backend", "src", "apps"]:
            return parts[3]
        return None

    def ensure(app: str) -> AppManifest:
        return apps.setdefault(app, AppManifest(app=app, kind="worker", routers=[], skip=[]))

    # 注册顺序是装配顺序语义的一部分 → 保持 registry 顺序，不排序
    for module in ddd + legacy:
        app = app_of(module)
        if app is None:
            continue
        ensure(app).routers.append(RouterEntry(module=module, overrides=overrides_by_module.get(module, [])))
        ensure(app).kind = "ddd"

    global_skips: list[str] = []
    for module in sorted(skip):
        app = app_of(module)
        if app is None:
            global_skips.append(module)
        else:
            ensure(app).skip.append(module)

    for m in apps.values():
        if not m.routers:
            m.kind = "worker"
    return apps, RootManifest(skip_global=global_skips)


def manifests_to_texts(apps: dict[str, AppManifest], root: RootManifest) -> dict[str, str]:
    """确定性序列化：{相对路径: yaml 文本}。"""
    out: dict[str, str] = {}
    for name in sorted(apps):
        text = yaml.safe_dump(
            apps[name].to_yaml_dict(),
            allow_unicode=True,
            sort_keys=False,
            default_flow_style=False,
        )
        out[f"{name}/app.yaml"] = (
            "# 由 backend/scripts/generate_app_manifest.py 生成（I01）；I03 起作为装配源。勿手改。\n" + text
        )
    root_text = yaml.safe_dump(root.to_yaml_dict(), allow_unicode=True, sort_keys=False)
    out["_root.yaml"] = "# 全局 skip（不属于任何单一 app）。由 generate_app_manifest.py 生成。\n" + root_text
    return out


def write_manifests(apps_dir: Path, texts: dict[str, str]) -> list[Path]:
    written = []
    for rel, text in texts.items():
        p = apps_dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")
        written.append(p)
    return written


def ensure_full_coverage(apps: dict[str, AppManifest], apps_dir: Path) -> int:
    """路线图验收是「app.yaml 覆盖 26/26」：物理存在但 registry 没提的 app
    （worker/采集类，J 线拆分目标）也要有 manifest（routers=[]，kind=worker）。"""
    added = 0
    for d in sorted(apps_dir.iterdir()):
        if not d.is_dir() or d.name.startswith(("_", "__")):
            continue
        if d.name not in apps:
            apps[d.name] = AppManifest(app=d.name, kind="worker", routers=[], skip=[])
            added += 1
    return added


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="I01：反向生成 apps/*/app.yaml")
    ap.add_argument("--check", action="store_true", help="只校验不写入（有差异退出 1）")
    args = ap.parse_args(argv)

    # 延迟导入：只有真正跑 CLI 才加载 registry（import 有第三方副作用）
    from backend.src.bootstrap import router_registry as registry

    apps, root = collect_from_registry(registry)
    apps_dir = BACKEND_SRC_DIR / "apps"
    added = ensure_full_coverage(apps, apps_dir)
    texts = manifests_to_texts(apps, root)

    if args.check:
        drift = []
        for rel, expected in sorted(texts.items()):
            p = apps_dir / rel
            actual = p.read_text(encoding="utf-8") if p.exists() else "<缺失>"
            if actual != expected:
                drift.append(rel)
        if drift:
            print(f"❌ manifest 与 registry 不一致（{len(drift)} 个文件）：")
            for rel in drift:
                print(f"   {rel}")
            print("   修复：python backend/scripts/generate_app_manifest.py")
            return 1
        print(f"✅ {len(texts)} 个 manifest 与 registry 一致")
        return 0

    written = write_manifests(apps_dir, texts)
    total_routers = sum(len(m.routers) for m in apps.values())
    total_skip = sum(len(m.skip) for m in apps.values())
    print(
        f"✅ 已生成 {len(written)} 个 manifest（{total_routers} 条路由 / {total_skip} 条 app 级 skip / "
        f"{len(root.skip_global)} 条全局 skip；其中 {added} 个为无路由 app 的空壳 manifest）"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
