"""测试环境的数据库 schema 引导。

为什么需要
----------
契约测试要真正打进 handler，而多数 handler 第一步就是查库。测试进程的数据目录
被重定向到了临时区（``ART_DATA_DIR``），那里是**空的**——没有表。于是 GET 会撞
``sqlite3.OperationalError: no such table: xxx``，表现为 500 或异常冒泡。

⚠️ 2026-10-13 实证：这不是"测试环境特有的假象"。此前已入库的 14 个 app 契约
测试一路绿灯，是因为**它们根本没被隔离** —— pytest 跑 ``backend/src/apps/...``
时 rootdir 解析到 ``backend/``，``backend/tests/conftest.py`` 不加载，
``ART_DATA_DIR`` 为空，测试读写的是生产 ``data/``（表都在）。把它们放进临时
数据目录一跑，立刻大面积 ``no such table``。绿灯 ≠ 合规。

引导走的两条路（都是生产同一条路，不是测试专用捷径）
----------------------------------------------------
1. ``bootstrap.db_init.init_all_databases()`` —— 组合根入口（main.py lifespan
   调用）：ORM 表 + 独立业务库（dict / logs / break_even）+ 牛肉爬虫库。
2. **迁移树** ``backend/src/db/migrations`` —— ADR-036 规定的唯一建表处。
   ORM 覆盖不到的表（如 business 的 ``drafts``/``business_records`` 在
   ``profit_analysis`` 库里）只有迁移里有 DDL，必须走 runner。

为什么不手写 ``CREATE TABLE``
------------------------------
根 conftest 记录过一次事故：``Base.metadata.create_all`` 操作**全局注册表**，
谁先跑谁建全套，曾把测试模型建进生产 ``data/app/unified.db``。本模块因此：

  · 不写任何建表语句；
  · 调用前断言 ``ART_DATA_DIR`` 存在且不指向生产 ``data/``，否则拒绝执行；
  · 迁移只对**临时目录下的库路径**执行（``db_key_to_path(db_key, data_dir)``）。

用法
----
在契约测试的 fixture 里、**导入完 app 路由模块之后**调用一次（幂等）::

    from backend.src.shared.testing.schema import ensure_test_schema

    @pytest.fixture
    async def client(self):
        ensure_test_schema()          # 必须先 import 过 app，模型才在 metadata 里
        async with open_contract_client() as ac:
            yield ac
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

_INITIALIZED = False

# 生产数据目录（归一化后比较），命中即拒绝建表。
_PROD_DATA_DIR = os.path.normcase(
    os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "data"))
)


def _assert_test_data_dir() -> str:
    """校验并返回当前 ART_DATA_DIR（必须是临时目录）。"""
    data_dir = os.environ.get("ART_DATA_DIR")
    if not data_dir:
        raise RuntimeError(
            "ensure_test_schema() 必须在测试进程内调用（backend/conftest.py 会设 ART_DATA_DIR）。"
            "脱离隔离直接跑会把表建进生产库——已拒绝执行。"
        )
    normalized = os.path.normcase(os.path.normpath(data_dir))
    if normalized.startswith(_PROD_DATA_DIR):
        raise RuntimeError(
            f"ART_DATA_DIR 指向生产数据目录（{data_dir}），拒绝建表。"
            "请检查是否有代码在 conftest 导入项目模块前就读取了 settings。"
        )
    return data_dir


def ensure_test_schema() -> None:
    """在临时数据根建好全部表（幂等，进程内只做一次）。

    顺序：ORM/bootstrap（组合根）→ 迁移树（ADR-036）。单库迁移失败只告警
    不中断——测试 bootstrap 不该因为某一个库的迁移问题让整个套件红。
    """
    global _INITIALIZED
    if _INITIALIZED:
        return

    data_dir = _assert_test_data_dir()

    # 1) 组合根 bootstrap：ORM 表 + dict/logs/break_even + beef（内部已容错）
    from backend.src.bootstrap.db_init import init_all_databases

    init_all_databases()

    # 2) 迁移树：ORM 覆盖不到的库（profit_analysis 的 drafts 等）
    _apply_migrations(Path(data_dir))

    _INITIALIZED = True


def _apply_migrations(data_dir: Path) -> None:
    """把迁移树里所有库的待应用迁移打到临时数据根（先建空库文件再 apply）。"""
    from backend.src.db.migrations import apply_db, db_key_to_path, discover, plan_db

    tree = discover()
    for db_key, migrations in sorted(tree.migrations.items()):
        if not migrations:
            continue
        db_path = db_key_to_path(db_key, data_dir)
        # runner 的契约：库不存在就不施迁移（也不自动建库）→ 这里补一个空文件。
        db_path.parent.mkdir(parents=True, exist_ok=True)
        if not db_path.exists():
            sqlite3.connect(str(db_path)).close()
        try:
            plan = plan_db(db_key, migrations, data_dir=data_dir)
            apply_db(plan, apply=True, applied_by="pytest:ensure_test_schema")
        except Exception as exc:  # noqa: BLE001 - 单库失败不拖垮整个测试引导
            print(f"[test-schema] 迁移 {db_key} 未应用（{type(exc).__name__}）：{exc}")
