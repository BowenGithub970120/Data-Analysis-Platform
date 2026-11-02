#!/usr/bin/env python3
"""预置策略库一次性导入（策略体系统一 · 形态 B：DB 为唯一真源）。

把 ``backtrader_engine/strategies/library/`` 下的预置策略目录导入
``data/app/unified.db`` 的 ``quant_strategies`` 表，标记为
``owner_scope='system'`` / ``origin='library'``。

**id 沿用原目录名**（如 ``122_sma_hold``）—— ``DEFAULT_BACKTEST_PARAMS.strategy``、
``quant_backtests.strategy_id`` 等既有引用都按目录名寻址，改 ID 会让历史数据失联。

## 安全姿态

- **默认 dry-run**，只有 ``--apply`` 才写库（与 ``backend/scripts/migrate.py`` 同惯例）。
- **幂等**：按 id upsert；只更新 ``system``+``library`` 行，**绝不触碰用户策略**。
- **不覆盖用户数据**：若某个 id 已存在且不是 ``system``+``library`` 行（说明用户占用了
  同 id），跳过并计入 conflicts，不写入。
- **不迁移内置注册表**：``STRATEGY_REGISTRY`` 里的内置策略（MACross / RSI 等）源码是
  包内相对导入（``from .base import``），存进 DB 也无法被 ``compile_user_strategy`` 执行，
  故真源仍留在代码里（列表中以 ``origin='builtin'`` 只读展示）。

    python backend/scripts/import_library_strategies.py            # 空跑预览
    python backend/scripts/import_library_strategies.py --apply    # 真正写库
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.src.apps.backtrader_engine.strategies.library_loader import (  # noqa: E402
    discover_library_strategies,
    get_library_strategy_code,
)
from backend.src.shared.core.paths import DATA_DIR  # noqa: E402

#: system 行不属于任何用户，用一个不会被真实 user_id 撞上的哨兵值。
SYSTEM_USER_ID = "__system__"

#: 预置策略的生命周期状态。
#:
#: ⚠️ 2026-11-02 修正：原先此处是 ``"ready_for_backtest"``，那是**前端自造的词**，
#:: 后端状态机（``StrategyService._PROMOTE_TRANSITIONS`` / ``StrategyStatus`` 枚举）
#: 里根本没有这个状态。写进 DB 后，这些行落在任何迁移表的允许来源之外 →
#: 永远无法被 ``/promote`` 推进（且 121 条预置策略全部命中）。
#:
#: 现统一使用后端状态机的合法值：预置策略未经用户回测，生命周期处于 ``draft``。
SYSTEM_STATUS = "draft"

#: 目标库（与 ORM 默认库一致）。
DB_PATH = DATA_DIR / "app" / "unified.db"


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def build_rows() -> tuple[list[dict[str, Any]], int]:
    """扫描 library/ 构建待导入行。返回 (行列表, 扫描到的目录数)。"""
    registry = discover_library_strategies()
    rows: list[dict[str, Any]] = []

    for key, info in sorted(registry.items()):
        # 与 get_library_strategy_list 同口径：只导入可运行的策略
        if info.get("class") is None:
            continue

        code = get_library_strategy_code(key)
        if not code:
            src = info.get("source")
            if src and Path(src).exists():
                code = Path(src).read_text(encoding="utf-8", errors="ignore")

        rows.append(
            {
                "id": key,
                "user_id": SYSTEM_USER_ID,
                "name": info.get("name") or key,
                "description": info.get("description") or "",
                "code": code or "",
                "params": json.dumps(info.get("params") or [], ensure_ascii=False),
                "asset_class": "stock",
                "status": SYSTEM_STATUS,
                "tags": json.dumps(["预置"], ensure_ascii=False),
                "category": info.get("category") or "",
                "asset_scope": info.get("asset_scope") or "general",
                "requires_special_data": 1 if info.get("requires_special_data") else 0,
                "data_profile": info.get("data_profile") or "ohlcv",
                # ── DB 单一真源的完整元数据（2026-11-02 补齐）────────────────
                # README 原文入库，运行时端点不再回读文件系统。
                "readme": info.get("readme") or "",
                # 运行时类型：standard / signal_adapter / demo_strategy / ...
                "runtime_type": info.get("runtime_type") or "standard",
                # 回测所需行情列（JSON 数组文本），供前端做数据列校验。
                "required_columns": json.dumps(info.get("required_columns") or [], ensure_ascii=False),
                # 作者署名（config.yaml 的 strategy.author）。
                "author": info.get("author") or "",
                "owner_scope": "system",
                "origin": "library",
                "source_ref": str(info.get("source") or key),
            }
        )

    return rows, len(registry)


def read_existing() -> dict[str, tuple[str, str]]:
    """只读现有行：id -> (owner_scope, origin)。库/表不存在时返回空。"""
    if not DB_PATH.exists():
        return {}
    try:
        conn = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)
    except sqlite3.Error:
        return {}
    try:
        cur = conn.execute("SELECT id, owner_scope, origin FROM quant_strategies")
        return {row[0]: (row[1] or "", row[2] or "") for row in cur}
    except sqlite3.Error:
        # 表不存在，或还没补上 owner_scope/origin 列（init_db 尚未跑过）
        return {}
    finally:
        conn.close()


def classify(rows: list[dict[str, Any]], existing: dict[str, tuple[str, str]]) -> dict[str, list[str]]:
    """把每行归类为 create / update / conflict。"""
    result: dict[str, list[str]] = {"create": [], "update": [], "conflict": []}
    for r in rows:
        key = r["id"]
        cur = existing.get(key)
        if cur is None:
            result["create"].append(key)
        elif cur == ("system", "library"):
            result["update"].append(key)
        else:
            # 用户占用了同 id/同来源的行 —— 绝不覆盖
            result["conflict"].append(key)
    return result


def apply_rows(rows: list[dict[str, Any]], planned: dict[str, list[str]]) -> tuple[int, int]:
    """写库：先 init_db 补齐新列，再按 id upsert。返回 (新增数, 更新数)。"""
    from backend.src.db.engine import SessionLocal, init_db
    from backend.src.db.models.strategy import Strategy

    init_db()  # 幂等：create_all + 补齐缺失列（owner_scope/origin/... ）

    created = updated = 0
    now = _now()
    with SessionLocal() as db:
        for r in rows:
            key = r["id"]
            if key in planned["conflict"]:
                continue
            obj = db.get(Strategy, key)
            if obj is None:
                db.add(Strategy(**r, created_at=now, updated_at=now))
                created += 1
            else:
                for field, value in r.items():
                    setattr(obj, field, value)
                obj.updated_at = now
                updated += 1
        db.commit()
    return created, updated


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="预置策略库导入（默认 dry-run）")
    ap.add_argument("--apply", action="store_true", help="真正写库（不加此参数只空跑）")
    args = ap.parse_args(argv)

    rows, scanned = build_rows()
    existing = read_existing()
    planned = classify(rows, existing)

    print("=" * 72)
    print(f" 预置策略导入 —— {'执行（--apply）' if args.apply else '空跑（dry-run，不写库）'}")
    print("=" * 72)
    print(f" 库目录扫描：{scanned} 个   可导入：{len(rows)} 个")
    print(f" 目标库：{DB_PATH}   现有行：{len(existing)}")
    print(f"  新增 {len(planned['create'])}   更新 {len(planned['update'])}   冲突(跳过) {len(planned['conflict'])}")

    if planned["conflict"]:
        print(f"\n ⚠️  以下 id 已被非预置行占用，将跳过不覆盖：{planned['conflict']}")

    if not rows:
        print("\n 没有可导入的策略（library/ 为空或全部不可运行）。")
        return 1

    print("\n 新增示例：")
    for r in rows[:5]:
        if r["id"] in planned["create"]:
            print(f"   + {r['id']:<24} {r['name']:<20} category={r['category']:<8} code={len(r['code'])}B")

    if not args.apply:
        print("\n （空跑结束，未写入任何内容。确认无误后加 --apply 执行。）")
        return 0

    created, updated = apply_rows(rows, planned)
    skipped = len(planned["conflict"])
    print(f"\n ✅ 导入完成：新增 {created}   更新 {updated}   跳过 {skipped}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
