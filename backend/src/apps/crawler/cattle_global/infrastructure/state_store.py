"""fetch_state v2 公共层（Q3 v1→v2 迁移 · 阶段一 · latest 类）。

背景
====
cattle_global 采集器原本用 v1 ``fetch_state`` 表做增量状态追踪，主键是
``(source, dataset, slice_key)``，slice 是字符串（``"latest"`` / ``"all"`` /
``"full"`` / ``"v1"`` 等哨兵，或上游真实日期串）。v2 改为窗口键
``(source, report_id, from_date, to_date)``，语义是"本次覆盖的数据窗口"。

阶段一覆盖 9 个 latest 类 adapter（slice 全是追加型哨兵），公共层统一处理：
- v1 → v2 只读迁移（拷贝 + 保留 v1 表不 DROP）；
- 追加型窗口解析（哨兵 → ``[last_data_date, last_data_date]``）；
- 逐源 ``report_id`` 约定（latest 类 ``report_id = dataset``；uruguay 类
  ``report_id = dataset + "#" + sheet``，留给阶段二）。

门禁约束（落在公共层）
====================
- ``fetch_state_v2`` 的建表权收归 ``migrations/<db>/0002_fetch_state_v2.sql``
  （ADR-036）：本模块**不再**运行期 ``CREATE TABLE``，也不 ``ALTER ... RENAME``。
- 写路径 ``write_fetch_state_v2`` / ``migrate_fetch_state`` 均接收 ``db_path``，
  经 :class:`SqliteUoW` 自行开连接、自行提交（UoW 的 ``__exit__`` 成功 COMMIT /
  异常 ROLLBACK），**不**裸调 ``conn.commit()``、不裸 ``sqlite3.connect``。
- 读路径（``get_last_window`` / ``is_completed`` / ``read_last_data_date``）仍接收
  调用方已有的 ``conn``，保持与 adapter 既有连接一致（纯查询、无 DDL、无提交）。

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
- v1 备份表名 ``fetch_state_v1_backup``（仅作约定文档；本阶段**不**运行时 RENAME，
  v1 ``fetch_state`` 原样保留，满足"不 DROP"）。
"""

from __future__ import annotations

import enum
import logging
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from backend.src.shared.core.uow import SqliteUoW

logger = logging.getLogger(__name__)

# v2 / v1 表名
V2_TABLE = "fetch_state_v2"
V1_TABLE = "fetch_state"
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


def ensure_fetch_state_v2(conn: sqlite3.Connection) -> bool:
    """检查 ``fetch_state_v2`` 表是否已存在（运行期不再建表）。

    建表由 ``migrations/<db>/0002_fetch_state_v2.sql`` 在部署期完成；本函数只做
    存在性探测，供迁移/诊断使用。返回是否存在。
    """
    cur = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (V2_TABLE,),
    )
    return cur.fetchone() is not None


def migrate_fetch_state(db_path: str | Path) -> None:
    """从 v1 ``fetch_state`` 只读迁移到 v2（幂等，经 UoW 自提交）。

    约定（ADR-036，无运行期 DDL）：
    - ``fetch_state_v2`` 必须已由迁移文件建好；若不存在仅告警并返回（不运行时建表）。
    - **不** ``ALTER ... RENAME``、**不** ``DROP`` v1 表（``fetch_state`` 原样保留）。
    - 幂等：v2 非空即认为已迁移完，跳过整表拷贝；v1 缺失则 guard 返回。
    - 拷贝逐行 ``resolve_window`` 决定窗口，``INSERT OR REPLACE`` 天然按主键幂等。
    """
    db_path = Path(db_path)

    # 只读探测 v1 / v2 是否存在（避免无谓加写锁）
    probe = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True, isolation_level=None)
    try:
        v2_exists = (
            probe.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (V2_TABLE,)).fetchone()
            is not None
        )
        v1_exists = (
            probe.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (V1_TABLE,)).fetchone()
            is not None
        )
    finally:
        probe.close()

    if not v2_exists:
        logger.warning("migrate_fetch_state: %s 缺少 fetch_state_v2（请先应用 migrations 建表），跳过迁移", db_path)
        return
    if not v1_exists:
        logger.info("migrate_fetch_state: 无 v1 fetch_state 表，无需迁移")
        return

    with SqliteUoW(db_path) as uow:
        # 已迁移过（v2 非空）则跳过，避免重复拷贝 / 重复解析窗口
        if uow.execute(f"SELECT 1 FROM {V2_TABLE} LIMIT 1").fetchone() is not None:
            logger.info("migrate_fetch_state: v2 已有数据，跳过迁移（v1 表保留不 DROP）")
            return

        # 通用列读取：按列名映射，不臆测列顺序（避免 "table fetch_state has N columns"）
        cur = uow.conn.execute("SELECT * FROM fetch_state")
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
            uow.execute(
                f"INSERT OR REPLACE INTO {V2_TABLE} "
                "(source, report_id, from_date, to_date, completed, row_count, last_data_date, updated_at) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (src, dataset, frm, to, completed or 0, row_count or 0, last_date, updated_at),
            )
            migrated += 1
        logger.info("migrate_fetch_state: 拷贝 %d 行 v1->v2（v1 表保留不 DROP）", migrated)
    # __exit__ 成功自动 COMMIT；异常自动 ROLLBACK


def write_fetch_state_v2(
    db_path: str | Path,
    source: str,
    report_id: str,
    from_date: str,
    to_date: str,
    completed: int,
    row_count: int,
    last_data_date: str | None,
    updated_at: str | None = None,
) -> None:
    """写入（UPSERT）一行 ``fetch_state_v2``，经 UoW 自提交（无裸 .commit()）。

    主键为 ``(source, report_id, from_date, to_date)``：追加型 latest 类
    ``from_date == to_date == last_data_date``，同一 report_id 的不同 last_data_date
    会形成历史窗口行；``get_last_window`` 取最近完成窗口。
    """
    with SqliteUoW(db_path) as uow:
        uow.execute(
            f"INSERT OR REPLACE INTO {V2_TABLE} "
            "(source, report_id, from_date, to_date, completed, row_count, last_data_date, updated_at) "
            "VALUES (?,?,?,?,?,?,?,COALESCE(? ,datetime('now')))",
            (source, report_id, from_date, to_date, completed, row_count, last_data_date, updated_at),
        )
    # __exit__ 成功自动 COMMIT；异常自动 ROLLBACK


def _write_fetch_state_aggregated(
    db_path: str | Path,
    source: str,
    report_id: str,
    from_date: str,
    to_date: str,
    total_inserted: int,
    total_errors: int,
    last_data_date: str | None,
) -> None:
    """聚合写入 ``fetch_state_v2``（模板，从 australia_mla 提炼）。

    ``completed`` 由 errors 决定；经 UoW 自提交。
    """
    completed = 1 if total_errors == 0 else 0
    write_fetch_state_v2(db_path, source, report_id, from_date, to_date, completed, total_inserted, last_data_date)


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
