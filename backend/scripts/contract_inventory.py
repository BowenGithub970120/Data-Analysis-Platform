"""跨 app 契约清单（Phase 3 动作 1 预备，ADR-049）。

从 26 个 app.yaml 提炼每个 app 的 api/ 暴露面（routers），生成
docs/contract-inventory.md 基线，作为「跨 app 契约测试」的原材料：
改 app 内部不影响他者，改 api/ 暴露面必须过契约。

用法：
  python backend/scripts/contract_inventory.py [--out docs/contract-inventory.md]
      # 生成基线文件（默认 docs/contract-inventory.md）

  python backend/scripts/contract_inventory.py --check [--out docs/contract-inventory.md]
      # 把当前暴露面与基线比对，漂移则非零退出（接入 pre-commit / CI 门禁）

  # 测试可指定 --apps-dir 指向临时 app 目录，避免依赖真实 27 个 app
  python backend/scripts/contract_inventory.py --check --apps-dir /tmp/fakeapps --out /tmp/baseline.md
"""

from __future__ import annotations

import argparse
import difflib
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
APPS = REPO / "backend" / "src" / "apps"


def collect_rows(apps_dir: Path) -> list[tuple[str, list, list]]:
    """扫描 apps_dir 下每个 app.yaml，返回 [(app, routers, skip), ...]。"""
    rows: list[tuple[str, list, list]] = []
    for f in sorted(apps_dir.glob("*/app.yaml")):
        d = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        app = d.get("app", f.parent.name)
        routers = d.get("routers") or []
        skip = d.get("skip") or []
        rows.append((app, list(routers), list(skip)))
    return rows


def render_inventory(rows: list[tuple[str, list, list]]) -> str:
    """把收集到的行渲染成 markdown 基线文本（确定性、可 diff）。"""
    total_routers = sum(len(r[1]) for r in rows)
    total_skip = sum(len(r[2]) for r in rows)

    L: list[str] = []
    L.append("# 跨 App 契约清单（基线）")
    L.append("")
    L.append("> 由 `backend/scripts/contract_inventory.py` 自动生成（Phase 3 动作 1 预备，ADR-049）。")
    L.append("> 这是「跨 app 契约测试」的原材料：每个 app 的 `api/` 暴露面（routers）即其对外契约边界。")
    L.append("> 架构门禁 `architecture_gate` 已强制 app 间只能 import 对方 `api/`，本清单把该边界显式化、可 diff。")
    L.append("")
    L.append(f"共 {len(rows)} 个 app，{total_routers} 个 router 模块，{total_skip} 个显式 skip。")
    L.append("")
    L.append("| app | routers | skip |")
    L.append("|-----|---------|------|")
    for app, routers, skip in rows:
        L.append(f"| {app} | {len(routers)} | {len(skip)} |")
    L.append("")
    L.append("## 各 app router 明细")
    L.append("")
    for app, routers, skip in rows:
        L.append(f"### {app}")
        if routers:
            L.append("")
            L.append("routers:")
            for m in routers:
                L.append(f"- `{m}`")
        if skip:
            L.append("")
            L.append("skip:")
            for m in skip:
                L.append(f"- `{m}`")
        L.append("")
    return "\n".join(L)


def build_inventory(apps_dir: Path) -> str:
    """从 apps_dir 生成完整契约清单文本（供生成与 --check 复用）。"""
    return render_inventory(collect_rows(apps_dir))


def check_drift(baseline_path: Path, current_text: str) -> int:
    """比对当前清单与基线。相同返回 0，漂移/缺失返回 1。

    漂移时把 unified diff 打到 stderr，便于 pre-commit / CI 直接看到改动。
    """
    if not baseline_path.exists():
        print(
            f"[contract-inventory] 基线缺失：{baseline_path}\n"
            f"  先运行 `python scripts/contract_inventory.py` 生成基线。",
            file=sys.stderr,
        )
        return 1

    expected = baseline_path.read_text(encoding="utf-8")
    if current_text == expected:
        print(f"[contract-inventory] OK：暴露面无漂移（基线 {baseline_path}）")
        return 0

    diff = difflib.unified_diff(
        expected.splitlines(),
        current_text.splitlines(),
        fromfile=f"baseline:{baseline_path}",
        tofile="current",
        lineterm="",
    )
    print("[contract-inventory] 检测到暴露面漂移（DRIFT）：", file=sys.stderr)
    for line in diff:
        print(line, file=sys.stderr)
    print(
        "[contract-inventory] 若本次改动是有意的（新增/移除 app 暴露面），"
        "请重新生成基线：python scripts/contract_inventory.py",
        file=sys.stderr,
    )
    return 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="跨 app 契约清单（ADR-049）")
    ap.add_argument(
        "--out",
        default=str(REPO / "docs" / "contract-inventory.md"),
        help="基线输出/比对路径（默认 <repo>/docs/contract-inventory.md）",
    )
    ap.add_argument(
        "--apps-dir",
        default=None,
        help="覆盖 apps 扫描目录（测试用；默认 backend/src/apps）",
    )
    ap.add_argument(
        "--check",
        action="store_true",
        help="比对模式：与基线不一致则非零退出（接入 pre-commit / CI）",
    )
    args = ap.parse_args(argv)

    apps_dir = Path(args.apps_dir) if args.apps_dir else APPS
    baseline = Path(args.out)

    if args.check:
        return check_drift(baseline, build_inventory(apps_dir))

    rows = collect_rows(apps_dir)
    text = render_inventory(rows)
    baseline.parent.mkdir(parents=True, exist_ok=True)
    baseline.write_text(text, encoding="utf-8")
    total_routers = sum(len(r[1]) for r in rows)
    total_skip = sum(len(r[2]) for r in rows)
    print(f"{len(rows)} apps / {total_routers} routers / {total_skip} skip → {baseline}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
