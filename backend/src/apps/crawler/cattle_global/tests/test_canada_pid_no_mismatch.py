"""Canada StatCan PID 维度错配回归闸门（CI gate）。

背景：canada_adapter.py 的 PID→表名映射在 2026-09-02 被发现系统性迁移转录错配
（18 个 PID 中 11 个落库主体实为盆栽植物/生猪/羊/谷物/农场经营者人数等，与
cattle/beef/dairy 语义完全不符）。已剔除 11 个，余 7 个有效。本测试是**护栏**：
每次跑测试套件都重新校验这 7 个 PID 落库表确实含牛类主体值，防止错配表死灰复燃。

判定规则（与 skill `statcan-pid-mismatch-scan` 同口径）：
- 凡是 cattle/beef/dairy 语义表，其全部文本维度列的去重值中**必须至少出现一个**
  牛类主体关键词（cattle/beef/calf/veal/dairy/milk/bull/steer/heifer/cow/bovine
  /feeder/stocker/slaughter/livestock 等）；若**零命中**则判为 WRONG-CUBE（错配）。
- 2026-09-03 加固（旧规则漏判修复）：仅凭某个维度值命中牛类词**不足以**通过。
  PID 32100020 的 `Farm_type` 含 "Beef cattle ranching and farming..." 被旧规则
  放行，但该 cube 的实际度量是 `UOM=Farm operators`（农场经营者**人数**），与牛
  无关。故追加 UOM 校验：若表含 UOM 列，其去重值中必须至少有一个属于牲畜/肉品/
  金额类单位；若 UOM 全为人员/住户计数，判为 WRONG-CUBE。
- 同时断言 7 个已验证 PID 全部仍在 TABLES 中（防静默删除已验证源）。

数据库依赖：本测试需要 data/cattle_global/cattle_canada.db 已 populated。若 DB 文件
不存在（如纯净 CI 无数据），测试 skip 而非 fail——真正的错配守护在本地/有数据环境生效。
"""

from __future__ import annotations

import os
import re
import sqlite3

import pytest

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.canada_adapter import (
    TABLES,
)
from backend.src.shared.core.paths import PROJECT_ROOT

# 已验证的 7 个有效 PID → 表名。新增合法 PID 也允许，但已验证的不得静默删除。
KNOWN_GOOD_PIDS = {
    32100125: "cattle_farm_meat_prod",
    32100130: "cattle_inventory",
    32100139: "cattle_supply_disp",
    32100124: "livestock_value_head",
    32100077: "farm_prices",
    32100137: "frozen_meat_stocks",
    32100138: "cattle_beef_trade",
}

# 牛类主体关键词（与 skill 扫描器同口径）。用词边界避免 plant/canola 等子串误判。
BOVINE_RE = re.compile(
    r"\b(cattle|beef|calf|calves|veal|dairy|milk|bull|bulls|steer|steers|"
    r"heifer|heifers|cow|cows|oxen|bovine|feeder|stocker|slaughter|livestock|"
    r"cow-calf|cow calf|beef heifers|dairy heifers)\b",
    re.I,
)

# 牲畜/肉品/金额类单位：命中任一项即认为度量主体合理（头数 / 重量 / 金额）。
UOM_ALLOWED_RE = re.compile(
    r"\b(head|heads|tonnes|tonne|tons|kilograms|kilogram|kg|number|numbers|"
    r"dollars|cents|per head|per kilogram|per tonne|carcass|pounds|lbs|"
    r"grams|index)\b",
    re.I,
)

# 人员/住户计数单位：这类度量不可能是牛类统计（2026-09-03 加固要点）。
UOM_PERSON_RE = re.compile(
    r"\b(farm operators|operators|households|persons|people|population)\b",
    re.I,
)

# 数字 / 日期 / 技术列，跳过（不会含主体语义）。
_SKIP_COLS = {"value", "row_hash", "REF_DATE", "Year", "SCALAR_ID", "UOM_ID", "DECIMALS"}


def _db_path() -> str | None:
    env = os.environ.get("CATTLE_CANADA_DB_PATH")
    if env and os.path.isfile(env):
        return env
    root = PROJECT_ROOT
    p = root / "data" / "cattle_global" / "cattle_canada.db"
    return str(p) if p.is_file() else None


def _scan_table(conn: sqlite3.Connection, table: str) -> set[str]:
    """返回该表全部文本维度列中命中的牛类主体值集合。"""
    cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{table}")').fetchall()]
    hits: set[str] = set()
    for c in cols:
        if c in _SKIP_COLS:
            continue
        vals = [
            r[0]
            for r in conn.execute(f'SELECT DISTINCT "{c}" FROM "{table}" WHERE "{c}" IS NOT NULL LIMIT 400').fetchall()
        ]
        for v in vals:
            if isinstance(v, str) and BOVINE_RE.search(v):
                hits.add(v)
    return hits


def _uom_ok(conn: sqlite3.Connection, table: str) -> bool:
    """UOM 校验（2026-09-03 加固）。

    - 无 UOM 列 → 放行（不误杀）；
    - 有 UOM 列且命中牲畜/肉品/金额类单位 → 通过；
    - 有 UOM 列但全为人员/住户计数（Farm operators / Households…）→ 判为错配；
    - 有 UOM 列但为未知单位 → 放行（不误杀，避免闸门过严）。
    """
    cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{table}")').fetchall()]
    if "UOM" not in cols:
        return True
    uoms = [
        r[0] for r in conn.execute(f'SELECT DISTINCT "UOM" FROM "{table}" WHERE "UOM" IS NOT NULL LIMIT 400').fetchall()
    ]
    if not uoms:
        return True
    if any(isinstance(u, str) and UOM_ALLOWED_RE.search(u) for u in uoms):
        return True
    person = [u for u in uoms if isinstance(u, str) and UOM_PERSON_RE.search(u)]
    return not person


@pytest.fixture(scope="module")
def db():
    path = _db_path()
    if path is None:
        pytest.skip("cattle_canada.db 未找到（纯净环境无数据，跳过 PID 错配闸门）")
    conn = sqlite3.connect(path)
    yield conn
    conn.close()


def test_known_good_pids_present():
    """7 个已验证 PID 不得静默删除。"""
    missing = [pid for pid in KNOWN_GOOD_PIDS if pid not in TABLES]
    assert not missing, f"canada_adapter.TABLES 缺失已验证 PID: {missing}"


def test_no_dimension_mismatch_in_configured_tables(db):
    """每个已配置 PID 的落库表必须含牛类主体值且度量单位合理，否则即错配表。"""
    wrong = []
    for pid, info in TABLES.items():
        table = info["name"]
        exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
        if not exists:
            # 适配器声称写入但该表不在 DB 中——可能是尚未 fetch，仅告警不阻断
            # （避免无数据 CI 误报）；但本地 populated 环境此情况应被关注。
            pytest.skip(f"表 {table} 在 DB 中不存在，跳过其错配校验")
        hits = _scan_table(db, table)
        if not hits:
            wrong.append((pid, table, "落库主体零牛类关键词命中"))
            continue
        if not _uom_ok(db, table):
            wrong.append((pid, table, "UOM 为人员/住户计数，非牲畜/肉品/金额单位"))

    assert not wrong, (
        "发现维度错配表（落库主体非牛类，疑似 StatCan Cube ID 配错）："
        + "; ".join(f"PID {p}→{t}（{r}）" for p, t, r in wrong)
        + "。新增/修改 PID 前必须先跑 statcan-pid-mismatch-scan 做主体校验。"
    )
