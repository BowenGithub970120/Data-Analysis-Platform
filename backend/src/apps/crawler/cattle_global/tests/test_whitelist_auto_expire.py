"""回归测试：cattle_global 新鲜度脚本的"白名单自动过期"机制。

被测对象（backend/src/apps/crawler/cattle_global/scripts/freshness_scan.py）：
- WhitelistKind(Enum) / WhitelistEntry(dataclass)
- _as_entry / WHITELIST_TABLE_ENTRIES
- _observed_from_cols（按 year/month 推导最新观测日，month=0 兜底 12 月）
- _evaluate_auto_expire（observed 严格 > stagnation_ceiling 才过期）
- 账本 _load_ledger / _save_ledger / _ledger_record / _effective_whitelist_keys
- 扫描循环集成：STALE_RECOVERABLE 且无解析日期列时经 _observed_from_cols 补算 max_date；
  降级循环对"已恢复"项不降级、回归 CRIT 并写账本；--restore-whitelist 回滚。

设计要点（已通过探针验证）：
- euro_milk_price 真实结构含 year/month/period 列；period 列（值如 '2024M12'）被 _detect_date_column
  优先识别为文本周期列，而 '2024M12' 无法被通用日期解析 → max_date=None → 触发 _observed_from_cols 补算。
  这正是生产路径：观测值由 _observed_from_cols 得出（2024-12-01 / 2025-06-01）。
- 自动过期判定仅在表处于 CRIT 时于降级循环中进行，故集成测试使用固定扫描日 2026-08-31，
  使 recovery(2025-06-01) 与 stale(2024-12-01) 均超 annual crit=400d → 进入 CRIT，从而触发该分支。
- 全部 DB / 账本落在 pytest tmp_path，不污染真实 data/ 目录（不修改 freshness_scan.py 源码）。
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

import pytest

# freshness_scan.py 位于无 __init__.py 的 scripts/ 目录；其模块级构造依赖 dataclass 内省
# sys.modules，故用 importlib 按文件路径加载并预先登记到 sys.modules 后再 exec_module。
_SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "freshness_scan.py"
_spec = importlib.util.spec_from_file_location("freshness_scan_under_test", _SCRIPT)
fs = importlib.util.module_from_spec(_spec)
sys.modules["freshness_scan_under_test"] = fs
_spec.loader.exec_module(fs)

import backend.src.shared.core.config as cfg_mod  # noqa: E402  (freshness_scan 仅在 main() 内才 import settings)

# ─────────────────────────────────────────────────────────────────────────────
# 1) _as_entry 兼容 + WHITELIST_TABLE_ENTRIES 预构建
# ─────────────────────────────────────────────────────────────────────────────


def test_as_entry_string_value_yields_static():
    """WHITELIST_TABLES 的纯字符串值 → kind=STATIC 的 WhitelistEntry，reason 取自原字符串。

    （2026-09-26 改用现存键：uruguay.inac_exportacion_mercados 因上游 getmercados
    停发已被有意移出白名单，见 freshness_scan.py 内注释。）
    """
    entry = fs._as_entry("brazil.ipea_abate12_abpebo12")
    assert isinstance(entry, fs.WhitelistEntry)
    assert entry.kind == fs.WhitelistKind.STATIC
    assert "IPEA" in entry.reason


def test_as_entry_whitelistentry_passthrough():
    """WHITELIST_TABLES 已是 WhitelistEntry 的值 → 原样返回同一对象。"""
    src = fs.WHITELIST_TABLES["europe.euro_milk_price"]
    assert isinstance(src, fs.WhitelistEntry)
    entry = fs._as_entry("europe.euro_milk_price")
    assert entry is src


def test_whitelist_table_entries_coercion():
    """WHITELIST_TABLE_ENTRIES 对所有 key 完成 coerce；字符串源升级为 STATIC，STALE_RECOVERABLE 保留元数据。"""
    assert set(fs.WHITELIST_TABLE_ENTRIES.keys()) == set(fs.WHITELIST_TABLES.keys())
    for entry in fs.WHITELIST_TABLE_ENTRIES.values():
        assert isinstance(entry, fs.WhitelistEntry)

    assert fs.WHITELIST_TABLE_ENTRIES["brazil.ipea_abate12_abpebo12"].kind == fs.WhitelistKind.STATIC

    emp = fs.WHITELIST_TABLE_ENTRIES["europe.euro_milk_price"]
    assert emp.kind == fs.WhitelistKind.STALE_RECOVERABLE
    assert emp.stagnation_ceiling == "2024-12-31"
    assert emp.date_cols == ("year", "month")


# ─────────────────────────────────────────────────────────────────────────────
# 2) _observed_from_cols
# ─────────────────────────────────────────────────────────────────────────────


def _make_year_month_db(path: str, rows) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path))
    conn.execute("CREATE TABLE t(id INTEGER, year INTEGER, month INTEGER, value REAL)")
    conn.executemany("INSERT INTO t(year, month, value) VALUES(?,?,?)", rows)
    conn.commit()
    return conn


def test_observed_from_cols_month_zero_fallback():
    """month=0 兜底 12 月；多行取最新（2025 > 2024）→ 2025-06-01。"""
    conn = _make_year_month_db(":memory:", [(2024, 0, 1.0), (2025, 6, 2.0)])
    assert fs._observed_from_cols(conn, "t", "year", "month") == "2025-06-01"
    conn.close()


def test_observed_from_cols_only_stale_year_month_zero():
    """仅 2024、month=0 → 兜底 12 月 → 2024-12-01（验证 month=0 兜底）。"""
    conn = _make_year_month_db(":memory:", [(2024, 0, 1.0)])
    assert fs._observed_from_cols(conn, "t", "year", "month") == "2024-12-01"
    conn.close()


def test_observed_from_cols_multi_year_picks_latest():
    """多年份混合 → 取 year*12+month 最大者。"""
    conn = _make_year_month_db(":memory:", [(2023, 11, 1.0), (2025, 3, 2.0), (2024, 5, 3.0)])
    assert fs._observed_from_cols(conn, "t", "year", "month") == "2025-03-01"
    conn.close()


def test_observed_from_cols_missing_column_is_none_fail_safe():
    """表存在但缺 year/month 列 → fail-safe 返回 None，不抛异常。"""
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE noyear(id INTEGER, foo TEXT)")
    conn.execute("INSERT INTO noyear(id, foo) VALUES(1, 'a')")
    conn.commit()
    assert fs._observed_from_cols(conn, "noyear", "year", "month") is None
    conn.close()


def test_observed_from_cols_missing_table_is_none_fail_safe():
    """整表不存在 → fail-safe 返回 None，不抛异常。"""
    conn = sqlite3.connect(":memory:")
    assert fs._observed_from_cols(conn, "ghost", "year", "month") is None
    conn.close()


def test_observed_from_cols_non_numeric_fail_safe():
    """🟠 异常安全缺口回归：year 列含非数值（'abc'）触发 int() 异常时，须保守返回 None、不令扫描崩溃。"""
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE t(id INTEGER, year TEXT, month INTEGER, value REAL)")
    conn.execute("INSERT INTO t(year, month, value) VALUES('abc', 6, 1.0)")
    conn.commit()
    assert fs._observed_from_cols(conn, "t", "year", "month") is None
    conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# 3) _evaluate_auto_expire
# ─────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def stale_recoverable_entry() -> fs.WhitelistEntry:
    return fs.WhitelistEntry(reason="x", kind=fs.WhitelistKind.STALE_RECOVERABLE, stagnation_ceiling="2024-12-31")


def test_evaluate_auto_expire_current_not_expired(stale_recoverable_entry):
    """observed ≤ ceiling（含恰好等于）→ 不过期；返回 (False, observed)。"""
    assert fs._evaluate_auto_expire({"max_date": "2024-12-01"}, stale_recoverable_entry) == (
        False,
        "2024-12-01",
    )
    # 边界：恰好等于 ceiling 不触发（需严格 >）
    assert fs._evaluate_auto_expire({"max_date": "2024-12-31"}, stale_recoverable_entry) == (
        False,
        "2024-12-31",
    )


def test_evaluate_auto_expire_recovered_expired(stale_recoverable_entry):
    """observed 严格 > ceiling → 过期；返回 (True, observed)。"""
    assert fs._evaluate_auto_expire({"max_date": "2025-01-01"}, stale_recoverable_entry) == (
        True,
        "2025-01-01",
    )


def test_evaluate_auto_expire_missing_observed(stale_recoverable_entry):
    """observed 为 None → 保守保留（不误判过期）；返回 (False, None)。"""
    assert fs._evaluate_auto_expire({"max_date": None}, stale_recoverable_entry) == (False, None)


def test_evaluate_auto_expire_no_ceiling_never_expires():
    """无 ceiling（DESIGN_EMPTY / UNREACHABLE 等）→ 永不自动过期。"""
    entry = fs.WhitelistEntry(reason="x", kind=fs.WhitelistKind.DESIGN_EMPTY, stagnation_ceiling=None)
    assert fs._evaluate_auto_expire({"max_date": "2099-01-01"}, entry) == (False, "2099-01-01")


def test_evaluate_auto_expire_agridata_grace_cross_ceiling():
    """agridata / grace（无 date_cols）越过各自 ceiling 即过期（code-reviewer-2 #5）。"""
    agri = fs.WHITELIST_TABLE_ENTRIES["agridata.agridata_raw_milk_prices"]
    assert agri.stagnation_ceiling == "2026-07-31"
    assert fs._evaluate_auto_expire({"max_date": "2026-08-15"}, agri)[0] is True
    assert fs._evaluate_auto_expire({"max_date": "2026-07-31"}, agri)[0] is False

    grace = fs.WHITELIST_TABLE_ENTRIES["grace.grace_tws"]
    assert grace.stagnation_ceiling == "2026-03-01"
    assert fs._evaluate_auto_expire({"max_date": "2026-03-15"}, grace)[0] is True
    assert fs._evaluate_auto_expire({"max_date": "2026-03-01"}, grace)[0] is False


@pytest.mark.parametrize(
    "key",
    [
        "brazil.ipea_abate12_abpebo12",
        "brazil.ipea_abate12_abpeno12",
        "brazil.ipea_deral12_prbgo12",
        "argentina.ipcva_precios_gancho",
        "argentina.ipcva_precios_pie",
    ],
)
def test_legacy_string_entries_stay_static(key):
    """旧纯字符串条目（IPEA 系列 / ipcva_*）保持 STATIC → 永不自动过期。

    ipcva 日期列混有 2026 异常行，自动过期会误过期、掩盖 2023 真实停更，故故意保留 STATIC。
    （2026-09-26：uruguay.inac_exportacion_mercados / brazil.ibge_slaughter_state 已被
    有意移出白名单 —— 前者上游停发，后者不在 WHITELIST_TABLES —— 参数化改用现存键。）
    """
    entry = fs._as_entry(key)
    assert entry.kind == fs.WhitelistKind.STATIC
    assert entry.stagnation_ceiling is None
    # ceiling=None → 即使观测远超前也不过期
    assert fs._evaluate_auto_expire({"max_date": "2099-01-01"}, entry)[0] is False


# ─────────────────────────────────────────────────────────────────────────────
# 4) 账本 _load_ledger / _save_ledger / _ledger_record / _effective_whitelist_keys
# ─────────────────────────────────────────────────────────────────────────────


def test_load_ledger_missing_file_returns_default(tmp_path):
    ledger = fs._load_ledger(tmp_path / "no_such_ledger.json")
    assert ledger["auto_expired"] == []
    assert ledger.get("version") == 1


def test_save_then_load_ledger_roundtrip(tmp_path):
    p = tmp_path / "_whitelist_auto_expired.json"
    data = {"version": 1, "auto_expired": [{"key": "europe.euro_milk_price", "observed_max_date": "2025-06-01"}]}
    fs._save_ledger(p, data)
    assert p.exists()
    assert fs._load_ledger(p) == data


def test_ledger_record_idempotent_same_key(tmp_path, stale_recoverable_entry):
    """同 key 连写两次 → 账本仅 1 条（幂等）。"""
    ledger = {"version": 1, "auto_expired": []}
    today = date(2026, 8, 31)
    fs._ledger_record(ledger, "europe.euro_milk_price", stale_recoverable_entry, "2025-06-01", today)
    fs._ledger_record(ledger, "europe.euro_milk_price", stale_recoverable_entry, "2025-06-01", today)
    assert len(ledger["auto_expired"]) == 1
    assert ledger["auto_expired"][0]["key"] == "europe.euro_milk_price"


def test_effective_whitelist_keys_excludes_expired_and_restore():
    """过期账本剔除该 key；回滚（清空 auto_expired）后恢复生效。"""
    all_keys = set(fs.WHITELIST_TABLES.keys())
    assert fs._effective_whitelist_keys({"version": 1, "auto_expired": []}) == all_keys

    expired = {"version": 1, "auto_expired": [{"key": "europe.euro_milk_price"}]}
    eff = fs._effective_whitelist_keys(expired)
    assert "europe.euro_milk_price" not in eff
    assert len(eff) == len(all_keys) - 1

    rolled = {"version": 1, "auto_expired": []}
    assert "europe.euro_milk_price" in fs._effective_whitelist_keys(rolled)


# ─────────────────────────────────────────────────────────────────────────────
# 5) 集成（关键）：main() 端到端
# ─────────────────────────────────────────────────────────────────────────────

EURO_MILK_SCHEMA = """
CREATE TABLE euro_milk_price(
    id INTEGER,
    year INTEGER,
    month INTEGER,
    period TEXT,
    value REAL,
    row_hash TEXT
)
"""

# 固定扫描日：使 recovery(2025-06-01) 与 stale(2024-12-01) 均超 annual crit=400d → 进入 CRIT，
# 从而触发降级循环里的自动过期判定分支（判定仅在 CRIT 时进行）。
SCAN_DATE = "2026-08-31"


def _build_euro_db(db_path: Path, *, recovery: bool) -> None:
    if db_path.exists():
        db_path.unlink()  # 允许在同一测试内重建（如回滚后改写数据态）
    conn = sqlite3.connect(str(db_path))
    conn.execute(EURO_MILK_SCHEMA)
    if recovery:
        # 2024 停更行（month=0）+ 2025 恢复行
        conn.execute("INSERT INTO euro_milk_price(year,month,period,value,row_hash) VALUES(2024,0,'2024M12',1.0,'h1')")
        conn.execute("INSERT INTO euro_milk_price(year,month,period,value,row_hash) VALUES(2025,6,'2025M06',2.0,'h2')")
    else:
        # 仅 2024 停更行
        conn.execute("INSERT INTO euro_milk_price(year,month,period,value,row_hash) VALUES(2024,0,'2024M12',1.0,'h1')")
    conn.commit()
    conn.close()


def _run_main(fs, tmp_path: Path, db_path: Path, monkeypatch, extra_args=None) -> str:
    """在 tmp_path 下运行一次 freshness_scan.main()，返回其 stdout（JSON 摘要）。

    - 仅挂载 europe 源指向临时库，CORE_TABLES 收敛为 euro_milk_price（聚焦、快速）。
    - DATA_DIR 指向 tmp_path，账本/基线不污染真实 data/。
    - settings.DB_PATHS 通过 monkeypatch 注入临时库路径。
    """
    fake_settings = type("S", (), {"DB_PATHS": {"europe": str(db_path)}})()
    monkeypatch.setattr(fs, "CORE_TABLES", {"europe": [("euro_milk_price", "annual")]})
    monkeypatch.setattr(fs, "DATA_DIR", tmp_path)
    monkeypatch.setattr(cfg_mod, "settings", fake_settings)
    argv = [
        "freshness_scan",
        "--today",
        SCAN_DATE,
        "--baseline",
        str(tmp_path / "bl.json"),
        "--no-baseline",
    ]
    if extra_args:
        argv += extra_args
    monkeypatch.setattr(sys, "argv", argv)

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            fs.main()
        except SystemExit:
            pass
    return buf.getvalue()


def test_euro_like_table_triggers_observed_from_cols_path(tmp_path):
    """机制验证：period 列遮蔽 year，通用解析失败 → max_date=None → 由 _observed_from_cols 补算。"""
    db = tmp_path / "e.db"
    conn = sqlite3.connect(str(db))
    conn.execute(EURO_MILK_SCHEMA)
    conn.execute("INSERT INTO euro_milk_price(year,month,period,value,row_hash) VALUES(2025,6,'2025M06',2.0,'h2')")
    conn.commit()
    col, is_year = fs._detect_date_column(conn, "euro_milk_price")
    assert col == "period"  # period 列被优先识别
    assert fs._parse_max_date(conn, "euro_milk_price", col, is_year) is None  # '2025M06' 不可解析
    # 兜底补算得出观测日
    assert fs._observed_from_cols(conn, "euro_milk_price", "year", "month") == "2025-06-01"
    conn.close()


def test_main_auto_expire_on_recovery(tmp_path, monkeypatch):
    """recovery 场景：上游恢复（2025 数据）→ 自动过期、回归 CRIT、写账本。"""
    db = tmp_path / "cattle_europe.db"
    _build_euro_db(db, recovery=True)

    out = _run_main(fs, tmp_path, db, monkeypatch)
    summary = json.loads(out)
    key = "europe.euro_milk_price"

    assert key in summary["auto_expired_whitelist"]
    emp = next(r for r in summary["tables"] if r["source"] == "europe" and r["table"] == "euro_milk_price")
    assert emp["status"] == "CRIT"  # 不在 WHITELISTED：回归 CRIT 监控
    assert emp["max_date"] == "2025-06-01"  # 经 _observed_from_cols 补算得出

    ledger = tmp_path / "_whitelist_auto_expired.json"
    assert ledger.exists()
    auto = json.loads(ledger.read_text(encoding="utf-8"))["auto_expired"]
    assert any(e["key"] == key for e in auto)


def test_main_stays_whitelisted_when_stale(tmp_path, monkeypatch):
    """stale 场景：上游仍停更（仅 2024）→ 保持 WHITELISTED、不写账本。"""
    db = tmp_path / "cattle_europe.db"
    _build_euro_db(db, recovery=False)

    out = _run_main(fs, tmp_path, db, monkeypatch)
    summary = json.loads(out)
    key = "europe.euro_milk_price"

    assert key not in summary["auto_expired_whitelist"]
    emp = next(r for r in summary["tables"] if r["source"] == "europe" and r["table"] == "euro_milk_price")
    assert emp["status"] == "WHITELISTED"
    assert emp["max_date"] == "2024-12-01"  # 经 _observed_from_cols 补算(month=0→12)得出

    # 未写过账本
    assert not (tmp_path / "_whitelist_auto_expired.json").exists()


def test_main_restore_whitelist_removes_key(tmp_path, monkeypatch):
    """--restore-whitelist 回滚：从账本移除 key、打印 restored、再次扫描回到 WHITELISTED。"""
    db = tmp_path / "cattle_europe.db"
    _build_euro_db(db, recovery=True)
    key = "europe.euro_milk_price"
    ledger = tmp_path / "_whitelist_auto_expired.json"

    # 1) recovery 运行：写入账本
    out1 = _run_main(fs, tmp_path, db, monkeypatch)
    assert key in json.loads(out1)["auto_expired_whitelist"]
    assert ledger.exists()

    # 2) 回滚
    out2 = _run_main(fs, tmp_path, db, monkeypatch, extra_args=["--restore-whitelist", key])
    assert "restored" in out2.lower()
    auto = json.loads(ledger.read_text(encoding="utf-8"))["auto_expired"]
    assert all(e["key"] != key for e in auto)

    # 3) 回滚后再次扫描：数据回到仅停更态（仅 2024）→ 该表恢复 WHITELISTED，且不再被自动过期
    _build_euro_db(db, recovery=False)  # 覆写库：仅 2024 停更数据
    out3 = _run_main(fs, tmp_path, db, monkeypatch)
    s3 = json.loads(out3)
    assert key not in s3["auto_expired_whitelist"]
    emp = next(r for r in s3["tables"] if r["source"] == "europe" and r["table"] == "euro_milk_price")
    assert emp["status"] == "WHITELISTED"
    # 账本保持为空（未重新触发过期）
    assert json.loads(ledger.read_text(encoding="utf-8"))["auto_expired"] == []
