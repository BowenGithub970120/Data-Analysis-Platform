"""事故回归契约测试 —— Crawler「一键更新全部数据源」4 源失败 + 2 架构缺陷。

覆盖 2026-08-23 fetch-all 事故（见 deliverables/engineering-assurance/
incident-crawler-fetchall-failures-2026-08-23.md）暴露的测试缺口 G1-G4：

- G1  ams_lmr 字段契约：USDA AMS API 新旧字段（report_date / report_date_end）都能写入，
       report_date 优先、report_date_end 兜底。
- G2  fetch_state 列数一致性扫描：全 adapter 的 fetch_state DDL 与 INSERT 列数静态断言，
       任何 adapter 未来再改 schema 都会在此失败。
- G3  fetch-all 并发锁契约：同 DB（cattle_usa.db）的源共享同一把锁，不同 DB 的源互不干扰，
       且锁 key 必须是真实 DB 路径（不得退化为 "unknown" 单锁）。
- G4  crawl_log 写端契约：fetch_source 成功/失败/跳过路径都必须写采集日志。

说明：被测代码由其他成员修复中；本测试以「修复后应满足的契约」为准。
若某用例因被测代码尚未修复而失败，属预期，报告时会标注。
"""

from __future__ import annotations

import asyncio
import os
import re
import sqlite3
from datetime import datetime
from typing import Any

import pytest

from backend.src.apps.crawler.cattle_global.domain.entities import (
    DataSource,
    FetchResult,
)
from backend.src.apps.crawler.cattle_global.domain.services import CattleGlobalDomainService
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.usda_ams_lmr import (
    _LMR_CATTLE_PRICES_DDL,
    _LMR_PRICES_DDL,
    _insert_cattle_price,
)
from backend.src.apps.crawler.cattle_global.infrastructure.collectors import COLLECTOR_REGISTRY
from backend.src.apps.crawler.cattle_global.infrastructure.repositories._base_repositories import _SOURCE_META
from backend.src.apps.crawler.cattle_global.infrastructure.repositories.crawl_log_repository import CrawlLogRepository
from backend.src.db.models.crawl_log import CrawlStatus
from backend.src.shared.core.config import settings

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# G1 — ams_lmr 字段契约
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.fixture
def ams_conn() -> sqlite3.Connection:
    """in-memory SQLite 连接，包含 _insert_cattle_price 依赖的两张表。"""
    conn = sqlite3.connect(":memory:")
    conn.execute(_LMR_CATTLE_PRICES_DDL)
    conn.execute(_LMR_PRICES_DDL)
    conn.commit()
    return conn


def _row_count(conn: sqlite3.Connection, table: str) -> int:
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


class TestG1AmsLmrFieldContract:
    """USDA AMS slug 2656 上游字段 report_date→report_date_end 未适配回归测试。

    事故：新 API 只返回 report_date_end（无 report_date），旧代码 `item.get("report_date")`
    取到空串 → 31025 行全部 `ValueError("Missing report_date")` 计为 errors。

    契约（修复后）：
    1. 含 report_date 的旧格式 → 正常写入，report_date 取旧字段；
    2. 只含 report_date_end 的新格式 → 正常写入且不抛 ValueError，report_date 兜底取新字段；
    3. 两字段同时存在 → report_date 优先；
    4. 两字段都缺失 → 仍抛 ValueError（拒绝写入无日期脏数据）。
    """

    SLUG = "2656"

    def _old_item(self) -> dict[str, Any]:
        return {
            "report_date": "08/21/2026",
            "category": "Steers",
            "quality_grade": "Choice",
            "weight_range": "1100-1300",
            "trade_type": "Formula",
            "price_dollars_per_cwt": 182.5,
            "head_count": 100,
        }

    def _new_item(self) -> dict[str, Any]:
        return {
            "report_date_end": "08/22/2026",
            "class_description": "Steers",
            "grade_description": "Choice",
            "weight_range_low": 1100,
            "weight_range_high": 1300,
            "selling_basis_description": "Formula",
            "weighted_avg_price": 183.0,
            "head_count": 120,
        }

    def test_old_format_writes_report_date(self, ams_conn: sqlite3.Connection) -> None:
        """旧格式（report_date）应成功写入，无 ValueError。"""
        result = _insert_cattle_price(ams_conn, self._old_item(), self.SLUG)
        assert result is True
        row = ams_conn.execute(
            "SELECT report_date, report_slug, price_dollars_per_cwt FROM ams_lmr_cattle_prices"
        ).fetchone()
        assert row is not None
        assert row[0] == "2026-08-21"  # MM/DD/YYYY → YYYY-MM-DD
        assert row[1] == self.SLUG
        assert row[2] == 182.5

    def test_new_format_only_report_date_end_writes(self, ams_conn: sqlite3.Connection) -> None:
        """新格式只含 report_date_end 时应兜底写入，不抛 ValueError（事故回归点）。"""
        result = _insert_cattle_price(ams_conn, self._new_item(), self.SLUG)
        assert result is True
        row = ams_conn.execute(
            "SELECT report_date, report_slug, price_dollars_per_cwt, category, quality_grade FROM ams_lmr_cattle_prices"
        ).fetchone()
        assert row is not None
        # report_date 兜底取 report_date_end 的归一化值
        assert row[0] == "2026-08-22"
        assert row[1] == self.SLUG
        assert row[2] == 183.0
        # 新 API 字段映射到旧 DB 字段
        assert row[3] == "Steers"
        assert row[4] == "Choice"

    def test_report_date_takes_priority_over_report_date_end(self, ams_conn: sqlite3.Connection) -> None:
        """两字段同时存在时 report_date 优先。"""
        item = self._old_item()
        item["report_date_end"] = "08/25/2026"
        _insert_cattle_price(ams_conn, item, self.SLUG)
        row = ams_conn.execute("SELECT report_date FROM ams_lmr_cattle_prices").fetchone()
        assert row[0] == "2026-08-21"

    def test_missing_both_dates_still_raises(self, ams_conn: sqlite3.Connection) -> None:
        """两字段都缺失时仍抛 ValueError，拒绝写入无日期脏数据。"""
        with pytest.raises(ValueError, match="report_date"):
            _insert_cattle_price(ams_conn, {"category": "Steers"}, self.SLUG)
        assert _row_count(ams_conn, "ams_lmr_cattle_prices") == 0

    def test_no_price_row_is_skipped_not_error(self, ams_conn: sqlite3.Connection) -> None:
        """slug 2656 无价格字段的行应返回 False（外层计 skipped），不抛错、不写价格表。"""
        item = self._new_item()
        item.pop("weighted_avg_price", None)
        item.pop("price_dollars_per_cwt", None)
        result = _insert_cattle_price(ams_conn, item, self.SLUG)
        assert result is False
        assert _row_count(ams_conn, "ams_lmr_cattle_prices") == 0


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# G2 — fetch_state 列数一致性扫描（全 adapter）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

ADAPTERS_DIR = os.path.join(os.path.dirname(__file__), "..", "infrastructure", "adapters")

# 事故后统一迁移目标 schema（含 last_data_date，见 incident #2/#3/#5）
CANONICAL_FETCH_STATE_COLS = (
    "source",
    "dataset",
    "slice_key",
    "completed",
    "row_count",
    "updated_at",
    "last_data_date",
)


def _split_top_level(s: str, sep: str = ",") -> list[str]:
    """按顶层分隔符拆分，跳过引号字符串与括号嵌套（SQL 解析辅助）。"""
    parts: list[str] = []
    depth = 0
    cur = ""
    i = 0
    n = len(s)
    instr: str | None = None
    while i < n:
        c = s[i]
        if instr:
            cur += c
            if c == instr:
                instr = None
            i += 1
            continue
        if c in "'\"`":
            instr = c
            cur += c
            i += 1
            continue
        if c in "([":
            depth += 1
            cur += c
            i += 1
            continue
        if c in ")]":
            depth -= 1
            cur += c
            i += 1
            continue
        if c == sep and depth == 0:
            parts.append(cur)
            cur = ""
            i += 1
            continue
        cur += c
        i += 1
    if cur.strip():
        parts.append(cur)
    return [p for p in parts if p.strip() != ""]


def _match_paren(s: str, open_idx: int) -> int:
    """s[open_idx] == '('；返回与之配对的 ')' 下标（字符串感知）。"""
    depth = 0
    i = open_idx
    n = len(s)
    instr: str | None = None
    while i < n:
        c = s[i]
        if instr:
            if c == instr:
                instr = None
            i += 1
            continue
        if c in "'\"`":
            instr = c
            i += 1
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def _extract_fetch_state_ddls(sql: str) -> list[dict[str, Any]]:
    """从 SQL 文本提取 fetch_state 的 CREATE TABLE 语句与列名。"""
    ddls: list[dict[str, Any]] = []
    for m in re.finditer(r"CREATE TABLE IF NOT EXISTS\s+(fetch_state)\s*\(", sql):
        open_idx = sql.index("(", m.start())
        close_idx = _match_paren(sql, open_idx)
        full = sql[m.start() : close_idx + 1]
        body = sql[open_idx + 1 : close_idx]
        cols: list[str] = []
        for piece in _split_top_level(body):
            p = piece.strip()
            up = p.upper()
            if up.startswith(("PRIMARY KEY", "UNIQUE", "CONSTRAINT", "FOREIGN KEY", "CHECK")):
                continue
            mm = re.match(r"([a-zA-Z_][a-zA-Z0-9_]*)\s+", p)
            if mm:
                cols.append(mm.group(1))
        ddls.append({"full": full, "cols": cols})
    return ddls


def _extract_fetch_state_inserts(sql: str) -> list[dict[str, Any]]:
    """从 SQL 文本提取所有 INSERT INTO fetch_state 的列清单与值数。"""
    inserts: list[dict[str, Any]] = []
    for m in re.finditer(r"INSERT\s+(?:OR\s+\w+\s+)?INTO\s+(fetch_state)\b", sql):
        vm = re.search(r"VALUES", sql[m.start() : m.start() + 800])
        if not vm:
            continue
        vpos = m.start() + vm.start()
        vo = sql.index("(", vpos)
        vc = _match_paren(sql, vo)
        if vc == -1:
            continue
        vbody = sql[vo + 1 : vc]
        vals = _split_top_level(vbody)
        # 显式列清单位于 INTO fetch_state 与 VALUES 之间
        between = sql[m.end() : vpos]
        cm = re.search(r"\(([^()]*)\)", between)
        explicit: list[str] | None = None
        if cm:
            cand = [c.strip().strip("\"'`") for c in _split_top_level(cm.group(1))]
            if cand and all(re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", c) for c in cand):
                explicit = cand
        inserts.append(
            {
                "vals": vals,
                "explicit": explicit,
                "sql": sql[m.start() : vc + 1].strip(),
            }
        )
    return inserts


def _adapter_sources() -> list[tuple[str, str]]:
    """返回 [(文件名, 去掉 Python 双引号字符串定界符后的源码), ...]。"""
    results: list[tuple[str, str]] = []
    for fname in sorted(os.listdir(ADAPTERS_DIR)):
        if not fname.endswith(".py"):
            continue
        path = os.path.join(ADAPTERS_DIR, fname)
        with open(path, encoding="utf-8") as f:
            src = f.read()
        # fetch_state SQL 均为双引号 Python 字符串，去掉定界符便于统一解析
        results.append((fname, src.replace('"', "")))
    return results


class TestG2FetchStateColumnContract:
    """fetch_state DDL 与 INSERT 列数一致性扫描。

    规则（比任务描述的「DDL 列数 ≥ INSERT 值数」更严格但正确）：
    - 显式列清单 INSERT：列清单列数 == 值数，且每个列名必须存在于 DDL；
    - 隐式列清单 INSERT（`INTO fetch_state VALUES(...)`）：值数 == DDL 列数
      （SQLite 隐式 INSERT 必须为每一列提供值，不能省略 DEFAULT 列）。
    """

    def test_per_file_ddl_insert_consistency(self) -> None:
        """每个含 fetch_state DDL 的文件，其所有 INSERT 必须与自身 DDL 列数一致。

        这是事故 #2（uruguay 6 值 INSERT vs 7 列表）与 #3/#5（grain_futures
        DDL/INSERT 列数矛盾）的直接回归拦截：任何 adapter 未来再改 schema 都会失败。
        """
        violations: list[str] = []
        scanned_files = 0
        scanned_inserts = 0

        for fname, sql in _adapter_sources():
            ddls = _extract_fetch_state_ddls(sql)
            if not ddls:
                continue
            scanned_files += 1
            ddl = ddls[0]

            # 生效 DDL，用 PRAGMA 获取权威列集合
            conn = sqlite3.connect(":memory:")
            try:
                conn.execute(ddl["full"])
                ddl_cols = [r[1] for r in conn.execute("PRAGMA table_info(fetch_state)")]
            except sqlite3.Error as exc:  # pragma: no cover - 防御
                violations.append(f"{fname}: DDL 无法在 sqlite 中生效 -> {exc}")
                conn.close()
                continue
            conn.close()

            for ins in _extract_fetch_state_inserts(sql):
                scanned_inserts += 1
                if ins["explicit"] is not None:
                    if len(ins["explicit"]) != len(ins["vals"]):
                        violations.append(
                            f"{fname}: 显式列清单 {len(ins['explicit'])} 列但 VALUES 提供 "
                            f"{len(ins['vals'])} 值 ({ins['explicit']})"
                        )
                    missing = [c for c in ins["explicit"] if c not in ddl_cols]
                    if missing:
                        violations.append(f"{fname}: INSERT 引用了 DDL 中不存在的列 {missing}")
                else:
                    if len(ins["vals"]) != len(ddl_cols):
                        violations.append(
                            f"{fname}: 隐式 INSERT 提供 {len(ins['vals'])} 值，但 DDL 声明 {len(ddl_cols)} 列"
                        )

        assert scanned_files > 0, "未扫描到任何含 fetch_state DDL 的 adapter（扫描逻辑异常）"
        assert scanned_inserts > 0, "未扫描到任何 fetch_state INSERT（扫描逻辑异常）"
        assert not violations, "fetch_state 列数不一致:\n  " + "\n  ".join(violations)

    def test_inserts_match_effective_schema(self) -> None:
        """所有 fetch_state INSERT 必须与运行时会命中的表 schema 兼容。

        含本地 DDL 的文件 → 与自身 DDL 对齐（正确性，等价于 per-file 校验）；
        无本地 DDL 的文件（如 brazil_cepea/canada_slaughter 依赖共享表）→ 按
        7 列规范 schema（含 last_data_date，事故统一迁移目标）校验。
        """
        violations: list[str] = []
        scanned = 0
        for fname, sql in _adapter_sources():
            ddls = _extract_fetch_state_ddls(sql)
            if ddls:
                conn = sqlite3.connect(":memory:")
                conn.execute(ddls[0]["full"])
                ddl_cols = [r[1] for r in conn.execute("PRAGMA table_info(fetch_state)")]
                conn.close()
            else:
                ddl_cols = list(CANONICAL_FETCH_STATE_COLS)
            for ins in _extract_fetch_state_inserts(sql):
                scanned += 1
                if ins["explicit"] is not None:
                    if len(ins["explicit"]) != len(ins["vals"]):
                        violations.append(f"{fname}: 显式 {len(ins['explicit'])} 列 vs {len(ins['vals'])} 值")
                    missing = [c for c in ins["explicit"] if c not in ddl_cols]
                    if missing:
                        violations.append(f"{fname}: 引用 DDL 外列 {missing}")
                elif len(ins["vals"]) != len(ddl_cols):
                    violations.append(f"{fname}: 隐式 {len(ins['vals'])} 值 vs 表 {len(ddl_cols)} 列")

        assert scanned > 0, "未扫描到任何 fetch_state INSERT（扫描逻辑异常）"
        assert not violations, "fetch_state INSERT 与规范 schema 不兼容:\n  " + "\n  ".join(violations)

    def test_ddl_schema_uniform_across_adapters(self) -> None:
        """所有 adapter 的 fetch_state DDL 必须声明同一套列（防止 3 套 schema 漂移）。

        事故发现 fetch_state 存在 7列/6列/v2 多套 schema；迁移完成后应只剩 7 列一套。
        """
        schemas: dict[tuple[str, ...], list[str]] = {}
        for fname, sql in _adapter_sources():
            ddls = _extract_fetch_state_ddls(sql)
            if not ddls:
                continue
            conn = sqlite3.connect(":memory:")
            conn.execute(ddls[0]["full"])
            ddl_cols = tuple(r[1] for r in conn.execute("PRAGMA table_info(fetch_state)"))
            conn.close()
            schemas.setdefault(ddl_cols, []).append(fname)

        assert len(schemas) == 1, "fetch_state DDL schema 漂移（应统一为 7 列）:\n" + "\n".join(
            f"  {len(cols)}列 {cols} <- {files}" for cols, files in schemas.items()
        )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# G3 — fetch-all 并发锁契约
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _make_service() -> CattleGlobalDomainService:
    """构造最小领域服务实例（绕过 session/仓储，仅用于测试锁分组逻辑）。"""
    return CattleGlobalDomainService(None, None, None, None, None)


class TestG3FetchAllConcurrencyLock:
    """fetch-all 并发锁契约。

    事故：_SOURCE_META 缺 db_path → 44 源全部退化为 "unknown" 锁 → 名义并行实际完全串行。

    契约（修复后）：
    1. 同一 DB（cattle_usa.db）的源（usa/mars）返回同一把锁（同 DB 串行，防 SQLITE_BUSY）；
    2. 不同 DB 的源（usa/argentina）返回不同锁（跨 DB 并行）；
    3. 锁 key 必须是真实 DB 路径，不得出现 "unknown"；
    4. 所有已注册源在 settings.DB_PATHS 中都有 DB 路径（无丢失）。
    """

    def test_same_db_sources_share_lock(self) -> None:
        """usa 与 mars 共用 cattle_usa.db → 同一把锁。"""
        service = _make_service()
        lock_usa = service._get_semaphore("usa")
        lock_mars = service._get_semaphore("mars")
        assert lock_usa is lock_mars
        # 再次调用返回缓存中的同一对象
        assert service._get_semaphore("usa") is lock_usa

    def test_different_db_sources_get_distinct_locks(self) -> None:
        """usa（cattle_usa.db）与 argentina（cattle_argentina.db）→ 不同锁。"""
        service = _make_service()
        lock_usa = service._get_semaphore("usa")
        lock_argentina = service._get_semaphore("argentina")
        assert lock_usa is not lock_argentina

    def test_lock_keys_are_real_db_paths_not_unknown(self) -> None:
        """锁 key 必须是真实 DB 路径，不得退化为 "unknown"（事故回归点）。"""
        from backend.src.apps.crawler.cattle_global.domain.services import _DB_LOCKS

        service = _make_service()
        for name in ("usa", "mars", "argentina", "brazil", "uruguay", "climate", "grain_futures"):
            service._get_semaphore(name)
        # 锁已提升为模块级 _DB_LOCKS（进程内共享，审计 #11 多实例并发修复）
        keys = set(_DB_LOCKS.keys())
        assert "unknown" not in keys, f"仍有源退化为 'unknown' 锁: {keys}"
        assert len(keys) >= 2, f"锁未按 DB 分组，仅 {len(keys)} 个 key: {keys}"
        for k in keys:
            assert str(k).endswith(".db"), f"锁 key 不是 DB 路径: {k!r}"

    def test_all_registered_sources_have_db_path(self) -> None:
        """_SOURCE_META / COLLECTOR_REGISTRY 中每个源都必须在 settings.DB_PATHS 有路径。"""
        db_paths = set(settings.DB_PATHS.keys())
        missing_meta = set(_SOURCE_META.keys()) - db_paths
        missing_registry = set(COLLECTOR_REGISTRY.keys()) - db_paths
        assert not missing_meta, f"_SOURCE_META 中无 DB 路径的源: {sorted(missing_meta)}"
        assert not missing_registry, f"COLLECTOR_REGISTRY 中无 DB 路径的源: {sorted(missing_registry)}"

    def test_fetch_all_uses_one_lock_layer(self) -> None:
        """fetch_all._fetch_one 只应有一层锁（_get_semaphore），不得内层重复加锁导致死锁。"""
        import inspect

        from backend.src.apps.crawler.cattle_global.domain import services as svc_mod

        src = inspect.getsource(svc_mod.CattleGlobalDomainService.fetch_all)
        # 事故修复：_get_semaphore 已按 DB 路径加锁，_fetch_one 内层对同一 DB 锁的
        # 重复获取（self._db_locks[db_path]）必须删除，否则同一把锁二次 async with → 死锁。
        assert "async with self._get_semaphore(name):" in src
        assert "self._db_locks[db_path]" not in src, (
            "fetch_all._fetch_one 内层仍存在对同一 DB 锁的重复获取（死锁风险，事故修复项）"
        )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# G4 — crawl_log 写端契约
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class _FakeSourceRepo:
    def __init__(self, source: DataSource) -> None:
        self.source = source
        self.saved: list[DataSource] = []

    async def get_by_name(self, name: str) -> DataSource | None:
        return self.source if self.source.name == name else None

    async def get_all(self) -> list[DataSource]:
        return [self.source]

    async def save(self, source: DataSource) -> None:
        self.saved.append(source)


class _FakeTaskRepo:
    def __init__(self) -> None:
        self.saved: list[Any] = []

    async def save(self, task: Any) -> None:
        self.saved.append(task)


class _FakeCheckpointRepo:
    async def list_by_source(self, source_name: str) -> list[Any]:
        return []


class _FakeQueryRepo:
    def get_db_path(self, source_name: str) -> str:
        return str(settings.DB_PATHS.get(source_name, "unknown"))


class _FakeCrawlLogRepo:
    """Fake CrawlLogRepository —— 仅记录调用，不实际写库。"""

    def __init__(self) -> None:
        self.logs: list[dict] = []

    async def save_log(self, **kwargs: Any) -> None:  # noqa: D401
        self.logs.append(kwargs)


def _make_fake_collector(
    should_run: bool,
    reason: str,
    result: FetchResult | None = None,
    raise_exc: BaseException | None = None,
) -> type:
    """返回按场景配置的 FakeCollector 类（fetch_source 会以 session 实例化）。"""

    class _FakeCollector:
        def __init__(self, db_session: Any = None) -> None:
            self.session = db_session

        def should_collect(self, now: datetime | None = None) -> tuple[bool, str]:
            return (should_run, reason)

        async def collect(self, full_refresh: bool = False, stop_event: asyncio.Event | None = None) -> FetchResult:
            if raise_exc is not None:
                raise raise_exc
            assert result is not None
            return result

    return _FakeCollector


def _build_fetch_service(
    monkeypatch: pytest.MonkeyPatch,
    collector_cls: type,
    *,
    source_name: str = "test_source",
) -> CattleGlobalDomainService:
    """构造可运行 fetch_source 的领域服务 + 全 fake 仓储 + 注册 fake collector。"""
    ds = DataSource(
        name=source_name,
        country="Test",
        source_type=DataSourceType.API,
        enabled=True,
    )
    monkeypatch.setitem(COLLECTOR_REGISTRY, source_name, collector_cls)
    return CattleGlobalDomainService(
        source_repo=_FakeSourceRepo(ds),
        task_repo=_FakeTaskRepo(),
        checkpoint_repo=_FakeCheckpointRepo(),
        query_repo=_FakeQueryRepo(),
        crawl_log_repo=_FakeCrawlLogRepo(),
    )


class TestG4CrawlLogWriteContract:
    """crawl_log 写端契约。

    事故：crawl_log 表 0 行（CrawlLogRepository 只有读端，fetch 管线无调用方）。

    契约（修复后）：
    1. CrawlLogRepository.save_log 签名契约：接受 source_name/table_name/status/rows_inserted/
       error_message 等参数，并向 crawl_log 表落库；
    2. fetch_source 成功路径写 SUCCESS 日志；
    3. fetch_source 失败路径（collect 返回失败）写 FAILED 日志；
    4. fetch_source 异常路径（collect 抛异常）写 FAILED 日志；
    5. fetch_source 跳过路径写 SKIPPED 日志。
    """

    async def test_save_log_signature_and_persist(self, session: Any) -> None:
        """CrawlLogRepository.save_log 应能按契约参数写入 crawl_log 表。"""
        repo = CrawlLogRepository(session)
        entry = await repo.save_log(
            source_name="test_source",
            table_name="all",
            status=CrawlStatus.SUCCESS,
            rows_inserted=42,
            error_message=None,
        )
        assert entry.id is not None
        rows = session.query(CrawlLogORM).all()
        assert len(rows) == 1
        assert rows[0].source_name == "test_source"
        assert rows[0].status == CrawlStatus.SUCCESS
        assert rows[0].rows_inserted == 42

    async def _run_and_assert_log(
        self,
        monkeypatch: pytest.MonkeyPatch,
        collector_cls: type,
        expected_status: CrawlStatus,
    ) -> list[dict[str, Any]]:
        calls: list[dict[str, Any]] = []

        async def _fake_save_log(self: Any, **kwargs: Any) -> Any:
            calls.append(kwargs)
            return None

        monkeypatch.setattr(CrawlLogRepository, "save_log", _fake_save_log)
        service = _build_fetch_service(monkeypatch, collector_cls)
        task = await service.fetch_source("test_source")

        assert calls, (
            f"fetch_source 未调用 CrawlLogRepository.save_log（crawl_log 写端缺失），task.status={task.status}"
        )
        assert any(c.get("status") == expected_status for c in calls), (
            f"期望写入 {expected_status.value} 日志，实际: " + ", ".join(str(c.get("status")) for c in calls)
        )
        return calls

    async def test_success_path_writes_success_log(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """成功路径应写 SUCCESS 日志，并携带 rows_inserted。"""
        collector = _make_fake_collector(
            True,
            "daily update",
            result=FetchResult(
                source_name="test_source",
                table_name="t",
                rows_inserted=5,
                success=True,
            ),
        )
        calls = await self._run_and_assert_log(monkeypatch, collector, CrawlStatus.SUCCESS)
        success = next(c for c in calls if c.get("status") == CrawlStatus.SUCCESS)
        assert success.get("rows_inserted") == 5
        assert success.get("source_name") == "test_source"

    async def test_failure_path_writes_failed_log(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """collect 返回失败应写 FAILED 日志，并携带 error_message。"""
        collector = _make_fake_collector(
            True,
            "daily update",
            result=FetchResult(
                source_name="test_source",
                table_name="t",
                rows_inserted=0,
                success=False,
                error_message="External fetch failed",
            ),
        )
        calls = await self._run_and_assert_log(monkeypatch, collector, CrawlStatus.FAILED)
        failed = next(c for c in calls if c.get("status") == CrawlStatus.FAILED)
        assert failed.get("error_message") == "External fetch failed"

    async def test_exception_path_writes_failed_log(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """collect 抛异常应写 FAILED 日志，并携带异常信息。"""
        collector = _make_fake_collector(True, "daily update", raise_exc=RuntimeError("boom"))
        calls = await self._run_and_assert_log(monkeypatch, collector, CrawlStatus.FAILED)
        failed = next(c for c in calls if c.get("status") == CrawlStatus.FAILED)
        assert "boom" in (failed.get("error_message") or "")

    async def test_skip_path_writes_skipped_log(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """更新窗口未到被 skip 时应写 SKIPPED 日志。"""
        collector = _make_fake_collector(False, "weekly: waiting for MON")
        calls = await self._run_and_assert_log(monkeypatch, collector, CrawlStatus.SKIPPED)
        skipped = next(c for c in calls if c.get("status") == CrawlStatus.SKIPPED)
        assert skipped.get("error_message") == "weekly: waiting for MON"

    def test_fetch_source_has_crawl_log_call_site(self) -> None:
        """静态断言：fetch_source 源码必须包含 crawl_log 写端调用（防回归删写端）。"""
        import inspect

        from backend.src.apps.crawler.cattle_global.domain import services as svc_mod

        src = inspect.getsource(svc_mod.CattleGlobalDomainService.fetch_source)
        assert ("_write_crawl_log" in src) or ("save_log" in src) or ("CrawlLogRepository" in src), (
            "fetch_source 源码中未发现 crawl_log 写端调用（事故：crawl_log 无写端）"
        )


# 延迟导入 CrawlLogORM（保证 Base.metadata 在 conftest session fixture 建表前已注册）
from backend.src.db.models.crawl_log import CrawlLogORM  # noqa: E402
