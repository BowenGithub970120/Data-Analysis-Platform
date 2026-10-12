"""
后端公共辅助函数
================
统一 Supabase 客户端懒加载、user_id 提取、SQLite 条件构建等跨 router 重复逻辑。
所有配置统一从 backend.src.shared.core.config.settings 读取。
"""

import logging  # noqa: E402
from typing import Any  # noqa: E402

from fastapi import HTTPException, Request  # noqa: E402

from backend.src.shared.core.config import settings  # noqa: E402

# ── Supabase 客户端（懒加载）─────────────────────────────────────

_supabase_client = None
logger = logging.getLogger(__name__)


class _NullSupabaseResult:
    def __init__(self, data=None):
        self.data = data if data is not None else []
        # supabase-py 的 APIResponse 暴露 count；分页查询读 resp.count，
        # 缺属性会让降级路径 AttributeError → 500（2026-10-12 契约测试实证）。
        self.count = 0


class _NullSupabaseQuery:
    """Supabase 未配置时的降级客户端

    WARNING: 所有写操作（insert/update/delete）会记录警告日志，
    因为数据实际上不会被持久化。读操作返回空结果。
    """

    def __init__(self):
        self._data = []
        self._single = False
        self._table_name = ""

    def select(self, *args, **kwargs):
        return self

    def eq(self, *args, **kwargs):
        return self

    def ilike(self, *args, **kwargs):
        return self

    def in_(self, *args, **kwargs):
        return self

    def order(self, *args, **kwargs):
        return self

    def limit(self, *args, **kwargs):
        return self

    def range(self, *args, **kwargs):
        return self

    def single(self, *args, **kwargs):
        self._single = True
        return self

    def maybe_single(self, *args, **kwargs):
        # maybe_single 与 single 的差别只在「零行时是否报错」；降级客户端
        # 一律返回空结果，不存在报错路径（2026-10-12 契约测试实证缺此方法）。
        self._single = True
        return self

    def insert(self, payload, *args, **kwargs):
        logger.warning(
            "[NullSupabase] insert 操作被静默丢弃（Supabase 未配置）。table=%s, payload_keys=%s",
            self._table_name,
            list(payload.keys())
            if isinstance(payload, dict)
            else f"list[{len(payload) if isinstance(payload, list) else '?'}]",
        )
        if isinstance(payload, list):
            self._data = payload
        elif payload is None:
            self._data = []
        else:
            self._data = [payload]
        return self

    def update(self, payload=None, *args, **kwargs):
        logger.warning("[NullSupabase] update 操作被静默丢弃（Supabase 未配置）。table=%s", self._table_name)
        if isinstance(payload, list):
            self._data = payload
        elif isinstance(payload, dict):
            self._data = [payload]
        return self

    def delete(self, *args, **kwargs):
        logger.warning("[NullSupabase] delete 操作被静默丢弃（Supabase 未配置）。table=%s", self._table_name)
        self._data = []
        return self

    def execute(self):
        if self._single and self._data:
            return _NullSupabaseResult(self._data[:1])
        return _NullSupabaseResult(self._data)


class _NullSupabaseClient:
    def table(self, table_name, *args, **kwargs):
        query = _NullSupabaseQuery()
        query._table_name = table_name
        return query


def get_supabase():
    """获取 Supabase 客户端（全局单例，懒加载）

    用法：
        from backend.src.shared.core.helpers import get_supabase  # noqa: E402
        client = get_supabase()
    """
    global _supabase_client
    if _supabase_client is not None:
        return _supabase_client
    try:
        from supabase import create_client  # noqa: E402

        url = settings.SUPABASE_URL
        key = settings.SUPABASE_SERVICE_KEY or settings.SUPABASE_KEY
        if not url or not key:
            logger.warning("Supabase 未配置，返回空客户端降级处理")
            _supabase_client = _NullSupabaseClient()
            return _supabase_client
        _supabase_client = create_client(url, key)
        return _supabase_client
    except ImportError:
        raise HTTPException(503, "supabase 包未安装，请运行 pip install supabase>=2.0.0")  # noqa: B904
    except Exception as e:
        raise HTTPException(503, f"Supabase 连接失败: {e}")  # noqa: B904


# ── user_id 提取 ──────────────────────────────────────────────────


def extract_user_id(request: Request) -> str:
    """从请求状态中提取 user_id，开发模式下允许降级匿名用户

    用法：
        from backend.src.shared.core.helpers import extract_user_id  # noqa: E402
        uid = extract_user_id(request)
    """
    uid = getattr(request.state, "user_id", None)
    if uid:
        return uid

    dev_fallback_uid = settings.DEV_USER_ID
    logger.warning("请求缺少 user_id，已降级使用开发用户: %s", dev_fallback_uid)
    return dev_fallback_uid


# ── SQLite 多值条件构建 ──────────────────────────────────────────


def build_multi_value_condition(column: str, raw: str | None) -> tuple[str | None, list[str]]:
    """构建多值筛选条件，支持逗号分隔和 __EMPTY__ 协议

    用法：
        from backend.src.shared.core.helpers import build_multi_value_condition  # noqa: E402
        cond, params = build_multi_value_condition("产地", "巴西,__EMPTY__,阿根廷")

    返回：(SQL WHERE 片段, 参数列表) 或 (None, []) 当 raw 为空时
    """
    if not raw:
        return None, []
    values = [v.strip() for v in raw.split(",") if v.strip()]
    if not values:
        return None, []
    sub_conds, sub_params = [], []
    if "__EMPTY__" in values:
        sub_conds.append(f"({column} IS NULL OR TRIM({column}) = '' OR TRIM({column}) = '-' OR TRIM({column}) = '/')")
    normal = [v for v in values if v != "__EMPTY__"]
    if normal:
        placeholders = " OR ".join([f"{column} = ?"] * len(normal))
        sub_conds.append(f"({placeholders})")
        sub_params.extend(normal)
    if not sub_conds:
        return None, []
    return "(" + " OR ".join(sub_conds) + ")", sub_params


# ── SQLite 连接辅助 ──────────────────────────────────────────────

import json as _json  # noqa: E402
import sqlite3  # 放在文件末尾避免循环导入风险  # noqa: E402
from datetime import datetime, timezone  # noqa: E402


def utc_now_iso() -> str:
    """返回当前 UTC 时间的 ISO 格式字符串（无微秒）。

    用法：
        from backend.src.shared.core.helpers import utc_now_iso  # noqa: E402
        created = utc_now_iso()
    """
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def json_dumps(value: Any) -> str:
    """将值序列化为 JSON 字符串，None/空值返回 '{}'。

    用法：
        from backend.src.shared.core.helpers import json_dumps  # noqa: E402
        serialized = json_dumps(payload)
    """
    if value is None:
        return "{}"
    return _json.dumps(value, ensure_ascii=False, default=str)


def json_loads(value: str | None, default: Any = None) -> Any:
    """安全反序列化 JSON 字符串，失败时返回 default。

    用法：
        from backend.src.shared.core.helpers import json_loads  # noqa: E402
        data = json_loads(raw_str, default={})
    """
    if not value:
        return default if default is not None else {}
    try:
        return _json.loads(value)
    except (_json.JSONDecodeError, TypeError):
        return default if default is not None else {}


def get_sqlite_connection(db_path: str, label: str = "数据库", auto_create: bool = False) -> sqlite3.Connection:
    """获取 SQLite 连接（含 PRAGMA 优化配置）

    用法：
        from backend.src.shared.core.helpers import get_sqlite_connection  # noqa: E402
        conn = get_sqlite_connection("/path/to.db", "市场数据")
        # 如果数据库文件可能不存在，使用 auto_create=True
        conn = get_sqlite_connection("/path/to.db", "市场数据", auto_create=True)
    """
    import os as _os  # noqa: E402

    if not _os.path.exists(db_path):
        if auto_create:
            # 确保父目录存在
            _os.makedirs(_os.path.dirname(db_path), exist_ok=True)
            # 创建空文件（SQLite 会在连接时初始化）
            with open(db_path, "wb"):
                pass
        else:
            raise HTTPException(503, f"{label}文件不存在: {db_path}")
    conn = sqlite3.connect(db_path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


def row_to_dict(row: sqlite3.Row) -> dict:
    """sqlite3.Row → dict 转换"""
    return dict(row)
