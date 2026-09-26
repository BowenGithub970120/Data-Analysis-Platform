#!/usr/bin/env python3
"""后端架构门禁（B05/B06/B07/H02）—— 照抄 frontend_gate.mjs 已被验证的治理模式。

为什么是"照抄"：frontend_gate.mjs 在本项目已经把 4 项违规从 19 降到 0、基线为空，
是全国最大 .vue = 979 行的真实成果。后端缺的正是同款门禁，照抄成本最低、认知负担最小。

四条规则（全部"基线只减不增"）：
  1. GiantFile  生产 .py > 800 行            —— 现状 45 个进基线
  2. RawSQL     domain/application 层裸 sqlite3.connect —— 持久层不得上浮
  3. DDL        非 migrations/ 出现 CREATE/ALTER/DROP TABLE —— 现状 214 处进基线
  4. Commit     非 UoW / 非 migration 的 .commit()       —— 现状 542 处进基线

设计要点（单人项目，别让门禁本身成为负担）：
  - 基线文件入仓，CI 校验 diff **只允许减少**；新增违规一律阻断。
  - `--write-baseline` 是逃生口，但写入后必须在 PR/commit 里说明理由。
  - 失败信息必须给出"怎么修"，不能只报"违规 X 处"。
  - 维护成本 > 2 小时/月的机制会被绕过然后失效，所以只有 4 条规则、一条命令。

用法：
  python backend/scripts/backend_gate.py              # 校验（CI / pre-commit）
  python backend/scripts/backend_gate.py --strict     # 忽略基线，报告全部违规
  python backend/scripts/backend_gate.py --write-baseline   # 冻结当前违规为基线
  python backend/scripts/backend_gate.py --json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
BACKEND = REPO / "backend"
SRC = BACKEND / "src"
BASELINE_FILE = Path(__file__).resolve().parent / "gate_baseline.json"

SKIP_DIRS = {
    "node_modules",
    ".git",
    "__pycache__",
    "htmlcov",
    ".pytest_cache",
    "migrations",  # 迁移脚本是唯一允许出现 DDL 的地方（ADR-036）
}

MAX_LINES = 800

# 规则 2：这些层出现裸 sqlite3.connect 即违规（持久层不得上浮到领域/应用层）
RAWSQL_FORBIDDEN_LAYERS = ("domain", "application")

DDL_RE = re.compile(r"\b(CREATE|ALTER|DROP)\s+(TABLE|INDEX)\b", re.IGNORECASE)
RAWSQL_RE = re.compile(r"\bsqlite3\.connect\s*\(")
COMMIT_RE = re.compile(r"\.commit\s*\(")


def _force_utf8_console() -> None:
    """Windows GBK 控制台下 print 中文/emoji 会抛 UnicodeEncodeError。"""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8")
            except (ValueError, OSError):
                pass


def iter_py(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.py") if not any(part in SKIP_DIRS for part in p.parts))


def rel(p: Path) -> str:
    return p.relative_to(REPO).as_posix()


def is_production(p: Path) -> bool:
    """排除测试与一次性脚本。"""
    parts = set(p.parts)
    name = p.name
    if name.startswith("test_") or name.endswith("_test.py") or "tests" in parts:
        return False
    if p.parent.name == "scripts" and p.is_relative_to(BACKEND / "scripts"):
        return False
    return True


def read_text(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def code_lines(p: Path):
    """只产出 docs 之外的代码行 ``(行号, 内容)``。

    为什么需要：docstring 里的示例代码（例如 ``conn.commit()``、
    ``CREATE TABLE ...``）会被逐行正则误判为违规。误报堆积的直接后果是
    大家习惯性 ``--write-baseline`` 洗基线，门禁随后失效 —— 这比漏报更危险。
    这里用极简的三引号状态机把文档字符串排除掉（不追求 AST 级准确，
    只求把误报压到 0，且实现足够简单到不会自己成为 bug 源）。
    """
    in_doc: str | None = None
    for lineno, line in enumerate(read_text(p).splitlines(), 1):
        stripped = line.strip()
        if in_doc is None:
            if stripped.startswith(('"""', "'''")):
                quote = stripped[:3]
                # 单行 docstring：起止都在同一行
                if stripped.count(quote) >= 2:
                    continue
                in_doc = quote
                continue
            yield lineno, line
        else:
            if in_doc in stripped:
                in_doc = None
            continue


def check_giant_files(files: list[Path]) -> list[str]:
    """规则 1：生产 .py 超过 MAX_LINES 行。"""
    out = []
    for p in files:
        if not is_production(p):
            continue
        n = len(read_text(p).splitlines())
        if n > MAX_LINES:
            out.append(f"{rel(p)}:{n}")
    return sorted(out)


def check_raw_sql(files: list[Path]) -> list[str]:
    """规则 2：domain / application 层出现裸 sqlite3.connect。"""
    out = []
    for p in files:
        if not is_production(p):
            continue
        if not any(layer in p.parts for layer in RAWSQL_FORBIDDEN_LAYERS):
            continue
        for i, line in code_lines(p):
            if RAWSQL_RE.search(line):
                out.append(f"{rel(p)}:{i}")
    return sorted(out)


def check_ddl(files: list[Path]) -> list[str]:
    """规则 3：非 migrations/ 出现 DDL。ADR-036：建表权收归 migrations/。"""
    out = []
    for p in files:
        if not is_production(p):
            continue
        for i, line in code_lines(p):
            if DDL_RE.search(line) and not line.strip().startswith("#"):
                out.append(f"{rel(p)}:{i}")
    return sorted(out)


def check_commit(files: list[Path]) -> list[str]:
    """规则 4：非 UoW / 非 migration 的 .commit()。ADR-037：事务边界上移。"""
    allow_name = {"unit_of_work.py", "uow.py", "migration", "migrate"}
    out = []
    for p in files:
        if not is_production(p):
            continue
        if any(a in p.name for a in allow_name) or "migrations" in p.parts:
            continue
        for i, line in code_lines(p):
            if COMMIT_RE.search(line):
                # `super().commit()` 是**委派**，不是新开启一个事务边界
                # （典型场景：连接包装器，如 shared/core/sqlite_instrumentation.py）。
                # 不计入违规 —— 否则会逼着人往基线里加白，反而稀释这条规则的信号。
                if "super().commit" in line.replace(" ", ""):
                    continue
                out.append(f"{rel(p)}:{i}")
    return sorted(out)


RULES = [
    ("GiantFile", f"生产 .py > {MAX_LINES} 行", check_giant_files, "拆分为 barrel 或多个模块"),
    ("RawSQL", "domain/application 层裸 sqlite3.connect", check_raw_sql, "改为依赖注入的 repository / Port"),
    ("DDL", "非 migrations/ 出现 CREATE/ALTER/DROP TABLE", check_ddl, "建表语句迁到 migrations/<db>/NNNN_*.sql"),
    ("Commit", "非 UoW / 非 migration 的 .commit()", check_commit, "事务边界上移到 application service（ADR-037）"),
]


def main() -> int:
    _force_utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--write-baseline", action="store_true", help="冻结当前违规为基线")
    ap.add_argument("--strict", action="store_true", help="忽略基线，报告全部违规")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    files = iter_py(SRC)
    results = {key: fn(files) for key, _, fn, _ in RULES}

    if args.write_baseline:
        payload = {
            "note": "基线只减不增。写入新基线必须在 commit message 里说明理由。",
            "generated_at": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
            "rules": {key: results[key] for key, _, _, _ in RULES},
        }
        BASELINE_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"基线已写入 {rel(BASELINE_FILE)}")
        for key, _, _, _ in RULES:
            print(f"  {key}: {len(results[key])} 条")
        return 0

    baseline: dict[str, list[str]] = {}
    if BASELINE_FILE.exists():
        baseline = json.loads(BASELINE_FILE.read_text(encoding="utf-8")).get("rules", {})

    if args.json:
        payload = {
            key: {
                "total": len(results[key]),
                "new": sorted(set(results[key]) - set(baseline.get(key, []))),
                "fixed": sorted(set(baseline.get(key, [])) - set(results[key])),
            }
            for key, _, _, _ in RULES
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0 if all(not v["new"] for v in payload.values()) else 1

    print("═" * 72)
    print(" 后端架构门禁")
    print("═" * 72)

    blocking: list[tuple[str, list[str], str]] = []
    for key, desc, _, fix_hint in RULES:
        base = set(baseline.get(key, []))
        cur = set(results[key])
        new = sorted(cur - base)
        fixed = len(base - cur)
        flag = "✅" if not new else "❌"
        extra = f"（本次已修 {fixed}）" if fixed else ""
        print(f"  {flag} {key:10s} 存量 {len(cur):4d}  新增 {len(new):3d}  {desc}{extra}")
        if new:
            blocking.append((key, new, fix_hint))

    print()
    if not blocking:
        print("✅ 通过（无新增违规）")
        return 0

    print("❌ 阻断：出现基线之外的新违规")
    for key, items, fix_hint in blocking:
        print(f"\n  [{key}] {len(items)} 处 —— 修法：{fix_hint}")
        for item in items[:15]:
            print(f"      {item}")
        if len(items) > 15:
            print(f"      … 另有 {len(items) - 15} 处")
    print("\n  若确属有意且不可避免：python backend/scripts/backend_gate.py --write-baseline")
    print("  （并在 commit message 写明理由；基线只应减少，不应增长）")
    return 1


if __name__ == "__main__":
    sys.exit(main())
