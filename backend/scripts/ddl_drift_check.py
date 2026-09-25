"""DDL 漂移检查：生产代码里的建表语句，必须与它所服务库的真实列集一致。

背景
----
同一张表可能在多个模块里各写一份 ``CREATE TABLE IF NOT EXISTS``。SQLite 的语义是
**谁先跑谁定 schema**，后来的那句静默变成空操作 —— 于是「读侧兜底 DDL」少几列、
或两个仓储各建一份不同结构，都不会报错，直到某次 INSERT 命中缺失的列：

    sqlite3.OperationalError: table pasture_spei has no column named water_balance

这类缺陷有个共同特征：**在本机永远不暴露**（表早就建好了），只在全新部署
（CI / 新机器 / 空库）上炸。ADR-034 记的 `operation_logs` 双 DDL 冲突即此。

本脚本做什么
------------
1. 扫 ``backend/**/*.py`` 里全部 ``CREATE TABLE``（跳过测试与缓存）；
2. 读受审库的真实列集（只读，不建表、不写库）；
3. 逐条比对：某表若在受审库里已存在，则**每一份**声明它的 DDL 的列集都必须与该库一致；
4. 不一致 → 失败（除非在 ``ALLOWLIST`` 里且有书面理由）。

受审范围
--------
只审已经过人工核对的库（见 ``AUDITED_DB_GLOBS``）。爬虫自有的多库同名表
（``prices`` / ``products`` 在 5 个 crawler 库里有不同形状）尚未治理，**故意不在
范围内** —— 宁可范围小但结论可信，也不要为了覆盖广而塞满白名单。

用法::

    python backend/scripts/ddl_drift_check.py            # 检查（退出码 0/1）
    python backend/scripts/ddl_drift_check.py --verbose  # 附带通过项详情
"""

from __future__ import annotations

import re
import sqlite3
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND = PROJECT_ROOT / "backend"

# 受审库（相对仓库根）。加库之前请先人工核对该库的表结构归属。
AUDITED_DB_GLOBS: tuple[str, ...] = (
    "data/app/logs.db",
    "data/app/unified.db",
    "data/cattle_global/*.db",
)

# 白名单：``(相对路径, 表名) -> 理由``。只允许「有意的多形态」，
# 不允许拿它掩盖「忘了对齐」——加条目必须在 ADR 或报告里留下记录。
ALLOWLIST: dict[tuple[str, str], str] = {
    (
        "backend/src/apps/crawler/cattle_global/infrastructure/adapters/usda_ams_lmr.py",
        "ams_lmr_boxed_beef_cuts",
    ): "引导表 V1（无 section_slug）→ 随后 _migrate_cuts_dimension 在线升级到 V2，两段均为有意设计",
}

CREATE_RE = re.compile(
    # 结尾用 lookahead（不消费终止符）——否则 `"""` 会落进 group(0)，
    # 交给 sqlite 解析时报 `unrecognized token: """""`（踩过）。
    r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[\"'`]?(\w+)[\"'`]?\s*\((.*?)\)\s*"
    r"(?=\"\"\"|'''|;|$)",
    re.S | re.I,
)
CONSTRAINT_RE = re.compile(r"(?i)^(PRIMARY|UNIQUE|FOREIGN|CHECK|CONSTRAINT)\b")
SKIP_DIRS = {"__pycache__", "node_modules", ".venv"}


# ── 解析 ────────────────────────────────────────────────────────────────────


def columns_via_sqlite(ddl: str) -> list[str] | None:
    """让 SQLite 自己解析 DDL，返回真实列名；解析不了返回 ``None``。

    在内存库上执行 —— 不碰任何真实库。动态拼出来的 DDL（``{cols}`` 之类）
    会在这里自然失败，于是被归入「无法静态比对」而不是误报为漂移。

    为什么不用正则抽列名：试过。``.format()`` / f-string 模板会被抽出
    ``r[1`` / ``?`` 这种垃圾 token，报出一堆假漂移（实测 10 条里有 2 条全是假的）。
    """
    match = re.match(
        r"\s*CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[\"'`]?(\w+)",
        ddl,
        re.I,
    )
    if not match:
        return None
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute(ddl)
        return [c[1] for c in conn.execute(f'PRAGMA table_info("{match.group(1)}")')]
    except sqlite3.Error:
        return None
    finally:
        conn.close()


def _is_test(path: Path) -> bool:
    posix = path.as_posix()
    return (
        "/tests/" in posix
        or path.name.startswith("test_")
        or path.name == "conftest.py"
        or any(part in SKIP_DIRS for part in path.parts)
    )


def collect_ddl_sites() -> tuple[dict[str, list[tuple[str, int, list[str]]]], int]:
    """``({表名: [(相对路径, 行号, 列名), ...]}, 动态 DDL 条数)``"""
    sites: dict[str, list[tuple[str, int, list[str]]]] = {}
    dynamic = 0
    for py in sorted(BACKEND.rglob("*.py")):
        if _is_test(py):
            continue
        try:
            text = py.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError):
            continue
        for m in CREATE_RE.finditer(text):
            line = text[: m.start()].count("\n") + 1
            rel = py.relative_to(PROJECT_ROOT).as_posix()
            raw = m.group(0)
            cols = columns_via_sqlite(raw)
            if cols is None:
                dynamic += 1
                continue
            sites.setdefault(m.group(1), []).append((rel, line, cols))
    return sites, dynamic


def collect_live_schemas() -> tuple[dict[str, list[list[str]]], int]:
    """``({表名: [该表在各受审库中的列集, ...]}, 实际读到的库数)``"""
    live: dict[str, list[list[str]]] = {}
    seen: set[tuple[str, tuple[str, ...]]] = set()
    db_count = 0
    for pattern in AUDITED_DB_GLOBS:
        for db in sorted(PROJECT_ROOT.glob(pattern)):
            if db.stat().st_size == 0:
                continue
            try:
                conn = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
            except sqlite3.Error:
                continue
            db_count += 1
            try:
                rows = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                ).fetchall()
                for (name,) in rows:
                    cols = [c[1] for c in conn.execute(f'PRAGMA table_info("{name}")')]
                    key = (name, tuple(cols))
                    if key in seen:
                        continue
                    seen.add(key)
                    live.setdefault(name, []).append(cols)
            except sqlite3.Error:
                continue
            finally:
                conn.close()
    return live, db_count


# ── 检查 ────────────────────────────────────────────────────────────────────


def check() -> dict[str, object]:
    sites, dynamic = collect_ddl_sites()
    live, db_count = collect_live_schemas()

    # 没有受审库就无从比对。这必须**显式**报出来 —— 否则「0 处可比对」会伪装成
    # 绿灯，而这正是本脚本要防的那类问题（参考 CI 瘦检出：data/ 被 gitignore）。
    skip_reason = ""
    if db_count == 0:
        skip_reason = "未找到受审库（data/ 下无 .db：CI 瘦检出或 data/ 被 gitignore）—— 无从比对"

    violations: list[str] = []
    allowed: list[str] = []
    order_only: list[str] = []
    stale: list[str] = []
    checked = 0

    for table, entries in sorted(sites.items()):
        live_shapes = live.get(table)
        if not live_shapes:
            continue  # 受审库里还没有这张表：无法判断目标形态，跳过
        for path, line, cols in entries:
            if (path, table) in ALLOWLIST:
                allowed.append(f"{table} @ {path}:{line} —— {ALLOWLIST[(path, table)]}")
                continue
            checked += 1
            if cols in live_shapes:
                continue
            # 列集相同但顺序不同：不失败（SQLite 只在位置取值时才受影响），单独提示
            if any(set(cols) == set(shape) for shape in live_shapes):
                order_only.append(f"{table} @ {path}:{line}（列序与库不一致，集合相同）")
                continue
            ref = min(live_shapes, key=lambda s: len(set(s) ^ set(cols)))
            missing = [c for c in ref if c not in cols]
            extra = [c for c in cols if c not in ref]
            detail = []
            if missing:
                detail.append(f"少 {len(missing)} 列 {missing}")
            if extra:
                detail.append(f"多 {len(extra)} 列 {extra}")
            violations.append(
                f"{table} @ {path}:{line} —— {'；'.join(detail) or '列集不一致'}（库内实际 {len(ref)} 列）"
            )

    # 反向：白名单条目若已不复存在，说明该清理（避免白名单腐化成僵尸）
    known = {(p, t) for t, entries in sites.items() for p, _, _ in entries}
    for key, reason in ALLOWLIST.items():
        if key not in known:
            stale.append(f"{key[1]} @ {key[0]} —— 白名单条目已失效，请删除（{reason}）")

    ok = not violations and not stale and not skip_reason
    return {
        "ok": ok,
        "checked": checked,
        "tables": len(sites),
        "dynamic": dynamic,
        "db_count": db_count,
        "skip_reason": skip_reason,
        "violations": violations,
        "allowed": allowed,
        "order_only": order_only,
        "stale_allowlist": stale,
    }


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


def main(argv: list[str]) -> int:
    _force_utf8_console()
    verbose = "--verbose" in argv
    result = check()

    print("═" * 72)
    print(" DDL 漂移检查（生产代码建表 vs 受审库真实列集）")
    print("═" * 72)
    print(f"  声明建表：{result['tables']} 张表  受审库：{result['db_count']} 个  可比对：{result['checked']} 处")
    if result["dynamic"]:
        print(f"  （另有 {result['dynamic']} 条动态拼接的 DDL 无法静态比对，已跳过）")
    if result["skip_reason"]:
        print(f"\n  ⏭  {result['skip_reason']}")
        print("     这不是通过 —— 是没法检查。请在有 data/ 的环境（本地 / 完整检出）运行。")
        return 0
    print()

    if result["allowed"]:
        print(f"  ⏭  白名单（有意的多形态）：{len(result['allowed'])} 处")
        if verbose:
            for item in result["allowed"]:
                print(f"       {item}")
    if result["order_only"]:
        print(f"  ⚠️  列序差异（不失败，建议对齐）：{len(result['order_only'])} 处")
        for item in result["order_only"]:
            print(f"       {item}")

    if result["violations"]:
        print(f"\n  ❌ 列集漂移：{len(result['violations'])} 处")
        for item in result["violations"]:
            print(f"       {item}")
        print("\n  修法：让读取侧兜底 DDL 与写入侧权威 DDL 逐列一致（宁多勿少，纯加法安全）")
    if result["stale_allowlist"]:
        print(f"\n  ❌ 失效的白名单条目：{len(result['stale_allowlist'])} 处")
        for item in result["stale_allowlist"]:
            print(f"       {item}")

    print()
    print(f"  结果：{'✅ 通过' if result['ok'] else '❌ 失败'}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
