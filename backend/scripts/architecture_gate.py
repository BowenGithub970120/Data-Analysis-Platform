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
   背景：``market_data → industry_news_crawler.db_modules`` 一度达到 37 条边，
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

# ── 2. 跨 app 引用边界 ────────────────────────────────────────────────────────
#
# 修（2026-09-25，B08a）：旧实现 `sub.split(".")[0] not in _PERSISTENCE_PARTS`
# 只匹配 import 路径的**首段**。DDD 迁移后所有跨 app 引用都形如
# `backend.src.apps.<app>.infrastructure.adapters.x`，首段恒为业务子目录名
# （如 cattle_global），永远命中不了持久层词 ⇒ **116 条跨 app 引用、规则覆盖 0 条**。
# 这是"门禁绿灯 ≠ 合规"的典型：规则还在跑，但从头到尾没检查过任何东西。
#
# 新判据（正向定义允许边，比列举禁止词更稳）：
#   app 之间只允许引用对方的 **公共面**（`api/`），或者经 ALLOWLIST 显式豁免。
#   引用对方 domain/application/infrastructure 实现、或任何持久层模块，一律记违规。
_PERSISTENCE_SEGMENTS = {
    "db_modules",
    "database",
    "orm",
    "session",
    "repositories",
    "models",
    "persistence",
    "migrations",
}
_PRIVATE_LAYERS = {"domain", "application"}
_PUBLIC_FACES = {"api"}
_CROSS_IMPORT = re.compile(
    r"^\s*(?:from|import)\s+backend\.src\.apps\.(\w+)\.?([\w.]*)",
    re.M,
)

ALLOWLIST: set[tuple[str, str, str]] = {
    # ── 引擎依赖（单向、合理） ──
    ("backtest", "backtrader_engine", ""),  # 回测引擎
    ("strategies", "backtrader_engine", ""),  # 策略注册表依赖 vendored 策略库
    # ── 平台层服务（平台层读取下层数据/配置） ──
    ("system", "market_data", ""),  # 平台层读取行情
    ("strategies", "system", ""),  # 策略服务读取系统桥接模板等基础设施
    ("system", "monitor", ""),  # 健康检查和日志
    # ── 薄壳/路由转发（monitoring/performance 从源 app 拆分出的路由壳） ──
    ("monitoring", "monitor", ""),  # monitoring 薄壳 → monitor 服务
    ("performance", "backtest", ""),  # performance 拆分后仍调用 backtest 内部服务
    ("gateway", "trading", ""),  # 交易网关入口调用交易引擎
    # ── 爬虫管道（上层业务爬虫合法调用底层爬虫） ──
    ("business_crawler", "crawler", ""),
    ("market_data", "business_crawler", ""),
    ("market_data", "crawler", ""),
    # ── 数据分析管道（market_data 汇聚爬虫 + 调用洞察/交易） ──
    ("market_data", "market_insight", ""),
    ("market_data", "trading", ""),  # easyxt 封装层引用 paper_trade/exchange
    # ── vendored easyxt 封装（第三方行情/因子/交易封装，多个 quant app 依赖） ──
    ("backtest", "market_data", ""),  # backtest 通过 easyxt 获取行情数据
    ("strategies", "market_data", ""),  # strategies 通过 easyxt 获取因子数据
    ("workflow", "market_data", ""),  # workflow 因子节点通过 easyxt 获取行情
    ("backtrader_engine", "market_data", ""),  # vendored 引擎数据 feeds
    # ── 策略评分服务（strategies 因子模块依赖 backtest 评分） ──
    ("strategies", "backtest", "infrastructure"),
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
    "backend/src/apps/industry_news_crawler/infrastructure/config.py",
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


# ── 2b. 顶层符号导入（正则第二组为空的第三种形态）────────────────────────────
#
# B08b（2026-10-12）：`_CROSS_IMPORT` 的第二组 `([\w.]*)` 对
# `from backend.src.apps.<x> import <name>`（模块路径后直接是 import 符号）
# 捕获为空，旧实现 `if not segs: return None` **整类放行** —— 与 B08a 同款
# 失效：规则还在跑，但这整类写法从未被检查过。真实存量 5 处
# （backtest → backtrader_engine，含一处括号跨行形态），全部落在 ALLOWLIST
# 第一条上；补强只堵未来的暗渠，不改变存量门禁输出。
#
# 判定策略（保守优先：解析不了按违规处理，逃生通道是 ALLOWLIST 评审）：
#   · from 形态：符号是目标 app 顶层模块/子包 → 按层名判定（api 放行，其余违规）
#   · from 形态：符号非顶层模块 → 查目标 app __init__.py 再导出来源层判定
#   · import 整包形态：__init__.py 再导出只要含非 api 来源即违规
_TOP_NAMES_CACHE: dict[str, set[str]] = {}
_INIT_REEXPORT_CACHE: dict[str, dict[str, str]] = {}


def _app_top_level_names(app: str) -> set[str]:
    """目标 app 的顶层模块/子包名（文件系统实查，不猜）。"""
    if app in _TOP_NAMES_CACHE:
        return _TOP_NAMES_CACHE[app]
    names: set[str] = set()
    app_dir = APPS_DIR / app
    if app_dir.is_dir():
        for child in app_dir.iterdir():
            if child.name in SKIP_DIRS:
                continue
            if child.is_dir() and (child / "__init__.py").exists():
                names.add(child.name)
            elif child.suffix == ".py":
                names.add(child.stem)
    _TOP_NAMES_CACHE[app] = names
    return names


def _load_init_reexports(app: str) -> dict[str, str]:
    """目标 app ``__init__.py`` 的再导出表：``{符号: 来源模块}``（相对 app 的点分路径）。"""
    if app in _INIT_REEXPORT_CACHE:
        return _INIT_REEXPORT_CACHE[app]
    out: dict[str, str] = {}
    init_py = APPS_DIR / app / "__init__.py"
    if init_py.is_file():
        try:
            text = init_py.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            text = ""
        for m in re.finditer(
            r"^\s*from\s+(?:\.([\w.]*)|backend\.src\.apps\.\w+\.([\w.]*))\s+import\s+([^#\n]+)",
            text,
            re.M,
        ):
            origin = (m.group(1) or m.group(2) or "").strip(".")
            clause = m.group(3)
            if clause.strip().startswith("("):
                clause = clause.strip().strip("()")
            for part in clause.split(","):
                part = part.strip()
                if not part:
                    continue
                if " as " in part:
                    out[part.split(" as ")[0].strip()] = origin
                else:
                    out[part] = origin
    _INIT_REEXPORT_CACHE[app] = out
    return out


def _layer_of(origin: str) -> str:
    """再导出来源的第一段层名（``api.routes`` → ``api``）。"""
    segs = [s for s in origin.split(".") if s]
    return segs[0] if segs else ""


def _classify_package_import(target: str) -> str | None:
    """``import backend.src.apps.<x>`` 整包形态：``__init__`` 再导出含非 api 来源即违规。"""
    for _sym, origin in _load_init_reexports(target).items():
        layer = _layer_of(origin)
        if layer and layer not in _PUBLIC_FACES:
            return f"顶层符号再导出（来源 {origin}，非 api/）"
    return None


def _classify_symbol_import(target: str, names: list[str] | None) -> str | None:
    """``from backend.src.apps.<x> import <names>`` 形态。

    ``names=None`` 表示无法静态解析（星号 / 括号不配对），按违规处理。
    """
    if names is None:
        return "无法静态解析的顶层符号导入（应走 api/ 或 ALLOWLIST）"
    top = _app_top_level_names(target)
    reexports = _load_init_reexports(target)
    worst: str | None = None
    for name in names:
        if name == "*":
            return "顶层符号 *（星号导入无法静态判定）"
        if name in top:
            if name in _PUBLIC_FACES:
                continue
            if name in _PRIVATE_LAYERS or name in _PERSISTENCE_SEGMENTS:
                return f"私有层/持久层模块 {name}"
            worst = worst or f"顶层模块 {name}（非 api/ 公共面）"
            continue
        origin = reexports.get(name)
        if origin is None:
            worst = worst or f"未登记顶层符号 {name}（应走 api/ 或 ALLOWLIST）"
            continue
        layer = _layer_of(origin)
        if not layer:
            worst = worst or f"顶层符号 {name} 来源不可判定"
        elif layer in _PUBLIC_FACES:
            continue
        elif layer in _PRIVATE_LAYERS or layer in _PERSISTENCE_SEGMENTS:
            return f"私有层/持久层再导出 {name}（来源 {origin}）"
        else:
            worst = worst or f"非公共面再导出 {name}（来源 {origin}）"
    return worst


def _classify_cross_app(sub: str, target: str, names: list[str] | None) -> str | None:
    """判定跨 app 引用是否越界。返回违规类别；None = 允许（走公共面）。

    ``names`` 仅用于 ``sub`` 为空的 from 导入形态（见 ``_classify_symbol_import``）；
    ``sub`` 非空时传 None 即可。
    """
    segs = [s for s in sub.split(".") if s]
    if not segs:
        return _classify_symbol_import(target, names)
    if segs[0] in _PUBLIC_FACES:
        return None  # api/ 是 app 的公共面
    for s in segs:
        if s in _PERSISTENCE_SEGMENTS:
            return "持久层"
    if any(s in _PRIVATE_LAYERS for s in segs):
        return "领域/应用层实现"
    return "非公共面（应走 api/ 或 Port）"


def _extract_import_names(src: str, pos: int) -> list[str] | None:
    """提取 ``from <module> import ...`` 的符号名（支持括号跨行与 ``as`` 别名）。

    ``pos`` = 模块路径匹配结束处（``_CROSS_IMPORT`` 第二组之后）。
    返回 None = 无法静态解析（星号 / 括号不配对 / 非 from 形态），
    调用方按违规处理（B08b：保守优先，不猜）。
    """
    rest = src[pos:]
    m = re.match(r"\s+import\s+", rest)
    if not m:
        return None
    clause = rest[m.end() :]
    if clause.lstrip().startswith("("):
        depth = 0
        end = -1
        for i, ch in enumerate(clause):
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    end = i
                    break
        if end < 0:
            return None  # 括号不配对，无法静态判定
        clause = clause[: end + 1].strip()[1:-1]
    else:
        clause = clause.split("\n", 1)[0].split("#", 1)[0]
    names: list[str] = []
    for part in clause.split(","):
        part = part.strip()
        if not part:
            continue
        if part == "*":
            return None  # 星号导入无法静态判定
        names.append(part.split(" as ")[0].strip())
    return names or None


def _scan_source(owner: str, rel: str, src: str) -> list[str]:
    """单文件跨 app 引用扫描（纯函数：元测试用合成源码直查判定能力）。"""
    violations = []
    for m in _CROSS_IMPORT.finditer(src):
        target = m.group(1)
        sub = m.group(2)
        if target == owner:
            continue
        if sub:
            kind = _classify_cross_app(sub, target, None)
        else:
            line_start = src.rfind("\n", 0, m.start()) + 1
            line_end = src.find("\n", m.end())
            line = src[line_start : len(src) if line_end < 0 else line_end]
            if line.lstrip().startswith("from"):
                kind = _classify_symbol_import(target, _extract_import_names(src, m.end()))
            else:
                kind = _classify_package_import(target)
        if kind is None:
            continue
        # ALLOWLIST 支持按 (源 app, 目标 app) 或 (源 app, 目标 app, 路径前缀) 豁免
        if (owner, target, "") in ALLOWLIST:
            continue
        prefix = ".".join([s for s in sub.split(".") if s][:1])
        if (owner, target, prefix) in ALLOWLIST:
            continue
        line_no = src[: m.start()].count("\n") + 1
        violations.append(f"[跨 app 引用·{kind}] {owner} → {target}.{sub}  ({rel}:{line_no})")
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
        violations.extend(_scan_source(owner, rel, src))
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

# 归一化：把违规项里的 `文件.py:行号` 去掉行号。
# 行号会让基线随任何一次无关编辑而失效（在下面加一行代码，上面所有条目的行号全变
# → 全部被当成"新增"）。基线一旦频繁报假阳性，就会被习惯性重写，门禁随即失效。
_LINE_NO = re.compile(r"(\.py):\d+")


def baseline_key(violation: str) -> str:
    """违规项的稳定键（不含行号），用于与基线比对。"""
    return _LINE_NO.sub(r"\1", violation)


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

    keys = sorted({baseline_key(v) for v in items})
    BASELINE_FILE.write_text(json.dumps(keys, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"基线已写入 {BASELINE_FILE.relative_to(REPO_ROOT).as_posix()}（{len(keys)} 条）")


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
    new_v = [v for v in all_v if baseline_key(v) not in baseline]

    print("═══ 架构守护门禁 ═══")
    path_new = [v for v in path_v if baseline_key(v) not in baseline]
    print(f"1. 路径推算（阻断）        : {len(path_v)} 处（新增 {len(path_new)}）")
    for v in path_new[:15]:
        print(f"   {v}")
    persist_new = [v for v in persist_v if baseline_key(v) not in baseline]
    print(f"2. 跨 app 引用边界（阻断） : {len(persist_v)} 处（新增 {len(persist_new)}）")
    for v in persist_new[:15]:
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
