"""``logs.py`` 正文截断与 ``shrink_logs.py`` 存量治理的一致性契约。

为什么需要这份契约
------------------
库里同一列会有**两种写入路径**：

* 新增记录 → ``logs.serialize_body()``（Python 侧截断）
* 存量记录 → ``shrink_logs.py`` 的 ``TRUNCATE_SQL``（SQL 侧截断，一次性治理）

两条路径必须产出**逐字节相同**的标记，否则库里会永久混着两种格式，
后续想按标记筛选"被截断过的行"就写不出可靠的 SQL 了。

同理，脚本的 ``DEFAULT_BODY_LIMIT`` 与运行时常量 ``MAX_LOGGED_BODY_CHARS``
必须一致 —— 否则存量按 A 截、新增按 B 截，上限形同虚设。
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
for _p in (BACKEND_DIR, BACKEND_DIR / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import shrink_logs  # noqa: E402

from src.shared.core.logs import (  # noqa: E402
    MAX_LOGGED_BODY_CHARS,
    TRUNCATION_MARKER_PREFIX,
    serialize_body,
)


class TestSerializeBody:
    """新增路径：Python 侧截断。"""

    def test_short_body_kept_verbatim(self):
        assert serialize_body({"a": 1}) == '{"a": 1}'

    def test_non_ascii_is_not_escaped(self):
        # ensure_ascii=False：中文原样落库，既省空间也可读
        assert serialize_body({"地区": "内蒙古"}) == '{"地区": "内蒙古"}'

    def test_string_body_passes_through(self):
        assert serialize_body('{"raw": true}') == '{"raw": true}'

    def test_falsy_becomes_none(self):
        for falsy in (None, {}, [], "", 0):
            assert serialize_body(falsy) is None

    def test_over_limit_is_truncated_with_marker(self):
        payload = "x" * 5000
        out = serialize_body(payload)
        assert out is not None
        assert out.startswith("x" * MAX_LOGGED_BODY_CHARS)
        assert out.endswith(f"…[truncated, original={len(payload)} chars]")

    def test_exactly_at_limit_is_not_truncated(self):
        payload = "x" * MAX_LOGGED_BODY_CHARS
        assert serialize_body(payload) == payload

    def test_unserializable_object_falls_back_to_str(self):
        """写日志失败绝不能影响业务请求 —— default=str 兜底。"""

        class Weird:
            def __repr__(self) -> str:
                return "<weird>"

        assert serialize_body({"o": Weird()}) == '{"o": "<weird>"}'


class TestShrinkContract:
    """新增路径与存量路径的一致性契约。"""

    def test_script_limit_matches_runtime_constant(self):
        assert shrink_logs.DEFAULT_BODY_LIMIT == MAX_LOGGED_BODY_CHARS

    def test_marker_prefix_matches_runtime_constant(self):
        assert shrink_logs.TRUNCATION_MARKER_PREFIX == TRUNCATION_MARKER_PREFIX

    def test_body_columns_cover_api_access_logs(self):
        assert ("api_access_logs", "request_body") in shrink_logs.BODY_COLUMNS
        assert ("api_access_logs", "response_body") in shrink_logs.BODY_COLUMNS

    @staticmethod
    def _apply_truncate_sql(payload: str, times: int = 1) -> str:
        """建库 → 插入 → 对同一行连续执行 ``times`` 次截断 → 返回最终值。"""
        conn = sqlite3.connect(":memory:")
        try:
            conn.execute("CREATE TABLE api_access_logs (id INTEGER PRIMARY KEY, request_body TEXT)")
            conn.execute("INSERT INTO api_access_logs (request_body) VALUES (?)", (payload,))
            sql = shrink_logs.TRUNCATE_SQL.format(table="api_access_logs", column="request_body")
            for _ in range(times):
                conn.execute(sql, shrink_logs.truncate_params(MAX_LOGGED_BODY_CHARS))
            return conn.execute("SELECT request_body FROM api_access_logs").fetchone()[0]
        finally:
            conn.close()

    def test_truncate_sql_produces_same_marker_as_runtime(self):
        """存量（SQL）与新增（Python）的截断结果必须逐字节相同。"""
        payload = "y" * 5000
        assert self._apply_truncate_sql(payload) == serialize_body(payload)

    def test_truncate_sql_leaves_short_rows_untouched(self):
        payload = "z" * 100
        assert self._apply_truncate_sql(payload) == payload

    def test_truncate_sql_is_idempotent(self):
        """重复执行不得嵌套标记。

        截断后的行长度（2,048 + 标记约 36 字符）**仍然大于上限**，所以若不排除
        已带标记的行，第二次执行会再截一刀，叠成 ``…[truncated…[truncated…``。
        这是 2026-09-24 首跑后复跑时实测到的真实缺陷。
        """
        payload = "y" * 5000
        once = self._apply_truncate_sql(payload)
        assert once.count(TRUNCATION_MARKER_PREFIX) == 1
        assert self._apply_truncate_sql(payload, times=3) == once

    def test_serialize_body_is_idempotent(self):
        """运行时不变量：已截断的文本再进一次不发生二次截断。"""
        payload = "x" * 5000
        once = serialize_body(payload)
        assert once is not None
        assert once.count(TRUNCATION_MARKER_PREFIX) == 1
        assert serialize_body(once) == once

    def test_redundant_indexes_all_name_a_keeper(self):
        """每条待删索引都必须指定「等价索引」——DROP 的前置保护，不能删掉唯一索引。"""
        for name, keeper, why in shrink_logs.REDUNDANT_INDEXES:
            assert name != keeper
            assert why, f"{name} 缺少删除依据说明"
