"""后端测试配置

在 pytest 加载任何模块之前设置正确的 Python 路径，并把数据目录重定向到临时区。
"""

import os
import sys
import tempfile
from pathlib import Path

# ── 数据目录重定向（必须在导入任何项目模块之前）───────────────────────────────
# 2026-10-11（治本）：此前 backend/src/shared/core/config.py 的三个库目录是
# 写死的模块级常量、无环境变量出口，测试进程与生产进程解析到**同一个** data/ 目录。
# 于是任何走 settings.DB_DIR / 默认引擎的代码都会把表建进生产库 ——
# 实测 ORM `Base.metadata.create_all` 会把 `test_items` 这样的测试模型建进
# `data/app/unified.db`（create_all 操作全局注册表，会连带建出所有已注册模型）。
# 该污染只在「全量 pytest」复现（单跑任一文件都不触发），极难定位到具体调用点。
#
# 这里在**导入任何项目模块之前**设 ART_DATA_DIR，使测试进程的所有库路径
# 指向临时目录 —— 测试从此**根本无法写生产库**，而不是事后清理。
# 详见下方 _guard_production_db：它是第二道防线（防止绕过 config 直连文件）。
if not os.environ.get("ART_DATA_DIR"):
    _test_data_root = Path(tempfile.mkdtemp(prefix="art_test_data_"))
    os.environ["ART_DATA_DIR"] = str(_test_data_root)

# ── 路径设置（必须在导入任何项目模块之前）────────────────────────────────────
# backend/tests/conftest.py → parent = backend/ → parent = 项目根目录
_project_root = Path(__file__).parent.parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

# ── src/ 路径（让 import apps.xxx 可解析）────────────────────────────
_src_path = _project_root / "src"
if str(_src_path) not in sys.path:
    sys.path.insert(0, str(_src_path))

# 验证 backend 模块可导入
try:
    import backend.src.db.engine  # noqa: F401
except ImportError as e:
    print(f"[conftest] Warning: Could not import backend module: {e}")

# ── pytest 配置 ──────────────────────────────────────────────────────────────
import os as _os  # noqa: E402

import pytest  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_auth_env():
    """确保所有测试使用一致的 auth 行为（skip auth = False）。

    根因：auth.py 的 _SKIP_AUTH_IN_DEV 在模块加载时求值一次。
    部分测试文件（如 test_routers_base_data.py）设置了 AUTH_SKIP_AUTH_IN_DEV=1，
    导致 auth 模块以 skip=True 状态加载。后续测试即使重设环境变量也无效。

    修复：每次测试前强制覆盖 auth 模块的 _SKIP_AUTH_IN_DEV 变量。
    """
    _os.environ["AUTH_SKIP_AUTH_IN_DEV"] = "0"
    _os.environ["APP_ENV"] = "testing"

    try:
        import backend.src.shared.core.auth as _auth_module

        # 强制覆盖模块级变量（不受后续环境变量修改影响）
        _auth_module._SKIP_AUTH_IN_DEV = False
    except ImportError:
        pass  # auth 模块未加载（测试运行前）

    yield

    # 清理：避免污染后续测试
    _os.environ.pop("AUTH_SKIP_AUTH_IN_DEV", None)


# ── 生产库写入守卫（2026-10-11）───────────────────────────────────────────────
#
# 背景：`data/app/unified.db::test_items` 曾多次"复活"。逐项排查结论：
#   - 该表 0 行、生产代码 0 引用，定义只出现在 backend/tests/test_async_db.py:258
#     的测试 ORM 模型里；
#   - 单跑 test_async_db.py / 单跑 data_integrity / 分批跑全部 test_*.py /
#     单跑 apps|integration|services 三个子目录 —— **均不复活**；
#   - 只有**全量** `pytest backend/tests/`（6800+ 用例同进程）才复现。
# 说明它不是某个文件的孤立副作用，而是跨文件的会话级污染：某些用例通过
# ORM `Base.metadata.create_all` 把**全部已注册模型**（含 test_async_db 定义的
# TestItem）建进了真实 unified.db。create_all 是全局注册表操作，谁先跑谁建全套，
# 与具体调用方的 tmp_path 无关 —— 所以"每个测试自己隔离"堵不住这个洞。
#
# 后果：污染 `data/app/unified.db`（生产真相源），并让数据政策门禁
# `test_no_sample_mock_test_tables` 在全量跑后变红。
#
# 本守卫在会话**开始前**与**结束后**各做一次「测试污染特征表」清理：
#   - 开始前清：兜住此前遗留的污染。实测这是第一版守卫的漏洞 ——
#     只比"本次新增"时，跑之前就存在的脏表不会被清理，守卫等于没生效；
#   - 结束后清：兜住本次全量跑新造成的污染。
# 两次都只 DROP 匹配 ^(sample|mock|test|tmp)[_0-9]? 的表，其余表一律不动，
# 避免误删生产表（误删生产表的后果远大于测试污染本身）。
@pytest.fixture(scope="session", autouse=True)
def _guard_production_db():
    """会话级：兜住 pytest 全量跑时对真实库的结构污染（前清 + 后清）。"""
    import re as _re
    import sqlite3

    db_path = _project_root / "data" / "app" / "unified.db"
    if not db_path.exists():
        yield
        return

    _pollution = _re.compile(r"^(sample|mock|test|tmp)[_0-9]?", _re.IGNORECASE)

    def _tables() -> set[str]:
        try:
            conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
            try:
                return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            finally:
                conn.close()
        except sqlite3.Error:
            return set()

    def _sweep(phase: str) -> None:
        """清理当前库中所有匹配测试污染特征的表。"""
        victims = sorted(t for t in _tables() if _pollution.match(t))
        if not victims:
            return
        try:
            conn = sqlite3.connect(str(db_path))
            try:
                for t in victims:
                    conn.execute(f'DROP TABLE IF EXISTS "{t}"')
                conn.commit()
            finally:
                conn.close()
        except sqlite3.Error as exc:  # pragma: no cover - 清理失败不应让测试红
            print(f"[conftest] 警告：{phase} 清理测试污染表失败：{exc}")
            return
        print(f"[conftest] 生产库守卫（{phase}）：已清理测试污染表 {victims}")

    # 会话前：清掉历史遗留
    _sweep("会话开始前")

    before = _tables()
    yield

    # 会话后：清掉本次新增
    _sweep("会话结束后")

    added = _tables() - before
    if added:
        print(
            f"[conftest] 生产库守卫：本次会话新增 {len(added)} 张表（非测试特征，已保留，"
            f"需人工确认是否为业务变更）：{sorted(added)}"
        )


@pytest.fixture
def test_client():
    """创建测试客户端"""
    from backend.src.apps.backtest.api.controllers import router

    app = FastAPI()
    app.include_router(router)

    client = TestClient(app)
    return client


@pytest.fixture
def mock_db():
    """Mock 数据库会话"""
    from unittest.mock import MagicMock

    return MagicMock()


@pytest.fixture
def sample_backtest():
    """创建示例回测对象"""
    from datetime import date, datetime

    from backend.src.apps.backtest.domain.entities import Backtest, BacktestStatus

    return Backtest(
        id=1,
        strategy_id=1,
        name="测试回测",
        start_date=date(2024, 1, 1),
        end_date=date(2024, 12, 31),
        initial_capital=1000000.0,
        commission=0.0003,
        status=BacktestStatus.PENDING,
        created_at=datetime.now(),
    )


class _MockRequest:
    """模拟 FastAPI Request 对象（用于 Depends 注入测试）"""

    def __init__(self):
        self.app = type("MockApp", (), {"state": type("MockAppState", (), {})()})()


@pytest.fixture
def mock_request():
    """模拟 FastAPI Request 对象（用于 Depends 注入测试）"""
    return _MockRequest()


@pytest.fixture
def tmp_db(tmp_path):
    """创建临时 SQLite 数据库并创建所需的表结构"""
    import sqlite3

    db_path = str(tmp_path / "test.db")

    # 从 engine.py 获取建表 SQL 并执行
    db = sqlite3.connect(db_path)
    cursor = db.cursor()

    # 创建策略表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS quant_strategy (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            user_id TEXT NOT NULL,
            strategy_type TEXT,
            params TEXT,
            code TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)

    # 创建告警规则表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS quant_alert_rules (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            name TEXT NOT NULL,
            rule_type TEXT NOT NULL,
            condition TEXT NOT NULL,
            is_active INTEGER DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)

    # 创建模拟交易账户表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS quant_paper_accounts (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            name TEXT NOT NULL,
            initial_capital REAL DEFAULT 0,
            current_capital REAL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)

    db.commit()
    db.close()

    return db_path


# ── 策略注册表测试辅助（2026-11-02）────────────────────────────────────────
#
# 统一策略注册表查询已下沉到 ``StrategyRepository.list_registry`` ——
# Service 不再在函数体内自开 SessionLocal 直连 ORM（那既越过了 DDD 分层
# 边界，也让单元测试只能靠 patch 全局函数拦截、隔离失效时直连生产库）。
#
# Service 层用例因此改为 mock 仓储接口。下面两个 fixture 提供：
#   · strategy_registry_row  —— 「ORM 行」替身，字段与 quant_strategies 表列对齐；
#   · strategy_registry_repo —— 仓储替身，其中**序列化走真实实现**
#     （序列化是 ORM → API 形状映射，用 mock 桩掉就等于没人验证数据形状）。


@pytest.fixture
def strategy_registry_row():
    """构造 ``quant_strategies`` 表的「ORM 行」替身。"""

    def _factory(strategy_id, name, **kwargs):
        from unittest.mock import MagicMock

        row = MagicMock()
        row.id = strategy_id
        row.name = name
        row.description = kwargs.get("description", "")
        row.category = kwargs.get("category", "")
        row.origin = kwargs.get("origin", "user")
        row.owner_scope = kwargs.get("owner_scope", "user")
        row.tags = kwargs.get("tags", "[]")
        return row

    return _factory


@pytest.fixture
def strategy_registry_repo():
    """构造仓储替身：查询被 mock，序列化绑定真实实现。"""
    from unittest.mock import MagicMock

    from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyRepository

    repo = MagicMock()
    repo.list_registry.return_value = []
    repo.serialize_registry.side_effect = StrategyRepository().serialize_registry
    return repo


# ── 认证测试 Fixture ──────────────────────────────────────────────────────────


@pytest.fixture
def auth_headers():
    """为需要认证的 API 测试提供模拟的 Bearer token 请求头。

    在测试环境中，Supabase JWT 验证不可用（无 JWKS 端点）。
    此 fixture 提供模拟 token，配合测试中的 dependency_overrides
    来绕过 get_current_user 依赖。
    """
    return {"Authorization": "Bearer test-mock-token-for-testing"}


@pytest.fixture
def auth_user_payload():
    """返回模拟的认证用户 payload，用于 dependency_overrides。"""
    return {
        "sub": "test-user-id",
        "email": "test@example.com",
        "role": "authenticated",
        "app_metadata": {},
    }
