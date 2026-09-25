"""架构守护门禁（architecture fitness functions）。

用法::

    python backend/scripts/architecture_gate.py            # 全量检查
    python backend/scripts/architecture_gate.py --baseline # 只报新增违规（存量冻结）

检查项
------
1. **路径推算**（默认阻断）：禁止 ``__file__`` 配合 ≥2 层 ``os.path.dirname`` /
   ``Path.parents[N]`` / ``.parent`` 推算仓库或后端目录。
   背景：2026-09-23 顶层包迁入 ``backend/src/apps/<app>/`` 后模块深度 +2，
   导致 8 处推算静默指向错误目录（``.env`` 未加载、data 路径指向空目录）。
   正确做法：``from backend.src.shared.core.paths import PROJECT_ROOT, BACKEND_DIR``。

2. **跨上下文持久层**（默认阻断）：禁止 import 其他 app 的
   ``db_modules`` / ``database`` / ``orm`` / ``session`` 等持久层内部模块。
   背景：``market_data → beef_crawler.db_modules`` 一度达到 37 条边，
   成为系统最大耦合且性质最差（业务上下文直插他方持久层）。

3. **app 分层**（默认仅警告）：``apps/<app>`` 代码量 > 5000 行却没有任何
   ``api|application|domain|infrastructure|interfaces`` 层级目录时告警。

退出码：0 = 通过；1 = 存在阻断级违规。
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_SRC = REPO_ROOT / "backend" / "src"
APPS_DIR = BACKEND_SRC / "apps"

SKIP_DIRS = {"__pycache__", "node_modules", ".git", "htmlcov", ".pytest_cache"}

# vendored 第三方/示例代码：自成一体、不参与仓库路径约定，豁免路径推算检查
VENDORED_REL_PREFIXES = (
    "apps/backtrader_engine/strategies",  # backtrader 官方示例脚本
    "apps/market_data/infrastructure/easyxt",  # easyXT 第三方封装
)

# ── 1. 路径推算 ────────────────────────────────────────────────────────────────
# 判定（逐行）：出现 __file__ 且满足任一条件即视为"多层推算"
#   a) os.path.dirname( 出现 ≥2 次
#   b) .parent 出现 ≥2 次
#   c) parents[N] 且 N ≥ 2
#   d) join(dirname(__file__), "..", "..") 这类 ≥2 个 ".."
_PARENTS_N = re.compile(r"\.parents\[\s*(\d+)\s*\]")

# ── 2. 跨上下文持久层 ──────────────────────────────────────────────────────────
_PERSISTENCE_PARTS = {"db_modules", "database", "orm", "session", "repositories", "models"}
_CROSS_IMPORT = re.compile(
    r"^\s*(?:from|import)\s+backend\.src\.apps\.(\w+)\.?([\w.]*)",
    re.M,
)

ALLOWLIST: set[tuple[str, str, str]] = {
    # (源 app, 目标 app, 目标模块前缀) —— 经评审豁免的既有依赖，只减不增
    ("backtest", "backtrader_engine", ""),  # 引擎依赖，单向、合理
    ("system", "market_data", ""),  # 平台层读取行情
}

# ── 3. app 分层 ───────────────────────────────────────────────────────────────
LAYERS = {"api", "application", "domain", "infrastructure", "interfaces"}
LAYER_SIZE_THRESHOLD = 5000

# 明确豁免分层要求的 app（团队既定决策，避免重复告警）：
# backtrader_engine 为 vendored 第三方回测引擎，曾尝试拆入 backtest/infrastructure
# 后已 revert（bc0204c3 → 8f7972b7），后续以「独立 engine app」原位保留。
VENDORED_APPS = {"backtrader_engine"}


def iter_py(root: Path):
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in fn:
            if f.endswith(".py"):
                yield Path(dp) / f


# __file__ 推算的三种写法 → 静态求其解析目标
_PATH_PATTERNS = (
    # Path(__file__)[.resolve()].parents[N]
    (re.compile(r"Path\(\s*__file__\s*\)\s*(?:\.resolve\(\)\s*)?\.parents\[\s*(\d+)\s*\]"), "n"),
    # Path(__file__)[.resolve()].parent.parent...
    (re.compile(r"Path\(\s*__file__\s*\)\s*(?:\.resolve\(\)\s*)?((?:\s*\.\s*parent){2,})"), "parent"),
    # os.path.dirname(os.path.dirname(...abspath|dirname(__file__)...))
    (
        re.compile(
            r"((?:os\.path\.dirname\s*\(\s*){2,}"
            r"(?:os\.path\.)?(?:abspath|dirname)\s*\(\s*__file__\s*\)(?:\s*\))+)"
        ),
        "dirname",
    ),
)

# 允许逃出 app 边界的既有写法（均为 Scrapy 子进程的显式降级分支，
# 主路径已改用 shared.core.paths，此处保留 try/except 后的兜底推算）
PATH_ALLOWLIST = {
    "backend/src/apps/beef_crawler/infrastructure/config.py",
}


def _levels_up(match_text: str, kind: str) -> int:
    """把匹配到的推算写法换算成「从本文件向上走几层」。"""
    if kind == "n":
        return int(match_text) + 1  # parents[N] == 向上 N+1 层（含文件自身那层）
    if kind == "parent":
        return match_text.count(".parent")
    n = match_text.count("os.path.dirname(")
    if re.search(r"dirname\s*\(\s*__file__", match_text):
        n += 1  # 最内层也是 dirname 而非 abspath
    return n


def check_path_derivation() -> list[str]:
    """阻断「逃出自身 app 边界」的 __file__ ≥2 层目录推算。

    判据（2026-09-23 修正）：
      * 解析目标仍在**本 app 包内** → 包整体迁移后依然成立，属于稳定写法，放行；
      * 解析目标**越过 app 边界**（指向 backend/、仓库根、data/ 或他方 app）
        → 顶层包迁入 backend/src/apps 时深度 +2 会静默错位，必须改用
        shared.core.paths 的锚点常量，阻断。
    旧规则「一律禁止 ≥2 层」误伤 156 处 app 内部稳定写法，信噪比过低。
    """
    violations = []
    apps_root = BACKEND_SRC / "apps"
    for p in iter_py(BACKEND_SRC):
        if p.name == "paths.py":  # 唯一真相点豁免
            continue
        rel_repo = p.relative_to(REPO_ROOT).as_posix()
        if rel_repo in PATH_ALLOWLIST:
            continue
        try:
            resolved_file = p.resolve()
            lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            continue

        def owner_of(path: Path) -> str | None:
            try:
                parts = path.resolve().relative_to(apps_root).parts
            except ValueError:
                return None
            return parts[0] if parts else "<apps>"

        own_app = owner_of(resolved_file)

        for i, line in enumerate(lines, 1):
            if "__file__" not in line:
                continue
            if line.lstrip().startswith("#"):  # 注释里引用历史写法不算违规
                continue
            for pat, kind in _PATH_PATTERNS:
                m = pat.search(line)
                if not m:
                    continue
                up = _levels_up(m.group(1), kind)
                if up < 2:
                    break
                target = resolved_file
                for _ in range(up):
                    target = target.parent
                tgt_app = owner_of(target)
                if own_app is not None and tgt_app == own_app:
                    break  # app 内部相对推算，迁移稳定 → 放行
                violations.append(
                    f"[路径推算·越界] {rel_repo}:{i} → {target.parent.name}/{target.name}  改用 shared.core.paths"
                )
                break
    return violations


def check_cross_context_persistence() -> list[str]:
    violations = []
    for p in iter_py(APPS_DIR):
        rel = p.relative_to(APPS_DIR).as_posix()
        owner = rel.split("/")[0]
        try:
            src = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for m in _CROSS_IMPORT.finditer(src):
            target = m.group(1)
            sub = m.group(2)
            if target == owner:
                continue
            first = sub.split(".")[0]
            if first not in _PERSISTENCE_PARTS:
                continue
            if (owner, target, "") in ALLOWLIST or (owner, target, first) in ALLOWLIST:
                continue
            line_no = src[: m.start()].count("\n") + 1
            violations.append(f"[跨上下文持久层] {owner} → {target}.{first}  ({rel}:{line_no})")
    return violations


def check_app_layering() -> list[str]:
    warnings = []
    for app in sorted(APPS_DIR.iterdir()):
        if not app.is_dir() or app.name in SKIP_DIRS or app.name in VENDORED_APPS:
            continue
        py_files = list(iter_py(app))
        lines = 0
        for f in py_files:
            try:
                lines += sum(1 for _ in f.open(encoding="utf-8", errors="ignore"))
            except OSError:
                pass
        if lines < LAYER_SIZE_THRESHOLD:
            continue
        subdirs = {d.name for d in app.iterdir() if d.is_dir() and d.name not in SKIP_DIRS}
        if not subdirs & LAYERS:
            warnings.append(f"[app 分层] {app.name}（{lines} 行）无 DDD 层级目录")
    return warnings


BASELINE_FILE = Path(__file__).with_name("architecture_gate_baseline.json")


def load_baseline() -> set[str]:
    import json

    if not BASELINE_FILE.exists():
        return set()
    try:
        return set(json.loads(BASELINE_FILE.read_text(encoding="utf-8")))
    except Exception:
        return set()


def save_baseline(items: list[str]) -> None:
    import json

    BASELINE_FILE.write_text(json.dumps(sorted(set(items)), ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"基线已写入 {BASELINE_FILE.relative_to(REPO_ROOT).as_posix()}（{len(set(items))} 条）")


def _force_utf8_console() -> None:
    """Windows GBK 控制台下 print("✅") 会抛 UnicodeEncodeError，导致 exit 1 的假失败。

    本脚本会被 npm run gate / husky pre-commit 调用，hook 进程不继承调用方的
    PYTHONIOENCODING，因此在脚本自身统一强制 UTF-8 输出，而不是依赖外部环境。
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8")
            except (ValueError, OSError):  # 已被重定向/已关闭
                pass


def main() -> int:
    _force_utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--write-baseline", action="store_true", help="冻结当前违规为基线")
    ap.add_argument("--strict", action="store_true", help="忽略基线，报告全部违规")
    args = ap.parse_args()

    path_v = check_path_derivation()
    persist_v = check_cross_context_persistence()
    layer_w = check_app_layering()
    all_v = path_v + persist_v

    if args.write_baseline:
        save_baseline(all_v + [f"[app 分层] {w}" for w in layer_w])
        return 0

    baseline = set() if args.strict else load_baseline()
    new_v = [v for v in all_v if v not in baseline]

    print("═══ 架构守护门禁 ═══")
    print(
        f"1. 路径推算（阻断）        : {len(path_v)} 处（新增 {len(new_v and [v for v in path_v if v not in baseline])}）"
    )
    for v in [v for v in path_v if v not in baseline][:15]:
        print(f"   {v}")
    print(
        f"2. 跨上下文持久层（阻断）  : {len(persist_v)} 处（新增 {len([v for v in persist_v if v not in baseline])}）"
    )
    for v in [v for v in persist_v if v not in baseline][:15]:
        print(f"   {v}")
    print(f"3. app 分层（警告）        : {len(layer_w)} 处")
    for w in layer_w:
        print(f"   {w}")

    print()
    if new_v:
        print(f"❌ 存在 {len(new_v)} 处【新增】阻断级违规（存量 {len(all_v) - len(new_v)} 处已冻结在基线中）")
        return 1
    print(f"✅ 无新增阻断级违规（存量 {len(all_v)} 处已冻结，只减不增）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
