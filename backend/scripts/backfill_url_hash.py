"""
URL 历史回填迁移脚本（T5）
=====================================

Usage:
    cd C:\\Users\\Scarcity\\Desktop\\Data-analysis
    python backend/scripts/backfill_url_hash.py

功能：
    连接 data/crawler/industry_news.db，对 articles 表所有行：
      1) 重新计算 normalize_url(url) 后的 MD5，回写 url_hash 字段。
      2) 冲突处理：若「同一规范化 URL」对应多行不同原始 URL（新 url_hash 冲突），
         保留最早的一行（id 最小）作为主行；其余行标记 is_junk=1。
         为避免 url_hash UNIQUE 约束冲突，被标记为 junk 的重复行其 url_hash
         会写入 new_hash + "_dup{id}" 的去歧值（junk 行已被 is_junk=0 查询过滤，
         不影响业务）。
      3) 输出统计：处理行数 / 合并重复数 / 保留行数。

注意：
    - 该脚本「只写文件、不自动执行」。请在备份数据库后手动运行。
    - normalize_url 直接复用自
      backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.__init__
      （与 get_url_hash / DuplicateFilterPipeline 去重 key 同源）。
    - 采用两阶段更新（先全部置为 tmp_{id} 解除 UNIQUE 占用，再写入最终值），
      避免「旧 url_hash 仍占据待写入值」导致的 UNIQUE 冲突。
"""

from __future__ import annotations

import hashlib
import sqlite3
import sys
from pathlib import Path

# ─────────────────────────────────────────────
# 路径与依赖引导
# ─────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parents[2]  # backend/scripts -> 项目根
DB_PATH = PROJECT_ROOT / "data" / "crawler" / "industry_news.db"

# 复用项目内的 normalize_url（与生产去重逻辑同源）
sys.path.insert(0, str(PROJECT_ROOT))

try:
    from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules import (
        normalize_url,
    )
except Exception as exc:  # pragma: no cover - 环境兜底
    print(f"[WARN] 无法 import normalize_url，回退到内置副本: {exc}")

    def normalize_url(url: str) -> str:  # type: ignore[misc]
        """normalize_url 的内置副本（与项目 __init__.py 保持一致，仅作兜底）。"""
        from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

        parsed = urlparse((url or "").strip())
        scheme = parsed.scheme.lower()
        netloc = parsed.netloc.lower()
        query = urlencode([(k, v) for k, v in parse_qsl(parsed.query) if not k.startswith("utm_")])
        path = parsed.path.rstrip("/") or "/"
        return urlunparse((scheme, netloc, path, "", query, ""))


def _md5(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def _has_column(conn: sqlite3.Connection, table: str, column: str) -> bool:
    cur = conn.execute(f"PRAGMA table_info({table})")
    return any(row[1] == column for row in cur.fetchall())


def main() -> int:
    if not DB_PATH.exists():
        print(f"[ERROR] 数据库不存在: {DB_PATH}")
        return 1

    print(f"[INFO] 连接数据库: {DB_PATH}")
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row

    has_is_junk = _has_column(conn, "articles", "is_junk")
    if not has_is_junk:
        print("[WARN] articles 表缺少 is_junk 列，重复行将仅以去歧 url_hash 标记，不置 is_junk=1。")

    # ── 1. 读取全部行（按 id 升序，保证「最早」= 最小 id）──
    rows = conn.execute(
        "SELECT id, url, url_hash, COALESCE(is_junk, 0) AS is_junk FROM articles ORDER BY id ASC"
    ).fetchall()
    total_rows = len(rows)
    print(f"[INFO] 读取 articles 行数: {total_rows}")

    if total_rows == 0:
        print("[INFO] 无数据，结束。")
        conn.close()
        return 0

    # ── 2. 计算每行新 url_hash，并按新 hash 分组 ──
    groups: dict[str, list[sqlite3.Row]] = {}
    for r in rows:
        new_hash = _md5(normalize_url(r["url"] or ""))
        groups.setdefault(new_hash, []).append(r)

    kept_rows = len(groups)  # 每个分组保留 1 行（最早）
    duplicates = total_rows - kept_rows  # 其余为重复行

    # ── 3. 两阶段更新，规避 UNIQUE 约束 ──
    # 阶段 A：先把所有 url_hash 置为唯一临时值，解除旧值对目标值的占用。
    for r in rows:
        conn.execute("UPDATE articles SET url_hash = ? WHERE id = ?", (f"tmp_{r['id']}", r["id"]))

    # 阶段 B：写入最终值。
    #   - 分组内最早行：url_hash = new_hash，is_junk 保持不变。
    #   - 分组内其余行：is_junk=1，url_hash = new_hash + "_dup{id}" 去歧。
    for new_hash, grp in groups.items():
        earliest = grp[0]
        conn.execute("UPDATE articles SET url_hash = ? WHERE id = ?", (new_hash, earliest["id"]))
        for dup in grp[1:]:
            conn.execute(
                "UPDATE articles SET url_hash = ?, is_junk = 1 WHERE id = ?",
                (f"{new_hash}_dup{dup['id']}", dup["id"]),
            )

    conn.commit()

    # ── 4. 输出统计 ──
    print("=" * 50)
    print("[RESULT] 处理完成")
    print(f"  处理行数（articles 总行数）: {total_rows}")
    print(f"  合并重复数（标记 is_junk=1 的重复行）: {duplicates}")
    print(f"  保留行数（按规范化 URL 去重后的主行数）: {kept_rows}")
    print("=" * 50)

    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
