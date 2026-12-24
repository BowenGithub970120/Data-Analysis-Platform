"""
数据库模块工厂 - 统一入口
提供基础的数据库连接和通用工具函数
各业务模块：article_db, wechat_db, monitor_db, system_db

[WARN] ADR-001: get_conn() 已标记为 deprecated，新代码使用 backend.src.apps.industry_news_crawler.infrastructure.persistence.session.get_session()
"""

import hashlib
import logging
from contextlib import contextmanager

from sqlalchemy import text
from sqlalchemy.engine import CursorResult

from backend.src.apps.industry_news_crawler.infrastructure.persistence.session import get_session as _get_session

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────
# 兼容层：ConnCompat 提供 sqlite3.Connection 风格的接口
# 底层使用 SQLAlchemy Session，实现零破坏性迁移
# ─────────────────────────────────────────────


class _CompatRow(dict):
    """sqlite3.Row 风格的行对象：同时支持**列名**与**下标**访问。

    为什么不能直接返回 dict 或 tuple：
      - 返回 dict → ``fetchone()[0]`` 抛 KeyError: 0（sqlite3 的下标风格全废，
        wechat_db / article_db / article_stats_mv 共 5 处依赖它）。
      - 返回 tuple → 列名访问 ``row["cifer_running"]`` 全废，且 ``dict(row)``
        在纯 tuple 上直接报错（system_db:212 / wechat_db:109 依赖 dict(row)）。

    sqlite3 官方提供的 ``sqlite3.Row`` 正是这个"两种访问都支持"的语义，
    且它同时支持 ``dict(row)`` 与 ``keys()``。这里继承 dict 以保留 dict(row)
    可用性，再叠加下标访问，等价于 sqlite3.Row。
    """

    __slots__ = ("_values",)

    def __init__(self, mapping):
        super().__init__(mapping)
        self._values = tuple(mapping.values())

    def __getitem__(self, key):
        # 下标（含负数）→ 按列顺序取值，sqlite3 语义
        if isinstance(key, int):
            return self._values[key]
        # slice 也要走下标语义
        if isinstance(key, slice):
            return self._values[key]
        return super().__getitem__(key)


class _FakeCursor:
    """模拟 sqlite3.Cursor 接口"""

    def __init__(self, session, result: CursorResult = None):
        self._session = session
        self._result = result
        self.rowcount = result.rowcount if result else 0
        self.lastrowid = None
        self._rows = None

    def execute(self, sql: str, params=None):
        """执行 SQL，兼容 sqlite3.Cursor.execute() 的 ? 占位符"""
        if params is None:
            params = ()
        elif not isinstance(params, (tuple, list)):
            params = (params,)

        # ? 占位符 → :param_N 命名占位符
        param_dict = {}
        sql_converted = sql
        for i, _ in enumerate(params):
            pname = f"__p{i}"
            param_dict[pname] = params[i]
            sql_converted = sql_converted.replace("?", f":{pname}", 1)

        self._result = self._session.execute(text(sql_converted), param_dict)
        self.rowcount = self._result.rowcount
        self.lastrowid = self._result.lastrowid
        return self

    def executemany(self, sql: str, seq_of_params):
        """批量执行，兼容 sqlite3.Cursor.executemany()"""
        for params in seq_of_params:
            self.execute(sql, params)
        self.rowcount = len(seq_of_params)
        return self

    def executescript(self, _sql: str):
        """批量脚本执行（stmt by stmt）"""
        for stmt in _sql.split(";"):
            stmt = stmt.strip()
            if stmt:
                self.execute(stmt)
        self._session.commit()

    def fetchone(self):
        # sqlite3.Cursor.fetchone() 无行时返回 None（不是空 tuple），
        # 调用方普遍写 `if row:` / `int(row[0]) if row else 0`，故保持 None。
        row = self._result.fetchone() if self._result else None
        return _CompatRow(row._mapping) if row is not None else None

    def fetchall(self):
        rows = self._result.fetchall() if self._result else []
        return [_CompatRow(r._mapping) for r in rows]

    def close(self):
        pass


class ConnCompat:
    """提供 sqlite3.Connection 风格的接口，底层使用 SQLAlchemy Session"""

    def __init__(self, session):
        self._session = session

    def cursor(self):
        return _FakeCursor(self._session)

    def execute(self, sql: str, params=None):
        c = self.cursor()
        c.execute(sql, params)
        return c

    def commit(self):
        self._session.commit()

    def rollback(self):
        self._session.rollback()

    def close(self):
        self._session.close()


# ─────────────────────────────────────────────
# 缓存（各模块共享）
# ─────────────────────────────────────────────
_stats_cache: dict = {}
_stats_cache_time: float = 0.0
_STATS_CACHE_TTL = 60  # 秒


# ─────────────────────────────────────────────
# 基础工具函数
# ─────────────────────────────────────────────


def normalize_url(url: str) -> str:
    """规范化 URL 用于去重：去 UTM 参数、统一尾斜杠、小写 scheme/域名。

    2026-12-24 P2：同一篇文章常因 ?utm_source=...、尾部 ``/``、域名大小写不同
    被 MD5 当成不同 URL，导致重复入库。此函数在 get_url_hash 与
    DuplicateFilterPipeline 的内存去重 key 间统一使用。
    """
    from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

    parsed = urlparse((url or "").strip())
    # 小写 scheme 与域名
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    # 去 UTM 参数（utm_source / utm_medium / utm_campaign 等）
    query = urlencode([(k, v) for k, v in parse_qsl(parsed.query) if not k.startswith("utm_")])
    # 统一尾斜杠（去掉多余的，根路径保留单个 /）
    path = parsed.path.rstrip("/") or "/"
    return urlunparse((scheme, netloc, path, "", query, ""))


def get_url_hash(url: str) -> str:
    """计算 URL 的 MD5 哈希，用于去重（先经 normalize_url 规范化）"""
    return hashlib.md5(normalize_url(url).encode("utf-8")).hexdigest()


@contextmanager
def get_conn(max_retries: int = 5, base_delay: float = 0.5):
    """
    数据库连接上下文管理器 [WARN] ADR-001: 底层已迁移到 SQLAlchemy Session

    返回 ConnCompat 对象，提供 sqlite3.Connection 兼容接口。
    所有现有 db_modules 代码无需修改即可运行。

    新代码应直接使用：
        from backend.src.apps.industry_news_crawler.infrastructure.persistence.session import get_session
    """
    import time

    last_error = None

    for attempt in range(max_retries):
        try:
            with _get_session() as session:
                yield ConnCompat(session)
            return
        except Exception as e:
            last_error = e
            if attempt < max_retries - 1:
                delay = base_delay * (2**attempt)
                logger.debug(f"[get_conn] 连接重试中（{attempt + 1}/{max_retries}）...")
                time.sleep(delay)
            else:
                logger.error(f"[get_conn] 数据库连接失败（已重试 {max_retries} 次）: {last_error}")

    raise ConnectionError(f"无法连接数据库: {last_error}")


def invalidate_stats_cache():
    """使统计缓存失效"""
    global _stats_cache_time
    _stats_cache_time = 0.0


def is_chinese(text: str, threshold: float = 0.15) -> bool:
    """
    判断字符串中中文字符占比是否超过阈值。
    统一工具函数，消除 article_db / translator / pipelines 中的四处重复实现。

    Args:
        text: 待检测字符串
        threshold: 中文字符比例阈值，默认 0.15（即 >15% 视为含中文）
    Returns:
        True 表示中文比例超过阈值
    """
    if not text:
        return False
    ratio = sum(1 for c in text if "\u4e00" <= c <= "\u9fff") / max(len(text), 1)
    return ratio > threshold


# ─────────────────────────────────────────────
# 主数据库初始化（调用各模块的 init 函数）
# ─────────────────────────────────────────────


def init_db():
    """
    初始化数据库，创建所有表结构。

    ADR-001: 现在使用 backend.src.apps.industry_news_crawler.infrastructure.persistence.session.init_all_tables()
    替代各模块的 init_*_db() 单独建表。
    """
    from backend.src.apps.industry_news_crawler.infrastructure.persistence.session import init_all_tables

    init_all_tables()

    # 运行各模块的 init 进行数据迁移/填充（仅保留数据操作，不创建表）
    from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.article_db import init_article_db
    from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.filter_db import init_filter_db
    from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.monitor_db import init_monitor_db
    from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.system_db import init_system_db
    from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.wechat_db import init_wechat_db

    # 这些 init 函数现在只执行迁移和种子数据（表创建由 ORM 完成）
    init_article_db()
    init_wechat_db()
    init_monitor_db()
    init_system_db()
    init_filter_db()


# ─────────────────────────────────────────────
# 导出缓存相关
# ─────────────────────────────────────────────
__all__ = [
    "get_conn",
    "get_url_hash",
    "normalize_url",
    "init_db",
    "invalidate_stats_cache",
    "is_chinese",
    "_stats_cache",
    "_stats_cache_time",
    "_STATS_CACHE_TTL",
]
