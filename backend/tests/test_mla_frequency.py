"""Test C — mla 频率 daily / skipped 取值守卫（守住修复点 ⑤）。

覆盖 2026-09-06 修复 B1：
- MLACollector._update_frequency 必须为 "daily"。
  若被改回 "monthly:15"，非 15 号的手工/自动更新会被 should_collect 判定为
  SKIPPED（静默跳过），导致 MLA 手动更新在大部分日期根本不执行。
- 用 evaluate_fetch_success 校验：daily 频率下，非 15 号带数据的采集应返回
  success=True（而非 skipped / failed），证明 B1 修复路径成立。

不依赖真实网络；should_collect / evaluate_fetch_success 均为纯函数。
"""

from __future__ import annotations

from datetime import datetime

from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
    evaluate_fetch_success,
)
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.mla_collector import (
    MLACollector,
)

EXPECTED_FREQUENCY = "daily"


def test_mla_update_frequency_is_daily() -> None:
    """修复点 ⑤ 直接守卫：_update_frequency 必须保持 daily。"""
    assert MLACollector._update_frequency == EXPECTED_FREQUENCY, (
        f"MLACollector._update_frequency 应为 '{EXPECTED_FREQUENCY}'（B1 修复），"
        f"实际为 '{MLACollector._update_frequency}'——若改回 monthly:15 会导致非 15 号更新被 SKIPPED"
    )


def test_mla_not_skipped_on_non_15th_day() -> None:
    """核心回归守卫：daily 频率下，非 15 号不应被 SKIPPED。

    若 _update_frequency 被误改为 'monthly:15'，下列任意非 15 号日期都会让
    should_collect 返回 (False, ...) → 采集被跳过。该测试会因此失败，从而被 CI 拦截。
    """
    collector = MLACollector(db_session=None)
    non_15th_days = [
        datetime(2026, 3, 10),  # 周二，非 15 号
        datetime(2026, 9, 3),  # 周四，非 15 号
        datetime(2026, 1, 28),  # 周三，非 15 号
        datetime(2026, 12, 1),  # 周二，非 15 号
    ]
    for dt in non_15th_days:
        should_run, reason = collector.should_collect(now=dt)
        assert should_run is True, (
            f"MLA 在非 15 号 {dt.date()} 被跳过（should_collect=False，reason={reason!r}）。"
            f"这说明 _update_frequency 可能已被改回 monthly:15，破坏了 B1 修复。"
        )


def test_mla_runs_on_15th_day_too() -> None:
    """即便落在 15 号，daily 频率仍应运行（对照，确认语义一致）。"""
    collector = MLACollector(db_session=None)
    should_run, _ = collector.should_collect(now=datetime(2026, 3, 15))
    assert should_run is True


def test_evaluate_fetch_success_non_15th_manual_update_is_success() -> None:
    """用 evaluate_fetch_success 校验：非 15 号带新数据的采集返回 success=True。

    这是 B1 修复的判定口径：daily 频率让采集如期执行，且成功判定不被静默掉。
    """
    # 非全量、非首次、写入了 10 行 → 应判成功（不是 skipped，也不是 silent-zero 失败）
    success, msg = evaluate_fetch_success(
        inserted=10,
        errors=0,
        full_refresh=False,
        is_first_fetch=False,
        source_name="mla",
    )
    assert success is True
    assert msg is None

    # 增量窗口、上游无新数据（0 行）也属正常 → 仍 success（关键：不是 SKIPPED 语义，
    # 也不是 silent-zero 失败，因为那是 full_refresh/first_fetch 才触发的守卫）
    success2, _ = evaluate_fetch_success(
        inserted=0,
        errors=0,
        full_refresh=False,
        is_first_fetch=False,
        source_name="mla",
    )
    assert success2 is True

    # 反例：全量重采却 0 行 0 错误 → 必须判失败（静默掉数据守卫，证明 evaluate_fetch_success
    # 不会把"空结果"误报为 success）
    success3, msg3 = evaluate_fetch_success(
        inserted=0,
        errors=0,
        full_refresh=True,
        is_first_fetch=False,
        source_name="mla",
    )
    assert success3 is False
    assert msg3 is not None and "SILENT-ZERO-GUARD" in msg3
