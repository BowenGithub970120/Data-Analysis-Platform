"""
新西兰适配器回归测试 —— 修复 2 验证
==================================

修复 2：`fetch_new_zealand` 在 `get_api_key("new_zealand")` 抛 RuntimeError
（API key 未配置）时，返回值由 `{"inserted":0,"skipped":0,"errors":0}`
改为 `errors: 1`。

本测试：
1. mock `get_api_key("new_zealand")` 抛 RuntimeError，
   断言返回字典 `errors == 1` 且 `inserted == 0`（防御性变更，key 缺失不再误判 SUCCESS）。
2. 闭环验证判定语义：`evaluate_fetch_success(errors=1)` 返回 `(False, ...)`，
   即 key 缺失时 NZ 源会被判为 FAILED（不再被 nzmb 合并写入后误判 SUCCESS）。

注意：RuntimeError 分支在 `fetch_new_zealand` 入口即被捕获并返回，
不会触碰数据库 / 网络，因此无需准备真实 SQLite 源 DB。
"""

import asyncio
import sqlite3
from unittest.mock import AsyncMock, patch

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.new_zealand_adapter import (
    fetch_new_zealand,
)

# 目标 patch 路径：必须指向 new_zealand_adapter 模块命名空间内的 get_api_key
# （该模块通过 `from ...shared.config import get_api_key` 绑定到自身命名空间）。
_GET_API_KEY_TARGET = "backend.src.apps.crawler.cattle_global.infrastructure.adapters.new_zealand_adapter.get_api_key"


async def test_missing_api_key_returns_errors_one():
    """get_api_key 抛 RuntimeError 时，fetch_new_zealand 应返回 errors=1 且 inserted=0。

    验证修复 2 的核心分支：key 缺失 → errors=1（之前是 errors=0，会被误判 SUCCESS）。
    source_db_path 在该分支不会被打开，传占位路径即可。
    """
    with patch(_GET_API_KEY_TARGET, side_effect=RuntimeError("Missing STATS_NZ_API_KEY")):
        result = await fetch_new_zealand("/tmp/should-not-be-opened.db")

    assert result["inserted"] == 0
    assert result["skipped"] == 0
    assert result["errors"] == 1


def test_missing_api_key_sync_wrapper_returns_errors_one():
    """同步入口封装（asyncio.run）同样应得到 errors=1（覆盖非 async 调用场景）。"""
    with patch(_GET_API_KEY_TARGET, side_effect=RuntimeError("Missing STATS_NZ_API_KEY")):
        result = asyncio.run(fetch_new_zealand("/tmp/placeholder.db"))

    assert result["errors"] == 1
    assert result["inserted"] == 0


def test_missing_api_key_triggers_failed_evaluation():
    """闭环：errors=1 应被 evaluate_fetch_success 判为 FAILED（errors>0 → False）。

    这印证了修复 2 的防御价值：key 缺失时 NZ 源被判 FAILED，
    不再因 errors=0 被 nzmb 合并写入后误判 SUCCESS。
    """
    from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
        evaluate_fetch_success,
    )

    success, msg = evaluate_fetch_success(inserted=0, skipped=0, errors=1, source_name="new_zealand")
    assert success is False
    assert "1 row error" in (msg or "")


# ━━━ 年度源增量重查（修复 3）━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#
# 修复 3：年度普查源（_ANNUAL_DATASETS，如 AGR_AGR_003）即便 fetch_state.completed=1，
# 增量模式也应重拉以纳入新年份；且写回必须幂等（DELETE+重插，无唯一约束下不重复追加）。
# 同时非年源（completed=1）仍应被跳过。

# 假 SDMX 数据集（2  livestock × 2 area × 2 year = 8 观测值）
_SDMX_DATA: dict = {
    "data": {
        "structures": [
            {
                "dimensions": {
                    "observation": [
                        {
                            "id": "LIVESTOCK_AGR_AGR_003",
                            "values": [
                                {"id": "0", "name": "Dairy cattle"},
                                {"id": "1", "name": "Beef cattle"},
                            ],
                        },
                        {
                            "id": "AREA_AGR_AGR_003",
                            "values": [
                                {"id": "0", "name": "Northland"},
                                {"id": "1", "name": "Auckland"},
                            ],
                        },
                        {
                            "id": "YEAR_AGR_AGR_003",
                            "values": [
                                {"id": "0", "name": "2024"},
                                {"id": "1", "name": "2025"},
                            ],
                        },
                    ]
                }
            }
        ],
        "dataSets": [
            {
                "observations": {
                    "0:0:0": [123.0],
                    "1:0:0": [45.0],
                    "0:1:0": [67.0],
                    "1:1:0": [89.0],
                    "0:0:1": [130.0],
                    "1:0:1": [50.0],
                    "0:1:1": [70.0],
                    "1:1:1": [95.0],
                }
            }
        ],
    }
}


def _fake_resp(status: int, json_data=None):
    """构造一个支持 async-with 的假 aiohttp 响应。"""
    r = AsyncMock()
    r.status = status
    if json_data is not None:
        r.json = AsyncMock(return_value=json_data)
    r.__aenter__.return_value = r
    r.__aexit__.return_value = False
    return r


def test_annual_dataset_re_fetched_in_incremental_and_idempotent(tmp_path):
    """年度源 completed=1 时增量仍重拉；非年源 completed=1 仍跳过；写回幂等无重复。

    步骤：
    1. 预置 AGR_AGR_003(completed=1) 与 AGR_AGR_999(completed=1)。
    2. mock aiohttp：catalog 返回两个 cattle 数据流；仅 AGR_AGR_003 提供 SDMX 数据。
    3. 跑两次增量 fetch_new_zealand，断言：
       - AGR_AGR_003 数据 URL 被拉取（未跳过）
       - AGR_AGR_999 数据 URL 未被拉取（仍跳过）
       - nz_livestock 行数恒为 8（两次运行无增长 = 幂等）
    """
    db = str(tmp_path / "nz_annual_test.db")
    c = sqlite3.connect(db)
    # 与 migrations/cattle_global/cattle_new_zealand/0002_fetch_state_v2.sql 对齐：
    # 生产代码（state_store.is_completed / write_fetch_state_v2）自 Q3 起只读写 fetch_state_v2，
    # v1 fetch_state 仅由 migrate_fetch_state 做一次性只读迁移且要求 v2 已存在。
    # 故测试直接建 fetch_state_v2 并预置 completed=1（与旧 v1 语义一致）。
    c.execute(
        """CREATE TABLE fetch_state_v2 (
            source TEXT NOT NULL, report_id TEXT NOT NULL, from_date TEXT,
            to_date TEXT, completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            last_data_date TEXT, updated_at TEXT,
            PRIMARY KEY (source, report_id, from_date, to_date))"""
    )
    c.execute(
        "INSERT INTO fetch_state_v2 "
        "(source, report_id, from_date, to_date, completed, row_count, last_data_date, updated_at) "
        "VALUES('new_zealand','AGR_AGR_003','','',1,19626,'',datetime('now'))"
    )
    c.execute(
        "INSERT INTO fetch_state_v2 "
        "(source, report_id, from_date, to_date, completed, row_count, last_data_date, updated_at) "
        "VALUES('new_zealand','AGR_AGR_999','','',1,10,'',datetime('now'))"
    )
    c.commit()
    c.close()

    data_urls: list[str] = []

    def resp_for(url: str):
        data_urls.append(url)
        if "dataflow/all" in url:
            return _fake_resp(
                200,
                {
                    "references": {
                        "u:AGR_AGR_003": {"id": "AGR_AGR_003", "name": "Livestock Numbers by Regional Council"},
                        "u:AGR_AGR_999": {"id": "AGR_AGR_999", "name": "Cattle Slaughter Summary"},
                    }
                },
            )
        if "/data/STATSNZ," in url:
            df = url.split("STATSNZ,")[1].split(",")[0]
            if df == "AGR_AGR_003":
                return _fake_resp(200, _SDMX_DATA)
            # 非年源不应被拉取；返回空数据以防意外
            return _fake_resp(200, {"data": {"structures": [{"dimensions": {"observation": []}}], "dataSets": [{}]}})
        return _fake_resp(404)

    session = AsyncMock()
    # 让 `async with aiohttp.ClientSession(...) as s` 拿到的就是本 mock（含 .get）
    session.__aenter__.return_value = session
    # aiohttp 的 session.get 同步返回上下文管理器（非协程），故用普通函数直返响应
    session.get = lambda url, **kw: resp_for(url)

    with patch("aiohttp.ClientSession", return_value=session), patch(_GET_API_KEY_TARGET, return_value="dummy-key"):
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.new_zealand_adapter import (
            fetch_new_zealand,
        )

        res1 = asyncio.run(fetch_new_zealand(db, full_refresh=False))
        res2 = asyncio.run(fetch_new_zealand(db, full_refresh=False))

    # 年源被拉取（数据 URL 命中）
    assert any("STATSNZ,AGR_AGR_003,1.0" in u for u in data_urls), "AGR_AGR_003 应被增量重拉"
    # 非年源被跳过（数据 URL 未命中）
    assert not any("STATSNZ,AGR_AGR_999" in u for u in data_urls), "AGR_AGR_999 应被跳过"

    c = sqlite3.connect(db)
    n = c.execute("SELECT COUNT(*) FROM nz_livestock").fetchone()[0]
    c.close()

    assert res1["errors"] == 0 and res2["errors"] == 0
    assert n == 8, f"nz_livestock 应恒为 8 行（幂等），实际 {n}（存在重复追加）"
