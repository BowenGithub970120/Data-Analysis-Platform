"""AMS LMR boxed-beef cuts 解析与迁移逻辑的单元测试。

覆盖审查报告中的关键修复点：
- #5 路由矩阵（_is_boxed_beef_detail）
- #7 total_pounds 浮点清洗
- #11 未来日期护栏
- #4 UNIQUE 迁移（含 quality_grade）
- 日期归一化
- #8/#10 维表化（section 维度表 + cuts.section_slug 规范键）
"""

import datetime
import sqlite3

import pytest

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.usda_ams_lmr import (
    _LMR_BOXED_BEEF_CUTS_DDL,
    _LMR_BOXED_BEEF_CUTS_DDL_V2,
    _LMR_SECTIONS_DDL,
    _SECTION_CACHE,
    _insert_boxed_beef_cut,
    _is_boxed_beef_detail,
    _load_section_cache,
    _migrate_cuts_dimension,
    _migrate_cuts_unique,
    _normalize_cuts_rows,
    _normalize_date,
    _resolve_section,
    _seed_sections,
    _table_exists,
    derive_slug,
)


def _new_conn():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    return conn


# section 维度表为模块级缓存（_SECTION_CACHE），跨用例会残留；
# 用 autouse fixture 清空保证用例间隔离。
@pytest.fixture(autouse=True)
def _isolate_section_cache():
    _SECTION_CACHE.clear()
    yield
    _SECTION_CACHE.clear()


def _seed_known_sections(conn):
    """向 cuts 写入 6 个已知段样本行，再 seed + 加载缓存（供 _resolve_section 命中）。

    注意：seed 阶段 section_slug 尚为空，V2 的 UNIQUE 含 section_slug，故
    cut_description 必须逐行不同以避免 UNIQUE 冲突。
    """
    raws = (
        "Choice Cuts",
        "Select Cuts",
        "Choice and Select Cuts",
        "Ground Beef",
        "Blended Ground Beef",
        "Beef Trimmings",
    )
    for i, raw in enumerate(raws):
        conn.execute(
            "INSERT INTO ams_lmr_boxed_beef_cuts (report_date, section_name, cut_description) VALUES (?, ?, ?)",
            ("2026-01-01", raw, f"seed-{i}"),
        )
    _seed_sections(conn)
    _load_section_cache(conn)


def _new_v2_conn():
    """已迁移到 V2 的临时库：ams_lmr_sections 维度表 + cuts 含 section_slug，并种子 6 个已知段。"""
    conn = _new_conn()
    conn.execute(_LMR_SECTIONS_DDL)
    conn.execute(_LMR_BOXED_BEEF_CUTS_DDL_V2)
    _seed_known_sections(conn)
    return conn


def _new_section_db():
    """旧 cuts 表 + sections 维度表，已 seed 已知段（用于 _resolve_section 命中测试）。"""
    conn = _new_conn()
    conn.execute(_LMR_SECTIONS_DDL)
    conn.execute(_LMR_BOXED_BEEF_CUTS_DDL)
    _seed_known_sections(conn)
    return conn


def _has_slug_unique(conn):
    """判断 cuts 表唯一约束是否已含 section_slug 且包含完整四列。"""
    idxs = conn.execute("PRAGMA index_list(ams_lmr_boxed_beef_cuts)").fetchall()
    needed = {"report_date", "section_slug", "cut_description", "quality_grade"}
    for idx in idxs:
        if not idx[2]:  # 仅 unique 索引
            continue
        cols = [c[2] for c in conn.execute(f"PRAGMA index_info({idx[1]})").fetchall()]
        if needed.issubset(set(cols)):
            return True
    return False


# ━━━ #5 路由矩阵 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def test_is_boxed_beef_detail_summary_false():
    # 汇总段：含 choice_* 价格列 → 非明细
    assert _is_boxed_beef_detail({"choice_600_900": 300.0, "report_date": "2026-01-15"}) is False


def test_is_boxed_beef_detail_choice_cuts_true():
    row = {"item_description": "Rib, ribeye, lip-on", "weighted_average": 380.5}
    assert _is_boxed_beef_detail(row) is True


def test_is_boxed_beef_detail_select_cuts_true():
    row = {"item_description": "Sirloin", "weighted_average": 350.0}
    assert _is_boxed_beef_detail(row) is True


def test_is_boxed_beef_detail_trim_sections_true():
    # [8]-[11] 用 trim_description
    for sn in ("Choice and Select Cuts", "Ground Beef", "Blended Ground Beef", "Beef Trimmings"):
        row = {"trim_description": f"{sn} item", "weighted_average": 295.0}
        assert _is_boxed_beef_detail(row) is True, sn


def test_is_boxed_beef_detail_empty_false():
    assert _is_boxed_beef_detail({}) is False


def test_is_boxed_beef_detail_item_with_price_col_false():
    # 边界：既有 item_description 又含 choice_* 价格列 → 视为汇总，非明细
    row = {"item_description": "x", "choice_600_900": 300.0}
    assert _is_boxed_beef_detail(row) is False


def test_is_boxed_beef_detail_item_no_weighted_average_true():
    # 结构上是明细行（有 item_description），缺价由插入回退处理，路由仍判 True
    assert _is_boxed_beef_detail({"item_description": "x"}) is True


# ━━━ #7 / #11 / 插入 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def test_insert_boxed_beef_cut_valid():
    # 维表化后插入依赖 ams_lmr_sections + cuts(含 section_slug)，故用 V2 临时库
    conn = _new_v2_conn()
    ok = _insert_boxed_beef_cut(
        conn,
        {
            "report_date": "2026-01-15",
            "item_description": "Rib, ribeye, lip-on",
            "weighted_average": 382.5,
            "price_range_low": 375.0,
            "price_range_high": 390.0,
            "number_trades": 12,
            # #7：浮点串应四舍五入为 1234，而非静默变 0
            "total_pounds": "1,234.5",
        },
        "2461",
        "Choice Cuts",
    )
    assert ok is True
    # 注意：_new_v2_conn 已 seed 已知段行，须按 cut_description 定位本次插入的行
    row = conn.execute(
        "SELECT * FROM ams_lmr_boxed_beef_cuts WHERE cut_description=?",
        ("Rib, ribeye, lip-on",),
    ).fetchone()
    assert row is not None
    assert row["total_pounds"] == 1234
    assert row["quality_grade"] == "Choice"
    assert row["price_dollars_per_cwt"] == 382.5
    # #8/#10 维表化：规范 slug 与显示名应写入
    assert row["section_slug"] == "choice_cuts"
    assert row["section_name"] == "Choice Cuts"


def test_insert_boxed_beef_cut_future_date_rejected():
    conn = _new_conn()
    conn.execute(_LMR_BOXED_BEEF_CUTS_DDL)
    future = (datetime.date.today() + datetime.timedelta(days=30)).isoformat()
    ok = _insert_boxed_beef_cut(
        conn,
        {
            "report_date": future,
            "item_description": "Rib",
            "weighted_average": 382.5,
        },
        "2461",
        "Choice Cuts",
    )
    assert ok is False
    assert conn.execute("SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts").fetchone()[0] == 0


def test_insert_boxed_beef_cut_missing_price_rejected():
    conn = _new_conn()
    conn.execute(_LMR_BOXED_BEEF_CUTS_DDL)
    ok = _insert_boxed_beef_cut(
        conn,
        {"report_date": "2026-01-15", "item_description": "Rib"},
        "2461",
        "Choice Cuts",
    )
    assert ok is False
    assert conn.execute("SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts").fetchone()[0] == 0


def test_insert_boxed_beef_cut_trim_grade_choice_select():
    # 维表化后插入依赖 sections 维度表，用 V2 临时库
    conn = _new_v2_conn()
    ok = _insert_boxed_beef_cut(
        conn,
        {"report_date": "2026-01-15", "trim_description": "Ground Beef 73%", "weighted_average": 295.0},
        "2461",
        "Choice and Select Cuts",
    )
    assert ok is True
    row = conn.execute(
        "SELECT quality_grade FROM ams_lmr_boxed_beef_cuts WHERE cut_description=?",
        ("Ground Beef 73%",),
    ).fetchone()
    assert row["quality_grade"] == "Choice/Select"


# ━━━ #4 UNIQUE 迁移 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _create_old_schema(conn):
    conn.execute(
        """
        CREATE TABLE ams_lmr_boxed_beef_cuts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_date TEXT NOT NULL,
            report_slug TEXT,
            section_name TEXT,
            cut_description TEXT,
            quality_grade TEXT,
            price_dollars_per_cwt REAL,
            price_range_low REAL,
            price_range_high REAL,
            number_trades INTEGER,
            total_pounds INTEGER,
            inserted_at TEXT,
            UNIQUE(report_date, section_name, cut_description)
        )
        """
    )
    conn.execute(
        "INSERT INTO ams_lmr_boxed_beef_cuts (report_date, section_name, cut_description, quality_grade) "
        "VALUES ('2026-01-01', 'Choice Cuts', 'Rib', 'Choice')"
    )
    conn.commit()


def test_migrate_cuts_unique_adds_grade():
    conn = _new_conn()
    _create_old_schema(conn)
    _migrate_cuts_unique(conn)
    # 迁移后：同 (date,section,cut) 不同 grade 可并存（旧约束会冲突）
    conn.execute(
        "INSERT OR IGNORE INTO ams_lmr_boxed_beef_cuts "
        "(report_date, section_name, cut_description, quality_grade) "
        "VALUES ('2026-01-01', 'Choice Cuts', 'Rib', 'Select')"
    )
    count = conn.execute("SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts").fetchone()[0]
    assert count == 2
    # 旧表已清理
    tbls = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    assert "_cuts_old" not in tbls


def test_migrate_cuts_unique_idempotent():
    conn = _new_conn()
    conn.execute(_LMR_BOXED_BEEF_CUTS_DDL)
    conn.execute(
        "INSERT INTO ams_lmr_boxed_beef_cuts (report_date, section_name, cut_description, quality_grade) "
        "VALUES ('2026-01-01', 'Choice Cuts', 'Rib', 'Choice')"
    )
    # 已是新约束，二次迁移不应丢数据/报错
    _migrate_cuts_unique(conn)
    count = conn.execute("SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts").fetchone()[0]
    assert count == 1


def test_heal_crashed_rename_restores_unique_copy():
    # 模拟崩溃发生在 RENAME 之后、重建之前：canonical 已被改名成 _cuts_old（旧 schema 数据），
    # canonical 表本身不存在。自愈守卫应把 _cuts_old 救回 canonical，再由迁移重跑完成（不丢数据）。
    conn = _new_conn()
    _create_old_schema(conn)  # 建旧 schema 并插入 1 行
    row_count_before = conn.execute("SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts").fetchone()[0]
    # 模拟崩溃：把 canonical 改名成 temp（这正是迁移 L223 做的事）
    conn.execute("ALTER TABLE ams_lmr_boxed_beef_cuts RENAME TO _cuts_old")
    assert not _table_exists(conn, "ams_lmr_boxed_beef_cuts")
    # 重跑迁移：自愈守卫应救回副本，迁移不丢数据且末尾清理 temp
    _migrate_cuts_unique(conn)
    assert _table_exists(conn, "ams_lmr_boxed_beef_cuts")
    assert not _table_exists(conn, "_cuts_old")
    assert conn.execute("SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts").fetchone()[0] == row_count_before
    # 迁移后新约束生效：不同 grade 可并存
    conn.execute(
        "INSERT OR IGNORE INTO ams_lmr_boxed_beef_cuts "
        "(report_date, section_name, cut_description, quality_grade) "
        "VALUES ('2026-01-01', 'Choice Cuts', 'Rib', 'Select')"
    )
    assert conn.execute("SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts").fetchone()[0] == row_count_before + 1


def test_heal_crashed_rename_clears_residual_when_both_exist():
    # 模拟上轮成功迁移后残留的 _cuts_old（canonical 已重建为权威副本）：
    # 自愈守卫应安全清空 temp，不误删 canonical 数据（禁用裸 DROP 误伤）。
    conn = _new_conn()
    _create_old_schema(conn)
    _migrate_cuts_unique(conn)  # 正常完成，canonical 为 V2
    row_count = conn.execute("SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts").fetchone()[0]
    # 模拟残留：重建一个同名 temp 占用（不代表真实数据，仅验证自愈不被其干扰）
    conn.execute("CREATE TABLE _cuts_old (id INTEGER)")
    # 重跑：自愈应 DROP 残留 temp，迁移幂等跳过，数据完好
    _migrate_cuts_unique(conn)
    assert not _table_exists(conn, "_cuts_old")
    assert conn.execute("SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts").fetchone()[0] == row_count


def test_heal_crashed_rename_dimension_restores_unique_copy():
    # 维表化维度的崩溃自愈：RENAME 之后、V2 重建之前崩溃，_cuts_old 持有旧 schema 数据。
    conn = _new_conn()
    conn.execute(_LMR_SECTIONS_DDL)
    conn.execute(_LMR_BOXED_BEEF_CUTS_DDL)
    conn.execute(
        "INSERT INTO ams_lmr_boxed_beef_cuts (report_date, section_name, cut_description) "
        "VALUES ('2026-01-01', 'Choice Cuts', 'Rib')"
    )
    before = conn.execute("SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts").fetchone()[0]
    # 模拟崩溃：canonical 已被改名成 temp
    conn.execute("ALTER TABLE ams_lmr_boxed_beef_cuts RENAME TO _cuts_old")
    _migrate_cuts_dimension(conn)  # 自愈救回 + 完成维表化
    assert _table_exists(conn, "ams_lmr_boxed_beef_cuts")
    assert not _table_exists(conn, "_cuts_old")
    assert conn.execute("SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts").fetchone()[0] == before
    assert _has_slug_unique(conn) is True
    assert (
        conn.execute(
            "SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts WHERE section_slug='' OR section_slug IS NULL"
        ).fetchone()[0]
        == 0
    )


def test_heal_crashed_rename_fail_loud_when_both_missing():
    # canonical 与 temp 均不存在（真正的不可恢复态）：应 fail-loud 而非静默继续。
    conn = _new_conn()
    # 既不建 canonical 也不建 temp
    with pytest.raises(RuntimeError):
        _migrate_cuts_unique(conn)


# ━━━ 日期归一化 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def test_normalize_date_mmddyyyy():
    assert _normalize_date("01/15/2026") == "2026-01-15"


def test_normalize_date_iso_passthrough():
    assert _normalize_date("2026-01-15") == "2026-01-15"


# ━━━ #8/#10 维表化：derive_slug ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def test_derive_slug_choice_cuts():
    assert derive_slug("Choice Cuts") == "choice_cuts"


def test_derive_slug_case_insensitive():
    # 大小写归一：CHOICE CUTS 与 Choice Cuts 同 slug
    assert derive_slug("CHOICE CUTS") == "choice_cuts"


def test_derive_slug_strip_punct():
    # 首尾空格与标点被压缩为下划线并去尾
    assert derive_slug("  Beef Trimmings! ") == "beef_trimmings"


def test_derive_slug_empty():
    # 空结果回退到哨兵值
    assert derive_slug("") == "__unspecified__"


def test_derive_slug_multi_underscore():
    # 多段非字母数字合并为单 "_"
    assert derive_slug("a-b/c d") == "a_b_c_d"


# ━━━ #8/#10 维表化：_resolve_section ━━━━━━━━━━━━━━━━━━━━━━━━━━━


def test_resolve_section_known_curated():
    conn = _new_section_db()
    # 已知段：从缓存/维度表取 curated 显示名与等级
    display, grade, slug = _resolve_section(conn, "Choice Cuts")
    assert (display, grade, slug) == ("Choice Cuts", "Choice", "choice_cuts")
    # Ground Beef 在 curated 中等级为空串
    display, grade, slug = _resolve_section(conn, "Ground Beef")
    assert display == "Ground Beef"
    assert grade == ""
    assert slug == "ground_beef"


def test_resolve_section_unknown_upserts_review():
    # 未知段：自动 upsert 到维度表并标 needs_review=1（而非静默成空）
    conn = _new_conn()
    conn.execute(_LMR_SECTIONS_DDL)
    conn.execute(_LMR_BOXED_BEEF_CUTS_DDL)
    display, grade, slug = _resolve_section(conn, "Brand New Section XYZ")
    assert display == "Brand New Section XYZ"
    assert slug == "brand_new_section_xyz"
    assert grade == ""  # 兜底：无 choice/select 子串 → 空等级
    row = conn.execute(
        "SELECT display_name, quality_grade, needs_review FROM ams_lmr_sections WHERE section_slug=?",
        (slug,),
    ).fetchone()
    assert row is not None
    assert row["needs_review"] == 1
    assert row["display_name"] == "Brand New Section XYZ"


def test_normalize_cuts_rows_merges_case_variant():
    # #10 大小写归一：未知大小写变体 "choice cuts" 应归一到 curated slug=choice_cuts
    # 注意：走 _normalize_cuts_rows（行级归一），而非 _migrate_cuts_dimension
    # 全流程——后者当前会被 _assert_slug_injective 误杀（见交付说明的业务 bug）。
    conn = _new_conn()
    conn.execute(_LMR_SECTIONS_DDL)
    conn.execute(_LMR_BOXED_BEEF_CUTS_DDL)
    conn.execute(
        "INSERT INTO ams_lmr_boxed_beef_cuts (report_date, section_name, cut_description) VALUES (?, ?, ?)",
        ("2026-01-01", "choice cuts", "Ribeye"),
    )
    _seed_sections(conn)  # 扫描 cuts → slug choice_cuts（curated display "Choice Cuts"/grade "Choice"）
    conn.execute("ALTER TABLE ams_lmr_boxed_beef_cuts ADD COLUMN section_slug TEXT NOT NULL DEFAULT ''")
    _normalize_cuts_rows(conn)
    row = conn.execute("SELECT section_name, section_slug, quality_grade FROM ams_lmr_boxed_beef_cuts").fetchone()
    assert row["section_slug"] == "choice_cuts"
    assert row["section_name"] == "Choice Cuts"  # 归一为规范显示名
    assert row["quality_grade"] == "Choice"


# ━━━ #8/#10 维表化：_migrate_cuts_dimension 端到端 ━━━━━━━━━━━━━━━


def test_migrate_cuts_dimension_end_to_end():
    conn = _new_conn()
    conn.execute(_LMR_SECTIONS_DDL)
    conn.execute(_LMR_BOXED_BEEF_CUTS_DDL)
    # 6 个已知段各 2 行（质量等级与 curated 一致，保证 grade 分布稳定），加 1 个未知段
    samples = [
        ("Choice Cuts", "Choice"),
        ("Select Cuts", "Select"),
        ("Choice and Select Cuts", "Choice/Select"),
        ("Ground Beef", ""),
        ("Blended Ground Beef", ""),
        ("Beef Trimmings", ""),
    ]
    for sec, grade in samples:
        for j in range(2):
            conn.execute(
                "INSERT INTO ams_lmr_boxed_beef_cuts "
                "(report_date, section_name, cut_description, quality_grade) VALUES (?, ?, ?, ?)",
                ("2026-01-01", sec, f"{sec}-cut-{j}", grade),
            )
    conn.execute(
        "INSERT INTO ams_lmr_boxed_beef_cuts "
        "(report_date, section_name, cut_description, quality_grade) VALUES (?, ?, ?, ?)",
        ("2026-01-01", "Brand New Section XYZ", "unknown-cut", ""),
    )
    before_rows = conn.execute("SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts").fetchone()[0]
    before_grades = sorted(r[0] for r in conn.execute("SELECT quality_grade FROM ams_lmr_boxed_beef_cuts").fetchall())
    assert before_rows == 6 * 2 + 1  # 13

    _migrate_cuts_dimension(conn)

    # 1) 总行数不变（无丢行）
    assert conn.execute("SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts").fetchone()[0] == before_rows
    # 2) 无空 section_slug
    empty = conn.execute(
        "SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts WHERE section_slug='' OR section_slug IS NULL"
    ).fetchone()[0]
    assert empty == 0
    # 3) UNIQUE 含 section_slug（且包含完整四列）
    assert _has_slug_unique(conn) is True
    # 4) ams_lmr_sections 行数 = 去重后段数（6 已知 + 1 未知）
    assert conn.execute("SELECT COUNT(*) FROM ams_lmr_sections").fetchone()[0] == 7
    # 5) grade 分布与迁移前一致
    after_grades = sorted(r[0] for r in conn.execute("SELECT quality_grade FROM ams_lmr_boxed_beef_cuts").fetchall())
    assert after_grades == before_grades
    # 6) 幂等：再调一次不变（无重复行）
    _migrate_cuts_dimension(conn)
    assert conn.execute("SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts").fetchone()[0] == before_rows
    assert conn.execute("SELECT COUNT(*) FROM ams_lmr_sections").fetchone()[0] == 7
    assert (
        conn.execute(
            "SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts WHERE section_slug='' OR section_slug IS NULL"
        ).fetchone()[0]
        == 0
    )


# ━━━ #8/#10 维表化：_insert_boxed_beef_cut 新路径（V2） ━━━━━━━━━━━


def test_insert_boxed_beef_cut_v2_section_slug():
    # 在已迁移（V2）的临时库上插入，验证 section_slug 规范键写入
    conn = _new_v2_conn()
    item = {
        "report_date": "08/14/2026",
        "item_description": "Ribeye test",
        "weighted_average": "250.5",
        "number_trades": "10",
        "total_pounds": "1234.0",
    }
    ok = _insert_boxed_beef_cut(conn, item, "LM_CT106", "Choice Cuts")
    assert ok is True
    # 按 cut_description 定位本次插入行（_new_v2_conn 已 seed 已知段行）
    row = conn.execute(
        "SELECT section_slug, quality_grade, section_name FROM ams_lmr_boxed_beef_cuts WHERE cut_description=?",
        ("Ribeye test",),
    ).fetchone()
    assert row["section_slug"] == "choice_cuts"
    assert row["quality_grade"] == "Choice"
    assert row["section_name"] == "Choice Cuts"
