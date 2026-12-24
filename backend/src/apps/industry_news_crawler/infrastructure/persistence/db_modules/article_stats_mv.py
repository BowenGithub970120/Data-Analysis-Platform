"""C4 物化读模型：文章来源统计（读卸载 / 防接口漂移）。

写路径照常写 ``articles`` 表；本模块提供一个由 scheduler 定时刷新的物化表
``mv_article_source_stats``，读路径（:func:`get_article_source_stats`）只查物化表，
与写者解耦、可用 ``query_only`` 读连接。

聚合口径与 ``article_db`` 里既有的 ``GROUP BY source`` 统计一致（见
``tests/test_read_models.py`` 的 diff=0 校验），因此把线上读切换到本读模型是
**语义等价**的——切换是后续的 opt-in 动作，本模块只提供读模型本身，不触动现有读路径。
"""

from __future__ import annotations

import sqlite3

_MV_TABLE = "mv_article_source_stats"


def refresh_article_source_stats(conn: sqlite3.Connection) -> int:
    """幂等重算物化表：先清后插。

    返回刷新后的行数。失败时由调用方回滚（conn 未提交）。

    聚合口径（与线上 ``GROUP BY source`` 等价）：
        SELECT COALESCE(source, ''), COUNT(*)
        FROM articles WHERE is_junk = 0
        GROUP BY COALESCE(source, '')
    """
    conn.execute(f"DELETE FROM {_MV_TABLE}")
    conn.execute(
        f"""
        INSERT INTO {_MV_TABLE} (source, cnt, refreshed_at)
        SELECT COALESCE(source, ''), COUNT(*), datetime('now', 'localtime')
        FROM articles
        WHERE is_junk = 0
        GROUP BY COALESCE(source, '')
        """
    )
    conn.commit()
    cur = conn.execute(f"SELECT COUNT(*) FROM {_MV_TABLE}")
    row = cur.fetchone()
    return int(row[0]) if row and row[0] is not None else 0


def get_article_source_stats(conn: sqlite3.Connection, limit: int = 50) -> list[dict]:
    """读路径：只查物化表，按 cnt 降序返回来源统计。

    纯 SELECT，可在 ``query_only`` 读连接上安全执行。
    """
    cur = conn.execute(
        f"SELECT source, cnt FROM {_MV_TABLE} ORDER BY cnt DESC, source LIMIT ?",
        (limit,),
    )
    return [{"source": row[0], "cnt": int(row[1])} for row in cur.fetchall()]
