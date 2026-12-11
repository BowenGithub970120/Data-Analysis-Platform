"""C4：CQRS-lite 物化读模型测试（文章来源统计）。

验证：
  - 物化表 mv_article_source_stats 的聚合口径 == 线上 GROUP BY（diff=0）
  - refresh 幂等（连刷两次结果一致）
  - 新增文章后 refresh 能反映最新聚合
  - 读路径 get_article_source_stats 按 cnt 降序

用 :memory: 库应用真实迁移 SQL（0001_init + 0002_mv），不触碰任何线上库。
导入模块用 importlib 直接加载文件，避免触发 crawler 包的重度依赖。
"""

from __future__ import annotations

import importlib.util
import sqlite3
from pathlib import Path

REPO_BACKEND = Path(__file__).resolve().parents[1]
MODULE_PATH = (
    REPO_BACKEND
    / "src"
    / "apps"
    / "industry_news_crawler"
    / "infrastructure"
    / "persistence"
    / "db_modules"
    / "article_stats_mv.py"
)
MIG_DIR = REPO_BACKEND / "src" / "db" / "migrations" / "crawler" / "beef_cattle_articles"

_spec = importlib.util.spec_from_file_location("article_stats_mv", MODULE_PATH)
mv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mv)


def _new_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.executescript((MIG_DIR / "0001_init.sql").read_text(encoding="utf-8"))
    conn.executescript((MIG_DIR / "0002_mv_article_source_stats.sql").read_text(encoding="utf-8"))
    conn.commit()
    return conn


def _insert(conn: sqlite3.Connection, title: str, source, is_junk: int) -> None:
    conn.execute(
        "INSERT INTO articles (title, url, url_hash, source, is_junk) VALUES (?,?,?,?,?)",
        (title, f"url-{title}", f"hash-{title}", source, is_junk),
    )


def _reference_counts(conn: sqlite3.Connection) -> dict[str, int]:
    expected: dict[str, int] = {}
    for (src,) in conn.execute("SELECT source FROM articles WHERE is_junk = 0"):
        key = src if src else ""
        expected[key] = expected.get(key, 0) + 1
    return expected


def test_mv_equals_live_group_by_and_idempotent() -> None:
    conn = _new_db()
    _insert(conn, "t1", "TechCrunch", 0)
    _insert(conn, "t2", "TechCrunch", 0)
    _insert(conn, "t3", "Reuters", 0)
    _insert(conn, "t4", "Reuters", 1)  # junk -> 排除
    _insert(conn, "t5", "", 0)  # 空串 source
    _insert(conn, "t6", None, 0)  # NULL source
    _insert(conn, "t7", "TechCrunch", 0)
    conn.commit()

    expected = _reference_counts(conn)
    assert expected == {"TechCrunch": 3, "Reuters": 1, "": 2}

    n = mv.refresh_article_source_stats(conn)
    assert n == 3

    mv_rows = {r["source"]: r["cnt"] for r in mv.get_article_source_stats(conn, limit=1000)}
    assert mv_rows == expected

    # diff=0：物化表聚合 == 线上 GROUP BY
    live = {
        row[0]: row[1]
        for row in conn.execute(
            "SELECT COALESCE(source, ''), COUNT(*) FROM articles WHERE is_junk = 0 GROUP BY COALESCE(source, '')"
        )
    }
    assert live == mv_rows

    # 幂等：再刷一次结果不变
    n2 = mv.refresh_article_source_stats(conn)
    assert n2 == 3
    mv_rows2 = {r["source"]: r["cnt"] for r in mv.get_article_source_stats(conn, limit=1000)}
    assert mv_rows2 == expected


def test_read_sorted_by_cnt_desc() -> None:
    conn = _new_db()
    _insert(conn, "a", "X", 0)
    _insert(conn, "b", "X", 0)
    _insert(conn, "c", "Y", 0)
    _insert(conn, "d", "Z", 0)
    _insert(conn, "e", "Z", 0)
    _insert(conn, "f", "Z", 0)
    conn.commit()
    mv.refresh_article_source_stats(conn)

    stats = mv.get_article_source_stats(conn, limit=1000)
    counts = [r["cnt"] for r in stats]
    assert counts == sorted(counts, reverse=True)
    assert stats[0]["source"] == "Z" and stats[0]["cnt"] == 3


def test_refresh_reflects_new_rows() -> None:
    conn = _new_db()
    _insert(conn, "t1", "TechCrunch", 0)
    _insert(conn, "t2", "TechCrunch", 0)
    conn.commit()
    mv.refresh_article_source_stats(conn)
    assert {r["source"]: r["cnt"] for r in mv.get_article_source_stats(conn, limit=1000)}["TechCrunch"] == 2

    # 新增一篇后 refresh 反映最新聚合
    _insert(conn, "t3", "TechCrunch", 0)
    conn.commit()
    mv.refresh_article_source_stats(conn)
    assert {r["source"]: r["cnt"] for r in mv.get_article_source_stats(conn, limit=1000)}["TechCrunch"] == 3
