"""数据文件布局契约 —— 数据不得散落源码树，联邦目录须与磁盘一致。

背景（2026-09-23 建立联邦目录时发现）
------------------------------------
顶层包迁入 ``backend/src/apps/`` 后，一批基于 ``__file__`` 推算 DB 路径的代码
静默指向了 ``backend/src/data/...``，于是**在源码树里生成了 6 个影子库**：

    backend/src/data/app/unified.db              45 表 / 1 行      ← 真库 62 表 / 5475 行
    backend/src/data/app/logs.db                 68 行             ← 真库 361208 行
    backend/src/data/app/market_insight.db       0 表              ← 真库 52602 行
    backend/src/data/cattle_global/cattle_argentina.db  0 表       ← 真库 327182 行
    backend/src/data/crawler/beef_cattle_articles.db    0 表       ← 真库 24186 行
    backend/src/apps/business_crawler/data/app/market_prices.db 0 行 ← 真库 1001144 行

这类影子库**不报错**，只是静默写入一个没人读的空库——采集/写入「成功」但数据
从未落到真库。

单一真相点
----------
四条规则的**实际实现**在 ``backend/scripts/db_layout_check.py``（纯标准库，可被
CI / husky pre-commit 直接调用）。本测试只做薄封装，避免规则在测试与门禁两处
各写一遍后漂移。规则语义见该脚本文档字符串。
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

# 让布局校验脚本可被 import —— 它不在任何包内，需显式加入 sys.path。
_SCRIPTS = REPO / "backend" / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import db_layout_check  # noqa: E402  (依赖上面的 sys.path 注入)


def test_no_database_files_inside_backend_source_tree():
    """源码树内不得残留数据文件（影子库回归防线）。"""
    offenders = db_layout_check.check_backend_clean()
    assert not offenders, "backend/ 下发现数据库文件，说明有代码把 DB 路径算进了源码树：\n" + "\n".join(
        f"  {p}" for p in offenders[:20]
    )


def test_all_databases_live_under_data_dir():
    """全仓数据库必须集中在 data/ 下（data_class 分层的前提）。

    注意：CI 的临时库必须写 ``data/_tmp/``，不能写仓库根——否则本断言会红
    （见 .github/workflows/ci.yml 的 backend job）。
    """
    outside = db_layout_check.check_all_under_data()
    assert not outside, "以下库不在 data/ 下（临时库请放 data/_tmp/）：\n" + "\n".join(f"  {p}" for p in outside[:20])


def test_catalog_matches_disk():
    """联邦目录记录的库集合必须与磁盘一致（防目录腐烂）。

    跳过条件见 ``db_layout_check.check_catalog_matches_disk``：目录不存在或磁盘
    无库（CI 瘦检出）时不比对本项——真正的防线是上面两条。
    """
    missing, stale, skip_reason = db_layout_check.check_catalog_matches_disk()
    if skip_reason:
        pytest.skip(skip_reason)
    assert not missing, f"联邦目录漏记 {missing} —— 请重跑 scan_db_catalog.py"
    assert not stale, f"联邦目录含已不存在的库 {stale} —— 请重跑 scan_db_catalog.py"


def test_catalog_classifies_every_database():
    """每个库都必须有明确 data_class，不得为 unknown。"""
    unknown, skip_reason = db_layout_check.check_catalog_classified()
    if skip_reason:
        pytest.skip(skip_reason)
    assert not unknown, f"以下库未归类：{unknown} —— 请补 scan_db_catalog.classify()"
