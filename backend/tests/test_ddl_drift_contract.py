"""DDL 漂移契约 —— 同库同表不得有多份列集不一致的建表语句。

背景（2026-09-24 修 ``logs.db`` 时发现的**同一类**缺陷）
------------------------------------------------------
同一张表可能在多个模块里各写一份 ``CREATE TABLE IF NOT EXISTS``。SQLite 的语义是
**谁先跑谁定 schema**，后来的那句静默变成空操作。于是：

* ``operation_logs``：``core/logs.py`` 与 ``repositories/logs_repository.py`` 各建一份，
  列集不同（偏审计语义 vs 偏请求语义）。真库是历史 ALTER 叠加出的并集，所以本地永不
  暴露 —— **全新部署（CI / 新机器 / 空库）必然报 no such column**。
* ``pasture_spei``：读取侧兜底 DDL 比写入侧少 ``pet`` / ``water_balance`` 两列。若读
  请求先到，就会先造出一张残缺表，随后采集器 INSERT 直接失败。
* ``mars_*`` / ``agridata_beef_prices`` / ``mla_reports_index``：写入侧 INSERT 明确
  引用某列，而建表语句没有该列 —— 同样是只在空库上才炸。

共同特征：**本机永远绿灯，全新部署才失败**。所以必须由门禁而非人眼来守。

单一真相点
----------
规则的**实际实现**在 ``backend/scripts/ddl_drift_check.py``（纯标准库，约 1s，只读
不写库，可被 CI / husky pre-commit 直接调用）。本测试只做薄封装，避免规则在两处
各写一遍后漂移。受审库范围与白名单理由见该脚本文档字符串与 ``AUDITED_DB_GLOBS`` /
``ALLOWLIST``。
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

_SCRIPTS = REPO / "backend" / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import ddl_drift_check  # noqa: E402  (依赖上面的 sys.path 注入)


def test_no_ddl_column_drift_against_live_databases():
    """生产代码里的建表语句必须与受审库的真实列集逐列一致。

    CI 是瘦检出（``data/`` 被 gitignore），此时无库可比对 —— 必须 ``skip`` 而不是
    当通过，否则「没检查」会被误读成「检查过了」。
    """
    result = ddl_drift_check.check()
    if result["skip_reason"]:
        pytest.skip(str(result["skip_reason"]))
    assert not result["violations"], "发现 DDL 列集漂移（新库上会报 no such column）：\n" + "\n".join(
        f"  {item}" for item in result["violations"]
    )


def test_allowlist_has_no_stale_entries():
    """白名单条目对应的 DDL 必须仍然存在 —— 防止白名单腐化成僵尸。"""
    result = ddl_drift_check.check()
    if result["skip_reason"]:
        pytest.skip(str(result["skip_reason"]))
    assert not result["stale_allowlist"], "白名单已失效，请删除对应条目：\n" + "\n".join(
        f"  {item}" for item in result["stale_allowlist"]
    )


def test_checker_actually_parses_ddl():
    """自检：解析器不能因为正则失配而「静默通过」。

    曾经踩过 —— 正则把结尾的 ``\"\"\"`` 吃进匹配串，交给 sqlite 解析全报
    ``unrecognized token``，于是 143 条 DDL 全被当成「动态拼接」跳过，检查器
    看起来通过但什么都没查。这里断言静态可比对的 DDL 数量下限。
    """
    result = ddl_drift_check.check()
    if result["skip_reason"]:
        pytest.skip(str(result["skip_reason"]))
    assert result["checked"] >= 50, (
        f"仅比对了 {result['checked']} 处 DDL —— 解析器疑似又失配了"
        f"（动态跳过 {result['dynamic']} 条），请先修解析再信结论"
    )
