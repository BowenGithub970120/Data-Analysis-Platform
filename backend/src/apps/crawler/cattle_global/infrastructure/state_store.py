"""fetch_state v2 公共层（Q3 v1→v2 迁移 · 阶段一 · latest 类）。

背景
====
cattle_global 采集器原本用 v1 ``fetch_state`` 表做增量状态追踪，主键是
``(source, dataset, slice_key)``，slice 是字符串（``"latest"`` / ``"all"`` /
``"full"`` / ``"v1"`` 等哨兵，或上游真实日期串）。v2 改为窗口键
``(source, report_id, from_date, to_date)``，语义是"本次覆盖的数据窗口"。

阶段一覆盖 9 个 latest 类 adapter（slice 全是追加型哨兵），公共层统一处理：
- v1 → v2 只读迁移（rename-backup + 全量拷贝，不 DROP）；
- 追加型窗口解析（哨兵 → ``[last_data_date, last_data_date]``）；
- 逐源 ``report_id`` 约定（latest 类 ``report_id = dataset``；uruguay 类
  ``report_id = dataset + "#" + sheet``，留给阶段二）。

门禁约束（落在公共层）
====================
- 本模块**不**裸调 ``sqlite3.connect``：所有函数接收已建立的 ``conn``（调用方
  经由 ``connection_factory.connect`` 提供），与现有 adapter 连接管理一致。
- 本模块**不**调用 ``conn.commit()``：事务边界由调用方（adapter 既有提交点）
  控制，满足"commit 必须走 UoW / 不用非 UoW 裸 commit"的门禁。运行期 DDL
  （``CREATE TABLE IF NOT EXISTS`` / ``ALTER TABLE RENAME``）依赖 SQLite 隐式
  事务语义立即生效；数据拷贝 INSERT 由调用方在 migrate 后提交。

窗口语义（resolve_window，纯函数便于单测）
=======================================
- 哨兵 ``"latest"`` / ``"v1"`` → 追加型窗口，由 ``last_data_date`` 占位
  （调用方填充 ``from_date = to_date = last_data_date``）；单数据集组、可全量重采。
- 哨兵 ``"all"`` / ``"full"`` → 全量刷新语义，返回 ``FULL_REFRESH`` 标记，由调用方
  决定重采边界（阶段二硬阻塞源使用；阶段一 latest 类不触发）。
- 其它 → 抛 ``WindowResolutionError``（不臆测时间轴）。

表名约定
========
- v2 表名 ``fetch_state_v2``（所有源共用一张，按 source/report_id 区分）；
  ``report_id`` 为 TEXT，兼容 latest 字符串与 uruguay ``#sheet`` 子表场景。
- v1 备份表名 ``fetch_state_v1_backup``（rename 保留，不 DROP）。
"""

from __future__ import annotations

import enum
import logging
import sqlite3
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# v2 / v1-backup 表名
V2_TABLE = "fetch_state_v2"
V1_BACKUP_TABLE = "fetch_state_v1_backup"

# 追加型哨兵：latest 类 + new_zealand 历史用的 "v1"
APPEND_SENTINELS = frozenset({"latest", "v1"})
# 全量刷新哨兵：阶段二硬阻塞源（eurostat/uruguay/canada）使用
FULL_REFRESH_SENTINELS = frozenset({"all", "full"})


class WindowResolutionError(ValueError):
    """slice_key 无法解析为已知窗口模式。"""


class WindowMode(enum.Enum):
    APPEND = "append"  # 追加型：from_date == to_date == last_data_date
    FULL_REFRESH = "full"  # 全量刷新：调用方重采全部，不依赖历史窗口
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class WindowResolution:
    """slice_key 解析结果。"""

    mode: WindowMode
    # 追加型：from_date/to_date 由 last_data_date 填充（此处占位 None）
    from_date: str | None
    to_date: str | None
    note: str = ""


def resolve_window(slice_key: str) -> WindowResolution:
    """把 v1 slice_key 解析为 v2 窗口模式（纯函数，便于单测）。

    - ``"latest"`` / ``"v1"`` → 追加型，窗口由 last_data_date 占位（调用方填充）
    - ``"all"`` / ``"full"``   → 全量刷新标记
    - 其它                     → 抛 ``WindowResolutionError``（不臆测时间轴）
    """
    key = (slice_key or "").strip().lower()
    if key in APPEND_SENTINELS:
        return WindowResolution(
            WindowMode.APPEND,
            None,
            None,
            "追加型窗口：from_date=to_date=last_data_date（单数据集组，可全量重采）",
        )
    if key in FULL_REFRESH_SENTINELS:
        return WindowResolution(
            WindowMode.FULL_REFRESH,
            None,
            None,
            "全量刷新：调用方重采全部，不依赖历史窗口",
        )
    raise WindowResolutionError(f"未知 slice_key={slice_key!r}：无法机械映射为 v2 窗口，需逐源裁决")


def append_window(last_data_date: str | None) -> tuple[str, str]:
    """追加型窗口：``from_date == to_date == last_data_date``。

    无值时用空串占位（v2 不依赖该窗口驱动重采，仅作状态书签）。
    climate 等用 year/month 无单 date 列的场景也直接传占位串，不崩。
    """
    d = last_data_date or ""
    return (d, d)


def ensure_fetch_state_v2(conn: sqlite3.Connection) -> None:
    """幂等创建 ``fetch_state_v2`` 表。

    ``report_id`` 为 TEXT：兼容 latest 字符串 dataset 与 uruguay ``#sheet`` 子表。
    不调用 ``conn.commit()``（DDL 经 SQLite 隐式事务生效）。
    """
    conn.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {V2_TABLE} (
            source        TEXT NOT NULL,
            report_id     TEXT NOT NULL,
            from_date     TEXT,
            to_date       TEXT,
            completed     INTEGER DEFAULT 0,
            row_count     INTEGER DEFAULT 0,
            last_data_date TEXT,
            updated_at    TEXT,
            PRIMARY KEY (source, report_id, from_date, to_date)
        )
        """
    )


def migrate_fetch_state(conn: sqlite3.Connection) -> None:
    """从 v1 ``fetch_state`` 只读迁移到 v2（幂等，调用方负责提交）。

    仅当 ``fetch_state_v2`` 尚不存在时执行一次：
    1. 若 v1 ``fetch_state`` 存在 → 复制**全部** v1 行到 v2（逐行 ``resolve_window``
       决定窗口），再 ``RENAME`` 为 ``fetch_state_v1_backup``（保留、不 DROP）。
       复制全部行可保全同库共存的其它 adapter（如 cattle_climate.db 的
       pasture/wasde 等）的增量书签，即使它们本阶段未迁移。
    2. 创建 ``fetch_state_v2``。

    若 ``fetch_state_v2`` 已存在：仅确保表结构存在（CREATE IF NOT EXISTS），不重复迁移。
    """
    cur = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (V2_TABLE,),
    )
    if cur.fetchone():
        ensure_fetch_state_v2(conn)  # 已迁移过：仅确保表结构
        return

    ensure_fetch_state_v2(conn)

    cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='fetch_state'")
    if cur.fetchone() is None:
        logger.info("migrate_fetch_state: 无 v1 表，仅创建 fetch_state_v2")
        return

    # 通用列读取：兼容 6 列（缺 last_data_date）与 7 列 v1 形态，
    # 不臆测列顺序，按列名映射（避免 "table fetch_state has N columns" 报错）。
    cur = conn.execute("SELECT * FROM fetch_state")
    col_names = [d[0] for d in cur.description]
    rows = cur.fetchall()
    migrated = 0
    for row in rows:
        rec = dict(zip(col_names, row, strict=False))
        src = rec.get("source")
        dataset = rec.get("dataset")
        slice_key = rec.get("slice_key")
        if src is None or dataset is None:
            continue
        completed = rec.get("completed") or 0
        row_count = rec.get("row_count") or 0
        last_date = rec.get("last_data_date")
        updated_at = rec.get("updated_at")
        try:
            res = resolve_window(slice_key)
        except WindowResolutionError:
            # 未知 slice_key：兜底为追加型（占位 last_data_date），并告警。
            # 阶段一 latest 类不应触发；阶段二硬阻塞源（all/full）已识别，不会落此分支。
            logger.warning(
                "migrate_fetch_state: 未知 slice_key=%r (source=%r dataset=%r) → 兜底追加型",
                slice_key,
                src,
                dataset,
            )
            res = WindowResolution(WindowMode.APPEND, None, None, "unknown fallback")
        if res.mode == WindowMode.FULL_REFRESH:
            frm = to = None
        else:
            frm, to = append_window(last_date)
        conn.execute(
            f"INSERT OR REPLACE INTO {V2_TABLE} "
            "(source, report_id, from_date, to_date, completed, row_count, last_data_date, updated_at) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (src, dataset, frm, to, completed or 0, row_count or 0, last_date, updated_at),
        )
        migrated += 1

    # rename v1 → backup（保留、不 DROP）
    conn.execute("ALTER TABLE fetch_state RENAME TO fetch_state_v1_backup")
    logger.info("migrate_fetch_state: fetch_state → fetch_state_v1_backup（%d 行已映射）", migrated)


def write_fetch_state_v2(
    conn: sqlite3.Connection,
    source: str,
    report_id: str,
    from_date: str,
    to_date: str,
    completed: int,
    row_count: int,
    last_data_date: str | None,
    updated_at: str | None = None,
) -> None:
    """写入（UPSERT）一行 ``fetch_state_v2``。

    不调用 ``conn.commit()``——事务边界由调用方控制（满足门禁约束）。
    主键为 ``(source, report_id, from_date, to_date)``：追加型 latest 类
    ``from_date == to_date == last_data_date``，同一 report_id 的不同 last_data_date
    会形成历史窗口行；``get_last_window`` 取最近完成窗口。
    """
    conn.execute(
        f"INSERT OR REPLACE INTO {V2_TABLE} "
        "(source, report_id, from_date, to_date, completed, row_count, last_data_date, updated_at) "
        "VALUES (?,?,?,?,?,?,?,COALESCE(? ,datetime('now')))",
        (source, report_id, from_date, to_date, completed, row_count, last_data_date, updated_at),
    )


def _write_fetch_state_aggregated(
    conn: sqlite3.Connection,
    source: str,
    report_id: str,
    from_date: str,
    to_date: str,
    total_inserted: int,
    total_errors: int,
    last_data_date: str | None,
) -> None:
    """聚合写入 ``fetch_state_v2``（模板，从 australia_mla 提炼）。

    ``completed`` 由 errors 决定；调用方负责提交。
    """
    completed = 1 if total_errors == 0 else 0
    write_fetch_state_v2(conn, source, report_id, from_date, to_date, completed, total_inserted, last_data_date)


def get_last_window(conn: sqlite3.Connection, source: str, report_id: str) -> tuple[str | None, str | None, str | None]:
    """读取该 ``source/report_id`` 最近一次完成窗口，供增量边界使用。

    Returns:
        ``(from_date, to_date, last_data_date)`` 或 ``(None, None, None)``。
    """
    cur = conn.execute(
        f"SELECT from_date, to_date, last_data_date FROM {V2_TABLE} "
        "WHERE source=? AND report_id=? AND completed=1 "
        "ORDER BY updated_at DESC LIMIT 1",
        (source, report_id),
    )
    row = cur.fetchone()
    if not row:
        return (None, None, None)
    return (row[0], row[1], row[2])


def is_completed(conn: sqlite3.Connection, source: str, report_id: str) -> bool:
    """查询该 ``source/report_id`` 最近一次是否 completed=1（替代 v1 的 skip 判定）。"""
    cur = conn.execute(
        f"SELECT completed FROM {V2_TABLE} WHERE source=? AND report_id=? ORDER BY updated_at DESC LIMIT 1",
        (source, report_id),
    )
    row = cur.fetchone()
    return bool(row and row[0])


def read_last_data_date(conn: sqlite3.Connection, source: str, report_id: str) -> str | None:
    """查询该 ``source/report_id`` 最近一次 last_data_date（频率感知跳过的输入）。"""
    cur = conn.execute(
        f"SELECT last_data_date FROM {V2_TABLE} WHERE source=? AND report_id=? ORDER BY updated_at DESC LIMIT 1",
        (source, report_id),
    )
    row = cur.fetchone()
    return row[0] if row else None
