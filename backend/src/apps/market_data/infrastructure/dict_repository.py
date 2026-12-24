"""
Dict Repository Layer
===================
Dict 业务域的数据访问层。

层级：Repository 层
"""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime
from typing import Any

from backend.src.shared.common.db_path import get_db_path
from backend.src.shared.core.helpers import utc_now_iso

DB_PATH = get_db_path("unified.db")


def _db_conn() -> sqlite3.Connection:
    """获取数据库连接。"""
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


def _gen_id() -> str:
    return f"{int(datetime.now().timestamp() * 1000)}-{uuid.uuid4().hex[:9]}"


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return dict(row)


# ── 预设数据 ────────────────────────────────────────────────────────────────


_PRESET_TYPES = [
    ("status", "状态"),
    ("sex", "性别"),
    ("i18nScope", "国际化范围"),
    ("roleStatus", "角色状态"),
    ("deptStatus", "部门状态"),
    ("menuType", "菜单类型"),
    ("menuStatus", "菜单状态"),
    ("loginStatus", "登录状态"),
    ("articleStatus", "文章状态"),
    ("articleCategory", "文章分类"),
    ("logType", "日志类型"),
    ("logLevel", "日志级别"),
    ("operationType", "操作类型"),
    ("yesNo", "是否"),
    ("showHide", "显示隐藏"),
    ("crawlerStatus", "爬虫状态"),
    ("customerType", "客户类型"),
    # ── 市场数据字典 ────────────────────────────────────────────────────────
    ("productCategory", "产品分类"),
    ("supplyType", "供货类型"),
    ("origin", "产地"),
    ("factoryCode", "厂号"),
    ("part", "部位"),
    ("feedingMode", "饲养方式"),
    # ── 市场数据字典 (v1.2 新增) ────────────────────────────────────────────
    ("currencyType", "货币类型"),
    ("grade", "等级"),
    ("priceType", "价格类型"),
]

_PRESET_ITEMS = [
    ("status", "启用", "1", 1, ""),
    ("status", "禁用", "2", 2, ""),
    ("sex", "男", "1", 1, ""),
    ("sex", "女", "2", 2, ""),
    ("sex", "未知", "0", 3, ""),
    ("i18nScope", "前端", "1", 1, ""),
    ("i18nScope", "后端", "2", 2, ""),
    ("i18nScope", "全局", "3", 3, ""),
    ("roleStatus", "启用", "1", 1, ""),
    ("roleStatus", "禁用", "0", 2, ""),
    ("deptStatus", "正常", "1", 1, "success"),
    ("deptStatus", "停用", "2", 2, "danger"),
    ("menuType", "目录", "1", 1, ""),
    ("menuType", "菜单", "2", 2, ""),
    ("menuType", "按钮", "3", 3, ""),
    ("menuStatus", "显示", "1", 1, ""),
    ("menuStatus", "隐藏", "0", 2, ""),
    ("loginStatus", "成功", "success", 1, ""),
    ("loginStatus", "失败", "failed", 2, ""),
    ("loginStatus", "被阻止", "blocked", 3, ""),
    ("articleStatus", "已发布", "published", 1, ""),
    ("articleStatus", "草稿", "draft", 2, ""),
    ("articleStatus", "已归档", "archived", 3, ""),
    ("articleCategory", "资讯", "news", 1, ""),
    ("articleCategory", "教程", "tutorial", 2, ""),
    ("articleCategory", "技术文档", "doc", 3, ""),
    ("articleCategory", "行业动态", "industry", 4, ""),
    ("logType", "系统日志", "system", 1, ""),
    ("logType", "操作日志", "operation", 2, ""),
    ("logType", "安全日志", "security", 3, ""),
    ("logType", "访问日志", "access", 4, ""),
    ("logLevel", "INFO", "info", 1, ""),
    ("logLevel", "WARN", "warn", 2, ""),
    ("logLevel", "ERROR", "error", 3, ""),
    ("logLevel", "DEBUG", "debug", 4, ""),
    ("operationType", "新增", "create", 1, ""),
    ("operationType", "修改", "update", 2, ""),
    ("operationType", "删除", "delete", 3, ""),
    ("operationType", "查询", "query", 4, ""),
    ("yesNo", "是", "1", 1, ""),
    ("yesNo", "否", "0", 2, ""),
    ("showHide", "显示", "1", 1, ""),
    ("showHide", "隐藏", "0", 2, ""),
    ("crawlerStatus", "运行中", "running", 1, ""),
    ("crawlerStatus", "已停止", "stopped", 2, ""),
    ("crawlerStatus", "已完成", "completed", 3, ""),
    ("crawlerStatus", "失败", "failed", 4, ""),
    ("customerType", "潜在客户", "potential", 1, ""),
    ("customerType", "正式客户", "formal", 2, ""),
    ("customerType", "VIP客户", "vip", 3, ""),
    ("customerType", "流失客户", "lost", 4, ""),
    # ── 市场数据字典项 ──────────────────────────────────────────────────────
    # 产品分类
    ("productCategory", "牛产品", "牛产品", 1, "warning"),
    ("productCategory", "牛", "牛", 2, "warning"),
    ("productCategory", "猪产品", "猪产品", 3, "danger"),
    ("productCategory", "猪", "猪", 4, "danger"),
    ("productCategory", "羊产品", "羊产品", 5, ""),
    ("productCategory", "羊", "羊", 6, ""),
    ("productCategory", "鸡产品", "鸡产品", 7, "success"),
    ("productCategory", "鸭产品", "鸭产品", 8, "primary"),
    ("productCategory", "水产品", "水产品", 9, "info"),
    ("productCategory", "其它肉类", "其它肉类", 10, ""),
    ("productCategory", "加工调理", "加工调理", 11, ""),
    ("productCategory", "机械设备", "机械设备", 12, "info"),
    ("productCategory", "禽产品", "禽产品", 13, "success"),
    ("productCategory", "其他", "其他", 99, "info"),
    # 供货类型
    ("supplyType", "现货", "现货", 1, "success"),
    ("supplyType", "期货", "期货", 2, "warning"),
    ("supplyType", "远期现货", "远期现货", 3, ""),
    ("supplyType", "其他", "其他", 99, "info"),
    # 产地
    ("origin", "巴西", "巴西", 1, "primary"),
    ("origin", "澳大利亚", "澳大利亚", 2, "success"),
    ("origin", "乌拉圭", "乌拉圭", 3, "warning"),
    ("origin", "阿根廷", "阿根廷", 4, "danger"),
    ("origin", "新西兰", "新西兰", 5, "primary"),
    ("origin", "美国", "美国", 6, ""),
    ("origin", "加拿大", "加拿大", 7, "success"),
    ("origin", "智利", "智利", 8, "warning"),
    ("origin", "哥斯达黎加", "哥斯达黎加", 9, ""),
    ("origin", "尼加拉瓜", "尼加拉瓜", 10, "info"),
    ("origin", "墨西哥", "墨西哥", 11, ""),
    ("origin", "中国", "中国", 12, "danger"),
    # 饲养方式
    ("feedingMode", "草饲", "草饲", 1, "success"),
    ("feedingMode", "谷饲", "谷饲", 2, "primary"),
    ("feedingMode", "草谷混合", "草谷混合", 3, "warning"),
    ("feedingMode", "其他", "其他", 99, "info"),
    # ── 货币类型 ────────────────────────────────────────────────────────────
    ("currencyType", "人民币", "CNY", 1, ""),
    ("currencyType", "美元", "USD", 2, ""),
    ("currencyType", "欧元", "EUR", 3, ""),
    ("currencyType", "巴西雷亚尔", "BRL", 4, ""),
    ("currencyType", "澳元", "AUD", 5, ""),
    ("currencyType", "新西兰元", "NZD", 6, ""),
    ("currencyType", "阿根廷比索", "ARS", 7, ""),
    ("currencyType", "乌拉圭比索", "UYU", 8, ""),
    ("currencyType", "加元", "CAD", 9, ""),
    ("currencyType", "墨西哥比索", "MXN", 10, ""),
    ("currencyType", "智利比索", "CLP", 11, ""),
    ("currencyType", "其他", "OTHER", 99, "info"),
    # ── 等级 ────────────────────────────────────────────────────────────────
    ("grade", "A级", "A", 1, "success"),
    ("grade", "B级", "B", 2, "warning"),
    ("grade", "C级", "C", 3, "danger"),
    ("grade", "其他", "OTHER", 99, "info"),
    # ── 价格类型 ────────────────────────────────────────────────────────────
    ("priceType", "到岸价", "CIF", 1, ""),
    ("priceType", "离岸价", "FOB", 2, ""),
    ("priceType", "现货价", "SPOT", 3, ""),
    ("priceType", "期货价", "FUTURES", 4, ""),
    ("priceType", "其他", "OTHER", 99, ""),
]


class DictRepository:
    """Dict 数据访问层。"""

    def init_db(self) -> None:
        """初始化数据库表。"""
        import logging

        logger = logging.getLogger(__name__)

        conn = _db_conn()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS dict_types (
                    id         TEXT PRIMARY KEY,
                    name       TEXT NOT NULL,
                    code       TEXT NOT NULL UNIQUE,
                    status     TEXT DEFAULT '1',
                    remark     TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS dict_items (
                    id         TEXT PRIMARY KEY,
                    type_id    TEXT NOT NULL,
                    label      TEXT NOT NULL,
                    value      TEXT NOT NULL,
                    color      TEXT,
                    sort       INTEGER DEFAULT 0,
                    status     TEXT DEFAULT '1',
                    remark     TEXT,
                    i18n_scope TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_dict_items_type_id ON dict_items(type_id);
                CREATE INDEX IF NOT EXISTS idx_dict_items_sort    ON dict_items(sort ASC);
            """
            )
            conn.commit()

            row = conn.execute("SELECT COUNT(*) FROM dict_types").fetchone()
            count = int(row[0]) if row and row[0] is not None else 0
            if count == 0:
                now = utc_now_iso()
                type_id_map = {}
                for code, name in _PRESET_TYPES:
                    tid = _gen_id()
                    type_id_map[code] = tid
                    conn.execute(
                        "INSERT OR IGNORE INTO dict_types (id,name,code,status,remark,created_at,updated_at) VALUES (?,?,?,?,?,?,?)",
                        [tid, name, code, "1", "", now, now],
                    )
                for type_code, label, value, sort, color in _PRESET_ITEMS:
                    tid = type_id_map.get(type_code)
                    if not tid:
                        continue
                    iid = _gen_id()
                    conn.execute(
                        """INSERT OR IGNORE INTO dict_items
                        (id,type_id,label,value,color,sort,status,remark,i18n_scope,created_at,updated_at)
                        VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                        [iid, tid, label, value, color, sort, "1", "", "", now, now],
                    )
                conn.commit()
                logger.info("[字典] 预置字典数据初始化完成")
            else:
                # 增量补充：已有数据但新增的 dict type / item 不存在时补入
                self._seed_missing_types_and_items(conn)
        finally:
            conn.close()

    def _seed_missing_types_and_items(self, conn: sqlite3.Connection) -> None:
        """增量补充缺失的字典类型和字典项（如市场数据字典），并同步已有项的 color。"""
        import logging

        logger = logging.getLogger(__name__)

        existing_codes = {row[0] for row in conn.execute("SELECT code FROM dict_types").fetchall()}
        missing_types = [(code, name) for code, name in _PRESET_TYPES if code not in existing_codes]

        now = utc_now_iso()
        type_id_map: dict[str, str] = {}  # code → id
        for row in conn.execute("SELECT id, code FROM dict_types"):
            type_id_map[row[1]] = row[0]

        # 插入缺失的 dict types
        for code, name in missing_types:
            tid = _gen_id()
            type_id_map[code] = tid
            conn.execute(
                "INSERT OR IGNORE INTO dict_types (id,name,code,status,remark,created_at,updated_at) VALUES (?,?,?,?,?,?,?)",
                [tid, name, code, "1", "", now, now],
            )

        # 补充缺失的 dict items + 同步已有项的 color
        updated_count = 0
        for type_code, label, value, sort, color in _PRESET_ITEMS:
            tid = type_id_map.get(type_code)
            if not tid:
                continue
            existing = conn.execute(
                "SELECT id, color FROM dict_items WHERE type_id=? AND value=?",
                [tid, value],
            ).fetchone()
            if existing:
                # 已存在：若 color 为空而预设有值，则更新
                if color and not existing[1]:
                    conn.execute(
                        "UPDATE dict_items SET color=?, updated_at=? WHERE id=?",
                        [color, now, existing[0]],
                    )
                    updated_count += 1
                continue
            # 不存在：插入
            iid = _gen_id()
            conn.execute(
                """INSERT OR IGNORE INTO dict_items
                (id,type_id,label,value,color,sort,status,remark,i18n_scope,created_at,updated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                [iid, tid, label, value, color, sort, "1", "", "", now, now],
            )
        conn.commit()
        logger.info(f"[字典] 增量补充 {len(missing_types)} 个字典类型，同步 {updated_count} 个项颜色完成")

    # ── 字典类型 ──────────────────────────────────────────────────────────

    def list_dict_types(
        self,
        name: str | None = None,
        code: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[dict], int]:
        """获取字典类型列表。"""
        conn = _db_conn()
        try:
            where, params = [], []
            if name:
                where.append("name LIKE ?")
                params.append(f"%{name}%")
            if code:
                where.append("code LIKE ?")
                params.append(f"%{code}%")
            if status:
                where.append("status = ?")
                params.append(status)
            w = ("WHERE " + " AND ".join(where)) if where else ""
            offset = (page - 1) * page_size
            row = conn.execute("SELECT COUNT(*) FROM dict_types " + w, params).fetchone()
            total = int(row[0]) if row and row[0] is not None else 0
            rows = conn.execute(
                "SELECT * FROM dict_types " + w + " ORDER BY created_at DESC LIMIT ? OFFSET ?",
                params + [page_size, offset],
            ).fetchall()
            return [_row_to_dict(r) for r in rows], total
        finally:
            conn.close()

    def create_dict_type(self, data: dict) -> str:
        """创建字典类型。"""
        type_id = _gen_id()
        now = utc_now_iso()
        conn = _db_conn()
        try:
            conn.execute(
                "INSERT INTO dict_types (id,name,code,status,remark,created_at,updated_at) VALUES (?,?,?,?,?,?,?)",
                [
                    type_id,
                    data.get("name"),
                    data.get("code"),
                    data.get("status") or "1",
                    data.get("remark") or "",
                    now,
                    now,
                ],
            )
            conn.commit()
            return type_id
        finally:
            conn.close()

    def update_dict_type(self, type_id: str, data: dict) -> None:
        """更新字典类型。"""
        now = utc_now_iso()
        conn = _db_conn()
        try:
            conn.execute(
                "UPDATE dict_types SET name=?,code=?,status=?,remark=?,updated_at=? WHERE id=?",
                [data.get("name"), data.get("code"), data.get("status"), data.get("remark"), now, type_id],
            )
            conn.commit()
        finally:
            conn.close()

    def delete_dict_type(self, type_id: str) -> None:
        """删除字典类型。"""
        conn = _db_conn()
        try:
            conn.execute("DELETE FROM dict_types WHERE id=?", [type_id])
            conn.commit()
        finally:
            conn.close()

    def load_all_dicts(self) -> dict:
        """一次性加载全量字典类型和字典项，供前端初始化使用。
        返回 { "types": [...], "items": [...] }
        """
        conn = _db_conn()
        try:
            types_rows = conn.execute("SELECT * FROM dict_types WHERE status='1' ORDER BY created_at ASC").fetchall()
            items_rows = conn.execute("SELECT * FROM dict_items WHERE status='1' ORDER BY sort ASC").fetchall()
            return {
                "types": [_row_to_dict(r) for r in types_rows],
                "items": [_row_to_dict(r) for r in items_rows],
            }
        finally:
            conn.close()

    # ── 字典项 ────────────────────────────────────────────────────────────

    def list_dict_items(
        self,
        type_id: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 100,
    ) -> tuple[list[dict], int]:
        """获取字典项列表。"""
        conn = _db_conn()
        try:
            where, params = [], []
            if type_id:
                where.append("type_id = ?")
                params.append(type_id)
            if status:
                where.append("status = ?")
                params.append(status)
            w = ("WHERE " + " AND ".join(where)) if where else ""
            offset = (page - 1) * page_size
            row = conn.execute("SELECT COUNT(*) FROM dict_items " + w, params).fetchone()
            total = int(row[0]) if row and row[0] is not None else 0
            rows = conn.execute(
                "SELECT * FROM dict_items " + w + " ORDER BY sort ASC LIMIT ? OFFSET ?",
                params + [page_size, offset],
            ).fetchall()
            return [_row_to_dict(r) for r in rows], total
        finally:
            conn.close()

    def create_dict_item(self, data: dict) -> str:
        """创建字典项。"""
        item_id = _gen_id()
        now = utc_now_iso()
        conn = _db_conn()
        try:
            conn.execute(
                """INSERT INTO dict_items
                (id,type_id,label,value,color,sort,status,remark,i18n_scope,created_at,updated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                [
                    item_id,
                    data.get("type_id") or data.get("typeId"),
                    data.get("label"),
                    data.get("value"),
                    data.get("color") or "",
                    data.get("sort") or 0,
                    data.get("status") or "1",
                    data.get("remark") or "",
                    data.get("i18n_scope") or data.get("i18nScope") or "",
                    now,
                    now,
                ],
            )
            conn.commit()
            return item_id
        finally:
            conn.close()

    def update_dict_item(self, item_id: str, data: dict) -> None:
        """更新字典项。"""
        now = utc_now_iso()
        conn = _db_conn()
        try:
            conn.execute(
                """UPDATE dict_items SET
                label=?,value=?,color=?,sort=?,status=?,remark=?,i18n_scope=?,updated_at=?
                WHERE id=?""",
                [
                    data.get("label"),
                    data.get("value"),
                    data.get("color"),
                    data.get("sort"),
                    data.get("status"),
                    data.get("remark"),
                    data.get("i18n_scope") or data.get("i18nScope"),
                    now,
                    item_id,
                ],
            )
            conn.commit()
        finally:
            conn.close()

    def delete_dict_item(self, item_id: str) -> None:
        """删除字典项。"""
        conn = _db_conn()
        try:
            conn.execute("DELETE FROM dict_items WHERE id=?", [item_id])
            conn.commit()
        finally:
            conn.close()

    def batch_delete_dict_items(self, ids: list[str]) -> int:
        """批量删除字典项。返回删除数量。"""
        if not ids:
            return 0
        conn = _db_conn()
        try:
            placeholders = ",".join(["?"] * len(ids))
            cur = conn.execute("DELETE FROM dict_items WHERE id IN (" + placeholders + ")", ids)
            conn.commit()
            return cur.rowcount
        finally:
            conn.close()

    # ── 合并查询 ──────────────────────────────────────────────────────────

    def get_all_dicts(self) -> dict:
        """一次查询返回所有字典类型和字典项（登录优化）。"""
        conn = _db_conn()
        try:
            type_rows = conn.execute("SELECT * FROM dict_types ORDER BY created_at ASC").fetchall()
            item_rows = conn.execute("SELECT * FROM dict_items ORDER BY sort ASC").fetchall()
            return {"types": [_row_to_dict(r) for r in type_rows], "items": [_row_to_dict(r) for r in item_rows]}
        finally:
            conn.close()


# ── 依赖注入单例 ───────────────────────────────────────────────────────────


_dict_repository: DictRepository | None = None


def get_dict_repository() -> DictRepository:
    """DictRepository 单例。"""
    global _dict_repository
    if _dict_repository is None:
        _dict_repository = DictRepository()
    return _dict_repository
