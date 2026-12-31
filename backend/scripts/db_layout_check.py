"""数据文件布局校验（纯标准库，秒级）——同时供 CI / pre-commit / pytest 使用。

背景（2026-09-23 建立联邦目录时发现）
------------------------------------
顶层包迁入 ``backend/src/apps/`` 后，一批基于 ``__file__`` 推算 DB 路径的代码
静默指向了 ``backend/src/data/...``，于是**在源码树里生成了 6 个影子库**：写入
「成功」但数据从未落到真库，且不报错。这是本脚本存在的唯一理由。

单一真相点
----------
本脚本是「`.db` 该放哪」规则的**唯一实现**：

* CI（``.github/workflows/ci.yml`` 的 ``db-federation`` job）直接调用它
* husky ``pre-commit`` 直接调用它（因此必须不依赖 pytest / 项目包）
* ``backend/tests/test_db_layout_contract.py`` 从它 import，避免规则二次漂移

四条规则
--------
1. ``backend/`` 下不得出现 .db/.sqlite/.sqlite3（影子库回归防线）
2. 全仓数据库必须落在 ``data/`` 下（data_class 分层的前提）
3. ``data/db_catalog.json`` 与磁盘库集合一致（防目录腐烂）
4. 联邦目录里每个库都必须有明确 ``data_class``

规则 3 的两个跳过条件（重要，否则 CI 会误红）
--------------------------------------------
* 目录文件不存在 → 跳过：``db_catalog.json`` 被 ``.gitignore`` 排除（``*.db``
  同族），是**本机环境快照**而非仓库内容，CI 里天然不存在。
* 磁盘上一个库都没有 → 跳过：CI 是瘦检出（所有 .db 均被 gitignore），
  此时「一致性」无从比较。真正的防线是规则 1/2，它们在任何环境都生效。

临时库约定
----------
CI / 本地临时库一律写 ``data/_tmp/``。放在 ``data/`` 下才不被规则 2 拒（仓库根
不行），``_tmp`` 前缀标明它是可丢弃的、不进联邦目录。

用法::

    python backend/scripts/db_layout_check.py          # 人类可读输出
    python backend/scripts/db_layout_check.py --json   # 机器可读
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
BACKEND = REPO / "backend"
DATA = REPO / "data"
CATALOG = DATA / "db_catalog.json"

DB_EXTS = (".db", ".sqlite", ".sqlite3")
# 临时库目录：不被联邦目录收录（可丢弃）
TMP_DIRS = {"_tmp"}
SKIP_DIRS = {"node_modules", ".git", "__pycache__", "htmlcov", ".pytest_cache"}
# 备份目录：**有意**放在 data/ 之外（ADR-046）。
# 理由：备份库若落在 data/ 下，会被规则 4（每个库必须有 data_class）判为未归类，
# 也会被联邦目录当成"真实业务库"收录——而它是可丢弃的产物。
# 因此备份目录必须在规则 2（全库集中在 data/）中被排除，且不被规则 3 收录。
#
# 2026-10-11 增补 `.db_backups`：db_snapshot.py 的**默认**备份根就是
# `data/.db_backups/`（未显式传 --target 时），此前不在本名单内，导致
# 「按铁律先备份」这个动作本身会让门禁变红（规则 3 报几十条"目录漏记"）——
# 越合规的操作反而被拦，属自相矛盾。备份产物本就与真实业务库无关，
# 与 backups/_backups 同性质，故一并豁免。
BACKUP_DIRS = {"backups", "_backups", ".db_backups"}


def find_dbs(root: Path, include_tmp: bool = False) -> list[Path]:
    """遍历 ``root`` 收集数据库文件。

    Args:
        root: 遍历根。
        include_tmp: 是否包含 ``_tmp`` 临时库目录。默认排除——它们不进联邦目录。
    """
    found: list[Path] = []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in SKIP_DIRS and d not in BACKUP_DIRS and (include_tmp or d not in TMP_DIRS)]
        for f in fn:
            if f.endswith(DB_EXTS):
                found.append(Path(dp) / f)
    return sorted(found)


def check_backend_clean() -> list[str]:
    """规则 1：源码树内不得残留数据文件。返回违规的相对路径列表。"""
    return [p.relative_to(REPO).as_posix() for p in find_dbs(BACKEND)]


def check_all_under_data() -> list[str]:
    """规则 2：全仓数据库必须集中在 ``data/`` 下。返回违规列表。"""
    return [p.relative_to(REPO).as_posix() for p in find_dbs(REPO) if not p.is_relative_to(DATA)]


def check_catalog_matches_disk() -> tuple[list[str], list[str], str]:
    """规则 3：目录 vs 磁盘。返回 ``(missing, stale, skip_reason)``。

    ``missing`` = 磁盘有、目录没记；``stale`` = 目录记了、磁盘没有。
    ``skip_reason`` 非空表示本次跳过（不算失败）。
    """
    if not CATALOG.exists():
        return [], [], "联邦目录未生成（本机快照，不入仓）"

    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    recorded = {e["path"] for e in catalog["databases"]}
    on_disk = {p.relative_to(REPO).as_posix() for p in find_dbs(REPO)}

    if not on_disk:
        return [], [], "磁盘上无数据库（CI 瘦检出），跳过一致性比对"

    missing = sorted(on_disk - recorded)
    stale = sorted(recorded - on_disk)
    return missing, stale, ""


def check_catalog_classified() -> tuple[list[str], str]:
    """规则 4：每个库都必须有明确 ``data_class``。返回 ``(unknown, skip_reason)``。"""
    if not CATALOG.exists():
        return [], "联邦目录未生成（本机快照，不入仓）"

    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    unknown = [e["path"] for e in catalog["databases"] if e["data_class"] == "unknown"]
    return unknown, ""


# ── 禁写表（ADR-057 D1 Step 3）───────────────────────────────────────────────
# 回测写入已收敛到 backtest_history；quant_backtests 是**归档禁写表**
# （A6 已清 0 行，D3 已封写端点，2026-12-31 起仓储写方法物理封死）。
# 本规则防的是「夹具再生」：任何绕过门禁的写入都会让该表重新出现行。
FORBIDDEN_WRITE_TABLES: dict[str, set[str]] = {
    "app/unified": {"quant_backtests"},
}


def check_forbidden_write_tables() -> list[str]:
    """禁写表必须保持 0 行；出现行即视为夹具再生 → 阻断。"""
    offenders: list[str] = []
    for db_key, tables in FORBIDDEN_WRITE_TABLES.items():
        db_path = DATA / f"{db_key}.db"
        if not db_path.is_file():
            continue
        try:
            conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
        except sqlite3.Error:
            continue
        try:
            existing = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            for table in sorted(tables):
                if table not in existing:
                    continue
                count = conn.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
                if count:
                    offenders.append(f"{db_key}.{table} 有 {count} 行（禁写表应为 0 行 → 夹具再生）")
        except sqlite3.Error as exc:
            offenders.append(f"{db_key} 读取失败：{exc}")
        finally:
            conn.close()
    return offenders


def run_all() -> dict:
    """跑全部四条规则，返回结果字典（``ok`` 为 False 表示应阻断）。"""
    in_backend = check_backend_clean()
    outside_data = check_all_under_data()
    missing, stale, cat_skip = check_catalog_matches_disk()
    unknown, cls_skip = check_catalog_classified()
    forbidden_rows = check_forbidden_write_tables()

    violations: list[str] = []
    if in_backend:
        violations.append(f"backend/ 下发现 {len(in_backend)} 个库（影子库回归）")
    if outside_data:
        violations.append(f"{len(outside_data)} 个库不在 data/ 下")
    if missing:
        violations.append(f"联邦目录漏记 {len(missing)} 个库")
    if stale:
        violations.append(f"联邦目录含 {len(stale)} 个已不存在的库")
    if unknown:
        violations.append(f"{len(unknown)} 个库未归类 data_class")
    if forbidden_rows:
        violations.append(f"{len(forbidden_rows)} 个禁写表出现行（夹具再生）")

    return {
        "ok": not violations,
        "violations": violations,
        "rules": {
            "no_db_in_backend_src": {
                "ok": not in_backend,
                "offenders": in_backend,
                "skipped": "",
            },
            "all_dbs_under_data": {
                "ok": not outside_data,
                "offenders": outside_data,
                "skipped": "",
            },
            "catalog_matches_disk": {
                "ok": not (missing or stale),
                "missing": missing,
                "stale": stale,
                "skipped": cat_skip,
            },
            "catalog_classified": {
                "ok": not unknown,
                "unknown": unknown,
                "skipped": cls_skip,
            },
            "forbidden_write_tables": {
                "ok": not forbidden_rows,
                "offenders": forbidden_rows,
                "skipped": "",
            },
        },
    }


def _force_utf8_console() -> None:
    """Windows GBK 控制台下 print("✅") 会抛 UnicodeEncodeError，导致 exit 1 的假失败。

    本脚本会被 husky pre-commit 调用，而 hook 进程不继承调用方的 PYTHONIOENCODING，
    因此在脚本自身统一强制 UTF-8 输出，而不是依赖外部环境。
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
    ap = argparse.ArgumentParser(description="数据文件布局校验")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()

    result = run_all()

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["ok"] else 1

    print("═" * 60)
    print(" 数据布局校验")
    print("═" * 60)
    labels = {
        "no_db_in_backend_src": "1. backend/ 下无 .db",
        "all_dbs_under_data": "2. 全部库集中在 data/",
        "catalog_matches_disk": "3. 联邦目录与磁盘一致",
        "catalog_classified": "4. 每个库已归类 data_class",
        "forbidden_write_tables": "5. 禁写表保持 0 行",
    }
    for key, label in labels.items():
        r = result["rules"][key]
        if r["skipped"]:
            print(f"  {label:28s} ⏭  {r['skipped']}")
        else:
            print(f"  {label:28s} {'✅' if r['ok'] else '❌'}")

    print()
    if result["ok"]:
        print("✅ 通过")
        return 0

    print("❌ 阻断：")
    for v in result["violations"]:
        print(f"  · {v}")
    for p in result["rules"]["no_db_in_backend_src"]["offenders"][:20]:
        print(f"    backend/ 内: {p}")
    for p in result["rules"]["all_dbs_under_data"]["offenders"][:20]:
        print(f"    data/ 外: {p}")
    for p in result["rules"]["catalog_matches_disk"]["missing"][:20]:
        print(f"    目录漏记: {p}  → 重跑 scan_db_catalog.py")
    for p in result["rules"]["catalog_matches_disk"]["stale"][:20]:
        print(f"    目录含已不存在: {p}  → 重跑 scan_db_catalog.py")
    for p in result["rules"]["catalog_classified"]["unknown"][:20]:
        print(f"    未归类: {p}  → 补 scan_db_catalog.classify()")
    for p in result["rules"]["forbidden_write_tables"]["offenders"][:20]:
        print(f"    禁写表有行: {p}  → 按 ADR-052 归档流程清理（不要直接写该表）")
    return 1


if __name__ == "__main__":
    sys.exit(main())
