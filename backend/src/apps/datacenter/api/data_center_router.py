"""量化数据中心路由 — 真实数据源浏览、预览与质量检查

挂载前缀：/api/quant/datacenter
（独立于 DDD 管理的 /api/datacenter，后者由 controllers.py 提供数据源注册 CRUD，
 两者路径此前完全冲突；本路由专供 quant-analysis/data-center 菜单使用。）

数据源 = 项目 data/ 下所有真实 SQLite 库（.db 文件）
数据表 = 各库 sqlite_master 中的用户表
数据预览 = 真实分页 SELECT
数据质量 = 真实计算完整度 / 空值 / 异常值 / 重复行
同步     = 写入 datacenter.db 注册表（data_sources / data_sync_tasks），
           并以 BackgroundTasks 后台刷新 data_tables 元数据（行数/列/大小）
任务状态 = GET /sync-tasks/{task_id} 查询同步任务进度

安全：source_id 由服务端基于真实文件路径生成并白名单校验，table_name 必须命中该库
      sqlite_master 真实表名后才允许拼接进 SQL（双引号转义），杜绝注入；page_size 封顶。
"""

from __future__ import annotations

import base64
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks
from pydantic import BaseModel

from backend.src.apps import ROUTER_PREFIX
from backend.src.shared.core.config import settings

router = APIRouter(
    prefix=f"{ROUTER_PREFIX}/quant/datacenter",
    tags=["quant-datacenter"],
)

_PAGE_SIZE_CAP = 200
_EXCLUDED_DIRS = {"_tmp"}
_EXCLUDED_SUFFIXES = ("-wal", "-shm", "-journal")

# 虚拟数据源（行情 API），非 .db 文件，不参与 _discover_db_files() 扫描，仅硬编码追加
VIRTUAL_SOURCES: list[dict[str, Any]] = [
    {
        "id": "api_akshare",
        "name": "akshare",
        "name_zh": "AKShare 开源行情",
        "type": "api",
        "group": "market_data",
        "status": "connected",
        "tableCount": 0,
        "description": "开源财经数据接口",
    },
    {
        "id": "api_xtquant",
        "name": "xtquant",
        "name_zh": "迅投 XTQuant",
        "type": "api",
        "group": "market_data",
        "status": "connected",
        "tableCount": 0,
        "description": "迅投量化行情接口",
    },
    {
        "id": "api_tushare",
        "name": "tushare",
        "name_zh": "TuShare 金融数据",
        "type": "api",
        "group": "market_data",
        "status": "disconnected",
        "tableCount": 0,
        "description": "TuShare Pro 金融数据",
    },
    {
        "id": "api_wind",
        "name": "wind",
        "name_zh": "Wind 万得",
        "type": "api",
        "group": "market_data",
        "status": "disconnected",
        "tableCount": 0,
        "description": "Wind 万得金融终端",
    },
    {
        "id": "api_demo",
        "name": "demo",
        "name_zh": "演示数据",
        "type": "api",
        "group": "market_data",
        "status": "connected",
        "tableCount": 0,
        "description": "内置演示数据源",
    },
    {
        "id": "api_internal",
        "name": "internal",
        "name_zh": "内部数据",
        "type": "api",
        "group": "market_data",
        "status": "connected",
        "tableCount": 0,
        "description": "内部量化计算数据",
    },
]


# ── 数据源发现 ─────────────────────────────────────────────────────


def _data_root() -> Path:
    """解析 data/ 根目录。

    DB_DIR 通常指向 .../data/app；ART_DATA_DIR 也可能直接指向 data/ 或某子目录。
    启发式：若父目录下存在 app/ 子目录，则父目录即 data 根；否则用 DB_DIR 自身。
    """
    d = settings.DB_DIR
    if d.name == "app":
        return d.parent
    if (d.parent / "app").is_dir():
        return d.parent
    return d


def _discover_db_files() -> list[Path]:
    """递归发现 data/ 根下所有真实 .db 文件（排除临时副产物）。"""
    root = _data_root()
    if not root.exists():
        return []
    found: list[Path] = []
    for p in root.rglob("*.db"):
        if any(part in _EXCLUDED_DIRS for part in p.parts):
            continue
        if p.name.endswith(_EXCLUDED_SUFFIXES):
            continue
        if p.is_file():
            found.append(p)
    found.sort(key=lambda x: str(x))
    return found


def _source_id_for(path: Path) -> str:
    """由真实文件路径生成无斜杠的安全 source_id（父目录名__库名）。"""
    root = _data_root()
    try:
        rel = path.relative_to(root)
    except ValueError:
        rel = Path(path.name)
    parts = rel.with_suffix("").parts
    # parts 形如 ('app', 'unified') 或 ('cattle_global_jobs',)
    return "__".join(parts) if len(parts) > 1 else f"data__{rel.stem}"


def _build_source_map() -> dict[str, Path]:
    """构建 source_id -> 真实路径 映射（同时充当白名单，天然防注入）。"""
    return {_source_id_for(p): p for p in _discover_db_files()}


def _resolve_source_path(source_id: str) -> Path | None:
    return _build_source_map().get(source_id)


def _connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


# ── datacenter.db 注册表（同步记录落库）──────────────────────────


def _registry_db_path() -> Path:
    """datacenter.db 所在路径（与业务 app 库同目录）。"""
    return settings.DB_DIR / "datacenter.db"


def _registry_connect() -> sqlite3.Connection:
    """打开 datacenter.db 可写连接（短事务 + 忙等待，遵守单写者约定）。"""
    conn = sqlite3.connect(str(_registry_db_path()), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=10000")
    return conn


def _upsert_source_row(conn: sqlite3.Connection, source_id: str, db_path: Path) -> None:
    """在 data_sources 表登记/更新该数据源。"""
    now = datetime.now().isoformat()
    conn.execute(
        """
        INSERT INTO data_sources
            (id, name, type, config, description, ownerId, isActive,
             lastSyncTime, createTime, updateTime)
        VALUES (?, ?, 'sqlite', NULL, ?, 'system', 1, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            name = excluded.name,
            description = excluded.description,
            lastSyncTime = excluded.lastSyncTime,
            updateTime = excluded.updateTime
        """,
        (
            source_id,
            db_path.stem,
            f"SQLite 数据库（{db_path.parent.name}）",
            now,
            now,
            now,
        ),
    )


def _insert_sync_task(conn: sqlite3.Connection, task_id: str, source_id: str) -> None:
    """在 data_sync_tasks 表插入一条 pending 任务记录。"""
    now = datetime.now().isoformat()
    conn.execute(
        """
        INSERT INTO data_sync_tasks
            (id, sourceId, tableName, syncConfig, status, recordsSynced,
             errorMessage, startTime, endTime, createTime, updateTime)
        VALUES (?, ?, '*', NULL, 'pending', 0, NULL, ?, NULL, ?, ?)
        """,
        (task_id, source_id, now, now, now),
    )


def _update_sync_task(
    conn: sqlite3.Connection,
    task_id: str,
    *,
    status: str,
    records_synced: int | None = None,
    error_message: str | None = None,
    set_end_time: bool = False,
) -> None:
    sets = ["status = ?", "updateTime = ?"]
    params: list[Any] = [status, datetime.now().isoformat()]
    if records_synced is not None:
        sets.append("recordsSynced = ?")
        params.append(records_synced)
    if error_message is not None:
        sets.append("errorMessage = ?")
        params.append(error_message)
    if set_end_time:
        sets.append("endTime = ?")
        params.append(datetime.now().isoformat())
    params.append(task_id)
    conn.execute(f"UPDATE data_sync_tasks SET {', '.join(sets)} WHERE id = ?", params)


def _refresh_source_metadata(source_id: str, db_path: Path, task_id: str) -> None:
    """后台刷新：遍历源库真实表，把列结构/行数/大小写入 data_tables，
    并把同步任务推进到 completed / failed。

    行数用真实 COUNT(*)；表大小优先用 dbstat（不可用则记 0）。
    读阶段（COUNT/PRAGMA）不持有注册库写锁；写入阶段用 with 统一提交。
    """
    now_iso = datetime.now().isoformat()
    try:
        src_conn = _connect(db_path)
        tables = _real_tables(src_conn)

        total_rows = 0
        table_names: list[str] = []
        upsert_params: list[tuple[Any, ...]] = []
        for table in tables:
            quoted = f'"{table}"'
            row_count = src_conn.execute(f"SELECT COUNT(*) AS c FROM {quoted}").fetchone()["c"]
            total_rows += row_count
            try:
                size_bytes = src_conn.execute(
                    "SELECT COALESCE(SUM(pgsize), 0) AS s FROM dbstat WHERE name = ?",
                    (table,),
                ).fetchone()["s"]
            except sqlite3.Error:
                size_bytes = 0
            columns_json = json.dumps(
                [
                    {"name": c["name"], "type": c["type"] or "TEXT"}
                    for c in src_conn.execute(f"PRAGMA table_info({quoted})").fetchall()
                ],
                ensure_ascii=False,
            )
            upsert_params.append(
                (
                    f"{source_id}::{table}",
                    source_id,
                    table,
                    columns_json,
                    row_count,
                    size_bytes,
                    now_iso,
                    now_iso,
                    now_iso,
                )
            )
            table_names.append(table)
        src_conn.close()

        dc_conn = _registry_connect()
        try:
            # with 块退出时自动 commit（异常则 rollback），事务边界集中于此
            with dc_conn:
                _update_sync_task(dc_conn, task_id, status="running")
                for params in upsert_params:
                    dc_conn.execute(
                        """
                        INSERT INTO data_tables
                            (id, sourceId, name, schemaName, columns, rowCount,
                             sizeBytes, status, lastAnalyzed, createTime, updateTime)
                        VALUES (?, ?, ?, NULL, ?, ?, ?, 'active', ?, ?, ?)
                        ON CONFLICT(id) DO UPDATE SET
                            columns = excluded.columns,
                            rowCount = excluded.rowCount,
                            sizeBytes = excluded.sizeBytes,
                            lastAnalyzed = excluded.lastAnalyzed,
                            updateTime = excluded.updateTime
                        """,
                        params,
                    )

                # 清掉已不存在的表登记
                if table_names:
                    placeholders = ", ".join("?" for _ in table_names)
                    dc_conn.execute(
                        f"DELETE FROM data_tables WHERE sourceId = ? AND name NOT IN ({placeholders})",
                        [source_id, *table_names],
                    )
                else:
                    dc_conn.execute("DELETE FROM data_tables WHERE sourceId = ?", (source_id,))

                _update_sync_task(
                    dc_conn,
                    task_id,
                    status="completed",
                    records_synced=total_rows,
                    set_end_time=True,
                )
        finally:
            dc_conn.close()
    except Exception as exc:  # noqa: BLE001 — 后台任务需兜住一切并落 failed
        try:
            dc_conn = _registry_connect()
            try:
                with dc_conn:
                    _update_sync_task(dc_conn, task_id, status="failed", error_message=str(exc), set_end_time=True)
            finally:
                dc_conn.close()
        except sqlite3.Error:
            pass


def _real_tables(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    return [r["name"] for r in rows]


def _jsonable(value: Any) -> Any:
    if isinstance(value, bytes):
        try:
            return base64.b64encode(value).decode("ascii")
        except Exception:
            return "<blob>"
    if isinstance(value, (datetime,)):
        return value.isoformat()
    return value


def _quantile(sorted_vals: list[float], q: float) -> float:
    """线性插值分位数（sorted_vals 已升序）。"""
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    pos = (len(sorted_vals) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = pos - lo
    return sorted_vals[lo] * (1 - frac) + sorted_vals[hi] * frac


# ── Pydantic models ──


class DataPreviewRequest(BaseModel):
    source_id: str
    table_name: str
    page: int = 1
    page_size: int = 50


# ── Endpoints ──


@router.get("/sources")
async def list_sources():
    """列出所有真实 SQLite 数据源（每个 .db 文件视为一个数据源）。"""
    # name → 中文别名映射（与前端 DataSourcePanel.vue 保持一致）
    _NAME_ZH: dict[str, str] = {
        # app 组
        "article_management": "文章管理",
        "base_data": "基础数据",
        "beef": "牛肉数据",
        "customer_management": "客户管理",
        "data_sources": "数据源配置",
        "datacenter": "数据中心",
        "global_psd": "全球 PSD",
        "iam": "权限管理",
        "logs": "日志",
        "market_insight": "市场洞察",
        "market_prices": "市场价格",
        "overseas_live_cattle": "海外活牛",
        "profit_analysis": "利润分析",
        "shipping_freight": "航运运费",
        "unified": "统一量化库",
        # cattle_global 组
        "cattle_argentina": "阿根廷",
        "cattle_australia": "澳大利亚(MLA)",
        "cattle_brazil": "巴西",
        "cattle_canada": "加拿大",
        "cattle_climate": "气候数据",
        "cattle_comtrade": "Comtrade 贸易",
        "cattle_europe": "欧洲",
        "cattle_fao": "FAO 粮农组织",
        "cattle_global": "全球综合",
        "cattle_japan": "日本",
        "cattle_korea": "韩国",
        "cattle_mexico": "墨西哥",
        "cattle_new_zealand": "新西兰",
        "cattle_paraguay": "巴拉圭",
        "cattle_uk": "英国",
        "cattle_uruguay": "乌拉圭(INAC)",
        "cattle_usa": "美国(USDA)",
        "cattle_global_jobs": "采集任务队列",
        # crawler 组
        "beeftochina_prices": "必孚(BeefToChina)价格",
        "industry_news": "行业新闻",
        "mooket_products": "畜牧产品库",
        "roujiaosuo_products": "肉交所产品",
        "wechat_miniapp": "微信小程序",
        "wechat_oa": "微信公众号",
        # scheduler
        "scheduler": "调度器",
    }

    def _infer_type(group: str) -> str:
        if group == "crawler":
            return "crawler"
        if group == "cattle_global":
            return "market_data"
        return "sqlite"

    sources = []
    for p in _discover_db_files():
        sid = _source_id_for(p)
        group = p.parent.name
        source_type = _infer_type(group)
        name_zh = _NAME_ZH.get(p.stem, p.stem)
        try:
            conn = _connect(p)
            tables = _real_tables(conn)
            conn.close()
            stat = p.stat()
            last_sync = datetime.fromtimestamp(stat.st_mtime).isoformat()
            sources.append(
                {
                    "id": sid,
                    "name": p.stem,
                    "name_zh": name_zh,
                    "type": source_type,
                    "status": "connected",
                    "tableCount": len(tables),
                    "lastSyncAt": last_sync,
                    "description": f"SQLite 数据库（{group}）",
                    "group": group,
                }
            )
        except sqlite3.Error:
            sources.append(
                {
                    "id": sid,
                    "name": p.stem,
                    "name_zh": name_zh,
                    "type": source_type,
                    "status": "error",
                    "tableCount": 0,
                    "lastSyncAt": None,
                    "description": f"SQLite 数据库（{group}）— 无法打开",
                    "group": group,
                }
            )
    # 追加虚拟数据源（行情 API，非 .db 文件，不参与 _discover_db_files() 扫描）
    now_iso = datetime.now().isoformat()
    for vs in VIRTUAL_SOURCES:
        entry = dict(vs)
        entry["lastSyncAt"] = now_iso if vs.get("status") == "connected" else None
        sources.append(entry)
    return {"code": 0, "data": sources, "message": "ok"}


@router.get("/sources/{source_id}/tables")
async def list_tables(source_id: str):
    """列出某数据源下的真实表。"""
    db_path = _resolve_source_path(source_id)
    if db_path is None:
        return {"code": 404, "data": [], "message": "数据源不存在"}
    try:
        conn = _connect(db_path)
        tables = _real_tables(conn)
        conn.close()
        return {"code": 0, "data": tables, "message": "ok"}
    except sqlite3.Error as exc:
        return {"code": 500, "data": [], "message": str(exc)}


@router.post("/preview")
async def preview_data(req: DataPreviewRequest):
    """预览数据表内容（真实分页查询）。"""
    db_path = _resolve_source_path(req.source_id)
    if db_path is None:
        return {"code": 404, "data": None, "message": "数据源不存在"}
    try:
        conn = _connect(db_path)
        tables = _real_tables(conn)
        if req.table_name not in tables:
            conn.close()
            return {"code": 404, "data": None, "message": "数据表不存在"}
        page = max(1, req.page)
        page_size = min(max(1, req.page_size), _PAGE_SIZE_CAP)
        offset = (page - 1) * page_size

        # 表名已校验为白名单内真实表名，可安全拼接
        total = conn.execute(f'SELECT COUNT(*) AS c FROM "{req.table_name}"').fetchone()["c"]
        cursor = conn.execute(
            f'SELECT * FROM "{req.table_name}" LIMIT ? OFFSET ?',
            (page_size, offset),
        )
        columns = [
            {
                "name": desc[0],
                "type": (desc[1] or "TEXT"),
                "nullable": True,
            }
            for desc in cursor.description
        ]
        rows = [{k: _jsonable(v) for k, v in dict(row).items()} for row in cursor.fetchall()]
        conn.close()
        return {
            "code": 0,
            "data": {
                "columns": columns,
                "rows": rows,
                "total": total,
                "page": page,
                "page_size": page_size,
            },
            "message": "ok",
        }
    except sqlite3.Error as exc:
        return {"code": 500, "data": None, "message": str(exc)}


@router.get("/quality/{source_id}/{table_name}")
async def get_quality(source_id: str, table_name: str):
    """获取真实数据质量报告。"""
    db_path = _resolve_source_path(source_id)
    if db_path is None:
        return {"code": 404, "data": None, "message": "数据源不存在"}
    try:
        conn = _connect(db_path)
        tables = _real_tables(conn)
        if table_name not in tables:
            conn.close()
            return {"code": 404, "data": None, "message": "数据表不存在"}

        cols = conn.execute(f'PRAGMA table_info("{table_name}")').fetchall()
        col_names = [c["name"] for c in cols]
        col_types = {c["name"]: (c["type"] or "").upper() for c in cols}

        total = conn.execute(f'SELECT COUNT(*) AS c FROM "{table_name}"').fetchone()["c"]

        # 空值统计
        null_columns: list[dict[str, Any]] = []
        null_cells = 0
        for cn in col_names:
            n = conn.execute(f'SELECT COUNT(*) AS c FROM "{table_name}" WHERE "{cn}" IS NULL').fetchone()["c"]
            if n > 0:
                ratio = round(n / total, 4) if total else 0.0
                null_columns.append({"column": cn, "null_count": n, "null_ratio": ratio})
                null_cells += n

        # 重复行：全列 DISTINCT 与原行数之差
        duplicate_rows = 0
        if total > 0:
            distinct = conn.execute(f'SELECT COUNT(*) AS c FROM (SELECT DISTINCT * FROM "{table_name}")').fetchone()[
                "c"
            ]
            duplicate_rows = total - distinct

        # 异常值：数值列的 1.5×IQR 离群计数
        outlier_columns: list[dict[str, Any]] = []
        numeric_types = {"INTEGER", "REAL", "FLOAT", "DOUBLE", "NUMERIC", "DECIMAL"}
        for cn in col_names:
            if col_types.get(cn) not in numeric_types:
                continue
            vals = [
                r[0]
                for r in conn.execute(f'SELECT "{cn}" FROM "{table_name}" WHERE "{cn}" IS NOT NULL').fetchall()
                if isinstance(r[0], (int, float))
            ]
            if len(vals) < 4:
                continue
            vals_sorted = sorted(vals)
            q1 = _quantile(vals_sorted, 0.25)
            q3 = _quantile(vals_sorted, 0.75)
            iqr = q3 - q1
            lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            out = sum(1 for v in vals if v < lo or v > hi)
            if out > 0:
                outlier_columns.append({"column": cn, "outlier_count": out})

        conn.close()

        # 完整度：非空单元格比例
        total_cells = total * len(col_names) if total else 0
        completeness = round(100.0 * (1 - null_cells / total_cells), 2) if total_cells else 100.0

        # 时效性：以数据库文件 mtime 为准
        mtime = db_path.stat().st_mtime
        last_update = datetime.fromtimestamp(mtime).isoformat()
        staleness_minutes = int((datetime.now().timestamp() - mtime) / 60)
        # 时效评分：24h 内 100，之后每超过一天扣 10，下限 0
        days_stale = max(0, staleness_minutes) // 1440
        fresh_score = max(0, 100 - days_stale * 10)

        overall_score = round(0.7 * completeness + 0.3 * fresh_score, 1)

        return {
            "code": 0,
            "data": {
                "source_id": source_id,
                "table_name": table_name,
                "completeness": completeness,
                "freshness": {
                    "last_update": last_update,
                    "staleness_minutes": staleness_minutes,
                },
                "null_columns": null_columns,
                "outlier_columns": outlier_columns,
                "duplicate_rows": duplicate_rows,
                "overall_score": overall_score,
            },
            "message": "ok",
        }
    except sqlite3.Error as exc:
        return {"code": 500, "data": None, "message": str(exc)}


@router.post("/sources/{source_id}/sync")
async def sync_source(source_id: str, background_tasks: BackgroundTasks):
    """触发数据源同步。

    同步语义（真实落库到 datacenter.db 注册表）：
    1. upsert data_sources 行（登记该数据源 + lastSyncTime）
    2. 插入 data_sync_tasks 任务记录（pending）
    3. BackgroundTasks 后台遍历真实表 → 刷新 data_tables 元数据（列/行数/大小）
       并把任务推进到 completed / failed
    4. 立即返回 task_id，前端可轮询 GET /sync-tasks/{task_id}
    """
    db_path = _resolve_source_path(source_id)
    if db_path is None:
        return {"code": 404, "data": None, "message": "数据源不存在"}

    registry = _registry_db_path()
    if not registry.exists():
        return {"code": 500, "data": None, "message": "注册库 datacenter.db 不存在"}

    task_id = f"sync-{source_id}-{int(datetime.now().timestamp())}"
    try:
        conn = _registry_connect()
        try:
            # with 块退出时自动 commit（异常则 rollback），事务边界集中于此
            with conn:
                conn.execute("BEGIN IMMEDIATE")
                _upsert_source_row(conn, source_id, db_path)
                _insert_sync_task(conn, task_id, source_id)
        finally:
            conn.close()
    except sqlite3.Error as exc:
        return {"code": 500, "data": None, "message": f"写入同步记录失败：{exc}"}

    background_tasks.add_task(_refresh_source_metadata, source_id, db_path, task_id)
    return {"code": 0, "data": {"task_id": task_id}, "message": "同步任务已提交"}


@router.get("/sync-tasks/{task_id}")
async def get_sync_task(task_id: str):
    """查询同步任务状态（供前端轮询）。"""
    registry = _registry_db_path()
    if not registry.exists():
        return {"code": 500, "data": None, "message": "注册库 datacenter.db 不存在"}
    try:
        conn = _registry_connect()
        row = conn.execute(
            "SELECT id, sourceId, tableName, status, recordsSynced, "
            "errorMessage, startTime, endTime, updateTime "
            "FROM data_sync_tasks WHERE id = ?",
            (task_id,),
        ).fetchone()
        conn.close()
    except sqlite3.Error as exc:
        return {"code": 500, "data": None, "message": str(exc)}
    if row is None:
        return {"code": 404, "data": None, "message": "同步任务不存在"}
    return {
        "code": 0,
        "data": {
            "task_id": row["id"],
            "source_id": row["sourceId"],
            "table_name": row["tableName"],
            "status": row["status"],
            "records_synced": row["recordsSynced"],
            "error_message": row["errorMessage"],
            "start_time": row["startTime"],
            "end_time": row["endTime"],
        },
        "message": "ok",
    }
