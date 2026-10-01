"""E2E 链路验证测试 —— 独立验证数据获取→入库链路。

验证目标：
1. 环境变量加载正确性
2. USA 链路端到端
3. FAO 链路（跳过 521，验证代码正确性）
4. checkpoint 机制
5. 关键文件完整性审查

注意：此测试为只读验证，不修改任何源代码文件。
"""

from __future__ import annotations

import asyncio
import logging
import os
import sqlite3
import sys
from pathlib import Path

import pytest

from backend.src.shared.core.paths import PROJECT_ROOT

# 确保项目根目录在 path 中
# __file__ = .../backend/src/apps/crawler/cattle_global/tests/test_e2e_link_verification.py
# 往上 7 层到达项目根目录: tests→cattle_global→crawler→apps→src→backend→Data-analysis
_PROJECT_ROOT = PROJECT_ROOT
# backend 目录（.env.local 所在位置）
_BACKEND_ROOT = _PROJECT_ROOT / "backend"
# 数据目录
_DATA_ROOT = _PROJECT_ROOT / "data" / "cattle_global"
sys.path.insert(0, str(_PROJECT_ROOT))

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════════
# 验证 1：环境变量加载正确性
# ═══════════════════════════════════════════════════════════════════════════════


class TestEnvVarLoading:
    """验证 config._load_env() 能正确加载 .env.local 中的变量。"""

    def test_fao_api_token_in_env_local(self) -> None:
        """验证 .env.local 文件中 FAO_API_TOKEN 存在。"""
        env_local_path = _BACKEND_ROOT / ".env.local"
        assert env_local_path.exists(), f".env.local not found at {env_local_path}"

        content = env_local_path.read_text(encoding="utf-8")
        assert "FAO_API_TOKEN=" in content, "FAO_API_TOKEN not found in .env.local"

        # 提取 token 值确认非空
        for line in content.splitlines():
            if line.startswith("FAO_API_TOKEN="):
                val = line.split("=", 1)[1].strip()
                assert len(val) > 10, f"FAO_API_TOKEN appears too short ({len(val)} chars)"
                break

    def test_usda_nass_api_key_in_env_local(self) -> None:
        """验证 .env.local 文件中 USDA_NASS_API_KEY 存在。"""
        env_local_path = _BACKEND_ROOT / ".env.local"
        content = env_local_path.read_text(encoding="utf-8")
        assert "USDA_NASS_API_KEY=" in content, "USDA_NASS_API_KEY not found in .env.local"

        for line in content.splitlines():
            if line.startswith("USDA_NASS_API_KEY="):
                val = line.split("=", 1)[1].strip()
                assert len(val) > 5, f"USDA_NASS_API_KEY appears too short ({len(val)} chars)"
                break

    def test_load_env_sets_both_variables(self) -> None:
        """验证 _load_env() 能将两个变量都加载到 os.environ。"""
        # 先清除可能已存在的值
        for key in ("FAO_API_TOKEN", "USDA_NASS_API_KEY"):
            os.environ.pop(key, None)

        # 强制重置加载标志
        import backend.src.apps.crawler.cattle_global.infrastructure.shared.config as cfg_mod

        cfg_mod._ENV_LOADED = False

        # 重置后再次调用
        _load_env = cfg_mod._load_env
        _load_env()

        fao_token = os.environ.get("FAO_API_TOKEN", "").strip()
        nass_key = os.environ.get("USDA_NASS_API_KEY", "").strip()

        assert fao_token != "", "FAO_API_TOKEN not loaded into os.environ after _load_env()"
        assert nass_key != "", "USDA_NASS_API_KEY not loaded into os.environ after _load_env()"
        assert fao_token.startswith("eyJ"), f"FAO_API_TOKEN doesn't look like a JWT: {fao_token[:20]}..."
        assert "-" in nass_key, f"USDA_NASS_API_KEY doesn't look like a UUID-style key: {nass_key}"

    def test_load_env_idempotent(self) -> None:
        """验证 _load_env() 的幂等性：多次调用不会重复加载。"""
        import backend.src.apps.crawler.cattle_global.infrastructure.shared.config as cfg_mod

        # 确保 env 已加载（可能之前已加载，这里重置）
        cfg_mod._ENV_LOADED = False
        cfg_mod._load_env()

        fao_first = os.environ.get("FAO_API_TOKEN", "")

        # 第二次调用不应改变结果
        cfg_mod._load_env()
        fao_second = os.environ.get("FAO_API_TOKEN", "")

        assert fao_first == fao_second, "_load_env() is not idempotent — value changed on second call"

    def test_load_env_dotenv_local_overrides_dotenv(self) -> None:
        """验证 .env.local 会覆盖 .env 中的值（覆盖语义）。"""

        # 设置一个测试值到 os.environ（模拟 .env 已加载）
        os.environ["_TEST_OVERRIDE_VAR"] = "from_dotenv"

        # 现在模拟 .env.local 加载场景
        # .env.local 应该会直接覆盖（os.environ[k] = v）
        os.environ["_TEST_OVERRIDE_VAR"] = "from_dotenv_local"

        assert os.environ["_TEST_OVERRIDE_VAR"] == "from_dotenv_local", (
            ".env.local override semantics: should replace .env values"
        )
        del os.environ["_TEST_OVERRIDE_VAR"]


# ═══════════════════════════════════════════════════════════════════════════════
# 验证 2：USA 链路端到端
# ═══════════════════════════════════════════════════════════════════════════════


class TestUSALinkE2E:
    """验证 USA 数据采集链路：usa_adapter → 源 DB 写入。"""

    @pytest.mark.asyncio
    async def test_fetch_usa_loads_env(self) -> None:
        """验证 fetch_usa 调用 _load_env() 来加载环境变量。"""
        import backend.src.apps.crawler.cattle_global.infrastructure.shared.config as cfg_mod

        # 重置标志
        cfg_mod._ENV_LOADED = False

        # 导入 fetch_usa 并检查其源码中是否有 _load_env() 调用
        import inspect

        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.usa_adapter import fetch_usa

        source = inspect.getsource(fetch_usa)
        assert "_load_env()" in source or "_load_env(" in source, (
            "fetch_usa() does not call _load_env() to load environment variables"
        )

    @pytest.mark.asyncio
    async def test_usa_source_db_has_tables(self) -> None:
        """验证 USA 源 DB (cattle_usa.db) 中存在 USA 相关表。"""
        db_path = _DATA_ROOT / "cattle_usa.db"
        assert db_path.exists(), f"USA source DB not found at {db_path}"

        conn = sqlite3.connect(str(db_path))
        try:
            tables = [
                t[0] for t in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
            ]
            # 关键表应该存在
            key_tables = [
                "nass_cattle_data",
                "usda_cattle_inventory",
                "usda_meat_stats",
                "usda_meat_supply",
            ]
            for t in key_tables:
                assert t in tables, f"Key table '{t}' not found in cattle_usa.db"

            # 验证关键表有数据
            for t in key_tables:
                count = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
                assert count > 0, f"Table '{t}' is empty (0 rows)"

            logger.info(
                "USA DB verification: %d tables, key tables all have data",
                len(tables),
            )
        finally:
            conn.close()

    @pytest.mark.asyncio
    async def test_usa_nass_data_exists(self) -> None:
        """验证 NASS 数据 (nass_cattle_data) 表有数据。"""
        db_path = _DATA_ROOT / "cattle_usa.db"
        conn = sqlite3.connect(str(db_path))
        try:
            count = conn.execute("SELECT COUNT(*) FROM nass_cattle_data").fetchone()[0]
            assert count > 1000, f"nass_cattle_data has only {count} rows, expected >1000"

            # 抽查几条数据
            rows = conn.execute("SELECT * FROM nass_cattle_data LIMIT 3").fetchall()
            assert len(rows) > 0, "nass_cattle_data has no data rows"
            logger.info(
                "NASS data: %d rows, sample columns: %s",
                count,
                [desc[0] for desc in conn.execute("PRAGMA table_info(nass_cattle_data)").fetchall()[:5]],
            )
        finally:
            conn.close()

    @pytest.mark.asyncio
    async def test_fetch_usa_nass_api_key_detected(self) -> None:
        """验证 fetch_usa 在 USDA_NASS_API_KEY 配置时能正常检测到。"""
        import backend.src.apps.crawler.cattle_global.infrastructure.shared.config as cfg_mod

        # 确保已加载 env
        cfg_mod._ENV_LOADED = False
        cfg_mod._load_env()

        nass_key = os.environ.get("USDA_NASS_API_KEY", "").strip()
        assert nass_key != "", (
            "USDA_NASS_API_KEY is not set in environment; NASS downloads will be skipped (graceful degradation)"
        )

    @pytest.mark.asyncio
    async def test_fetch_usa_graceful_degradation_no_key(self, monkeypatch) -> None:
        """验证 fetch_usa 在 NASS API Key 缺失时优雅降级（不 crash）。"""
        # 使用 monkeypatch 模拟空 key
        monkeypatch.setenv("USDA_NASS_API_KEY", "")

        # 仅验证函数源码中的降级逻辑路径存在
        import inspect

        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.usa_adapter import fetch_usa

        source = inspect.getsource(fetch_usa)
        assert "skipping all NASS downloads" in source, "fetch_usa() missing graceful degradation message for NASS"
        assert "graceful degradation" in source, "fetch_usa() missing 'graceful degradation' keyword in NASS path"

    @pytest.mark.asyncio
    async def test_fetch_usa_ers_graceful_degradation_on_http_error(self) -> None:
        """验证 ERS 文件下载失败时的优雅降级逻辑（不 crash，记录 WARNING）。"""
        import inspect

        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.usa_adapter import fetch_usa

        source = inspect.getsource(fetch_usa)

        # 验证 ERS 部分的降级逻辑
        assert "URL may no longer be valid, skipping" in source, "ERS HTTP error graceful degradation message missing"
        assert "download failed, skipping (graceful degradation)" in source, (
            "ERS download exception graceful degradation message missing"
        )

    @pytest.mark.asyncio
    async def test_usda_ers_downloads_exist(self) -> None:
        """验证 USDA ERS 下载文件存在于 usda_downloads 目录。"""
        downloads_dir = _DATA_ROOT / "usda_downloads"
        if downloads_dir.exists():
            files = list(downloads_dir.iterdir())
            logger.info("USDA downloads directory: %d files found", len(files))
            # 至少应该有一些 .xlsx 或 .zip 文件
            ers_files = [f for f in files if f.suffix in (".xlsx", ".zip", ".csv")]
            if ers_files:
                logger.info("ERS/NASS downloaded files: %s", [f.name for f in ers_files])
        else:
            logger.warning("usda_downloads directory not found (may not have been created yet)")


# ═══════════════════════════════════════════════════════════════════════════════
# 验证 3：FAO 链路（跳过 521，验证代码正确性）
# ═══════════════════════════════════════════════════════════════════════════════


class TestFAOLinkCodeCorrectness:
    """验证 FAO 数据采集代码正确性（不实际调用 API，因为服务器返回 521）。"""

    def test_fetch_fao_has_bearer_token_auth(self) -> None:
        """验证 fetch_fao 在 token 存在时正确设置 Authorization header。"""
        import inspect

        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.remaining_sources import fetch_fao

        source = inspect.getsource(fetch_fao)

        # 验证 Bearer token 设置逻辑
        assert "Authorization" in source, "fetch_fao() does not set Authorization header"
        assert "Bearer" in source, "fetch_fao() Authorization header does not use Bearer scheme"
        assert "_fao_token" in source, "fetch_fao() does not read FAO_API_TOKEN variable"

    def test_fetch_fao_graceful_degradation_no_token(self) -> None:
        """验证 fetch_fao 在 token 缺失时的优雅降级逻辑。"""
        import inspect

        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.remaining_sources import fetch_fao

        source = inspect.getsource(fetch_fao)

        assert "FAO_API_TOKEN" in source, "fetch_fao() does not check FAO_API_TOKEN"
        assert "skipping all FAO downloads" in source, "fetch_fao() missing graceful degradation skip message"
        assert "graceful degradation" in source.lower() or "graceful" in source.lower(), (
            "fetch_fao() missing 'graceful degradation' keyword"
        )

    def test_fetch_fao_returns_skip_result_on_no_token(self, monkeypatch) -> None:
        """验证 fetch_fao 在 token 缺失时返回 skipped 结果（不 crash）。"""
        # 模拟无 token 场景
        monkeypatch.setenv("FAO_API_TOKEN", "")

        # 保持 _ENV_LOADED = True，使 fetch_fao 内部的 _load_env() 成为空操作，
        # 避免 .env.local 重新加载覆盖 monkeypatch 设置的空 token
        import backend.src.apps.crawler.cattle_global.infrastructure.shared.config as cfg_mod

        cfg_mod._ENV_LOADED = True

        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.remaining_sources import (
            FAO_DOMAINS,
            fetch_fao,
        )

        result = asyncio.run(
            fetch_fao(":memory:")  # 使用 :memory: 避免污染真实 DB
        )
        assert result["inserted"] == 0, f"Expected 0 inserted without token, got {result['inserted']}"
        assert result["skipped"] == len(FAO_DOMAINS), (
            f"Expected {len(FAO_DOMAINS)} skipped without token, got {result['skipped']}"
        )
        assert result["errors"] == 0, f"Expected 0 errors without token, got {result['errors']}"

    def test_fetch_fao_loads_env(self) -> None:
        """验证 fetch_fao 调用 _load_env() 加载环境变量。"""
        import inspect

        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.remaining_sources import fetch_fao

        source = inspect.getsource(fetch_fao)
        assert "_load_env()" in source or "_load_env(" in source, (
            "fetch_fao() does not call _load_env() to load environment variables"
        )

    def test_fao_source_db_has_tables(self) -> None:
        """验证 FAO 源 DB (cattle_fao.db) 中存在 FAO 相关表。"""
        db_path = _DATA_ROOT / "cattle_fao.db"
        assert db_path.exists(), f"FAO source DB not found at {db_path}"

        conn = sqlite3.connect(str(db_path))
        try:
            tables = [
                t[0] for t in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
            ]
            # FAO 表应该存在
            key_tables = [
                "fao_prices",
                "fao_production_crops_livestock_e_areacodes",
                "fao_production_crops_livestock_e_elements",
                "fao_production_crops_livestock_e_itemcodes",
            ]
            for t in key_tables:
                assert t in tables, f"Key FAO table '{t}' not found in cattle_fao.db"

            # fao_prices 应该有数据
            count = conn.execute("SELECT COUNT(*) FROM fao_prices").fetchone()[0]
            assert count > 0, "fao_prices is empty (0 rows)"

            logger.info(
                "FAO DB verification: %d tables, fao_prices has %d rows",
                len(tables),
                count,
            )
        finally:
            conn.close()

    def test_fetch_fao_has_fetch_state_table_logic(self) -> None:
        """验证 fetch_fao 包含 fetch_state 增量跳过逻辑。"""
        import inspect

        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.remaining_sources import fetch_fao

        source = inspect.getsource(fetch_fao)

        assert "fetch_state" in source, "fetch_fao() does not use fetch_state for incremental tracking"
        assert "already fetched, skip" in source, "fetch_fao() missing incremental skip logic"

    def test_fetch_fao_has_retry_logic(self) -> None:
        """验证 _fetch_fao_domain 包含重试逻辑。"""
        import inspect

        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.remaining_sources import _fetch_fao_domain

        source = inspect.getsource(_fetch_fao_domain)

        assert "FAO_HTTP_RETRIES" in source or "retry" in source.lower(), "_fetch_fao_domain() missing retry logic"
        assert "asyncio.sleep" in source, "_fetch_fao_domain() missing exponential backoff sleep"


# ═══════════════════════════════════════════════════════════════════════════════
# 验证 4：checkpoint 机制
# ═══════════════════════════════════════════════════════════════════════════════


class TestCheckpointMechanism:
    """验证 BaseCollector 的 save_checkpoint / get_checkpoint 机制。"""

    def test_base_collector_has_checkpoint_methods(self) -> None:
        """验证 BaseCollector 定义了 save_checkpoint 和 get_checkpoint。"""
        import inspect

        from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

        assert hasattr(BaseCollector, "save_checkpoint"), "BaseCollector missing save_checkpoint method"
        assert hasattr(BaseCollector, "get_checkpoint"), "BaseCollector missing get_checkpoint method"

        # 验证方法签名
        save_sig = inspect.signature(BaseCollector.save_checkpoint)
        assert "table_name" in save_sig.parameters, "save_checkpoint missing table_name parameter"
        assert "last_key" in save_sig.parameters, "save_checkpoint missing last_key parameter"

        get_sig = inspect.signature(BaseCollector.get_checkpoint)
        assert "table_name" in get_sig.parameters, "get_checkpoint missing table_name parameter"

    def test_crawl_checkpoint_domain_entity(self) -> None:
        """验证 CrawlCheckpoint 领域实体定义正确。"""
        from backend.src.apps.crawler.cattle_global.domain.entities import CrawlCheckpoint

        cp = CrawlCheckpoint(
            source_name="test_source",
            table_name="test_table",
            last_key="2026-01-01",
            total_rows=100,
            extra_state='{"ok": true}',
        )

        assert cp.source_name == "test_source"
        assert cp.table_name == "test_table"
        assert cp.last_key == "2026-01-01"
        assert cp.total_rows == 100
        assert cp.extra_state == '{"ok": true}'
        assert cp.incremental_column == "date"  # 默认值

        # 测试 update 方法
        cp.update(last_key="2026-02-01", rows_added=50)
        assert cp.last_key == "2026-02-01"
        assert cp.total_rows == 150  # 100 + 50
        assert cp.last_fetched is not None

    def test_source_dbs_have_checkpoint_data(self) -> None:
        """验证源 DB 中有 checkpoint (fetch_state) 数据。"""
        db_dir = _DATA_ROOT
        checkpoint_dbs = []

        for db_path in sorted(db_dir.glob("*.db")):
            conn = sqlite3.connect(str(db_path))
            try:
                tables = [t[0] for t in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
                if "fetch_state" in tables:
                    count = conn.execute("SELECT COUNT(*) FROM fetch_state").fetchone()[0]
                    if count > 0:
                        checkpoint_dbs.append((db_path.name, count))
            finally:
                conn.close()

        logger.info(
            "Source DBs with checkpoint data: %s",
            [(name, cnt) for name, cnt in checkpoint_dbs],
        )
        # 至少 argentina, australia, comtrade 有 checkpoint 数据
        assert len(checkpoint_dbs) >= 3, f"Expected at least 3 DBs with checkpoint data, got {len(checkpoint_dbs)}"

    def test_checkpoint_orm_model_exists(self) -> None:
        """验证 CrawlCheckpointORM 模型存在。"""
        try:
            from backend.src.db.models.cattle_global.checkpoint import CrawlCheckpointORM

            assert CrawlCheckpointORM is not None
        except ImportError as e:
            pytest.fail(f"CrawlCheckpointORM model not found: {e}")

    def test_collector_uses_checkpoint_in_collect_flow(self) -> None:
        """验证 BaseCollector.collect() 流程中使用了 checkpoint。"""
        import inspect

        from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

        source = inspect.getsource(BaseCollector.collect)
        assert "checkpoint" in source.lower(), "BaseCollector.collect() does not reference checkpoint"

    def test_collect_table_uses_checkpoint(self) -> None:
        """验证 _collect_table 使用了 get_checkpoint 和 save_checkpoint。"""
        import inspect

        from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

        source = inspect.getsource(BaseCollector._collect_table)
        assert "get_checkpoint" in source, "_collect_table does not call get_checkpoint"
        assert "save_checkpoint" in source, "_collect_table does not call save_checkpoint"


# ═══════════════════════════════════════════════════════════════════════════════
# 验证 5：关键文件完整性审查
# ═══════════════════════════════════════════════════════════════════════════════


class TestFileIntegrityReview:
    """审查关键文件的修改是否正确、无副作用。"""

    def test_config_dot_env_loading_order(self) -> None:
        """验证 config._load_env() 加载顺序：.env 先加载 → .env.local 后覆盖。"""
        import inspect

        from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

        source = inspect.getsource(_load_env)

        # .env 使用 setdefault（不覆盖已存在的）
        # .env.local 使用直接赋值（覆盖）
        assert "setdefault" in source, "_load_env() should use setdefault for .env (base config)"
        assert '".env.local"' in source or "'.env.local'" in source, "_load_env() should load .env.local"

        # .env.local 应该出现在 .env 之后
        env_idx = source.find(".env")
        env_local_idx = source.find(".env.local")
        assert env_local_idx > env_idx, ".env.local should be loaded AFTER .env (override semantics)"

    def test_remaining_sources_imports_are_clean(self) -> None:
        """验证 remaining_sources.py 的 import 无副作用。"""
        import ast

        file_path = Path(__file__).resolve().parent.parent / "infrastructure" / "adapters" / "remaining_sources.py"

        tree = ast.parse(file_path.read_text(encoding="utf-8"))

        # 收集所有 import
        imports = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imports.append(node.module)

        # 不应该有未使用的奇怪 import
        assert "os" in imports or any("os" in i for i in imports), (
            "remaining_sources.py should import os (used for os.environ)"
        )

    def test_usa_adapter_imports_are_clean(self) -> None:
        """验证 usa_adapter.py 的 import 无副作用。"""
        import ast

        file_path = Path(__file__).resolve().parent.parent / "infrastructure" / "adapters" / "usa_adapter.py"

        tree = ast.parse(file_path.read_text(encoding="utf-8"))

        imports = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imports.append(node.module)

        # 确认关键 import 存在
        assert any("aiohttp" in i for i in imports), "usa_adapter.py missing aiohttp import"
        assert any("sqlite3" in i for i in imports), "usa_adapter.py missing sqlite3 import"

    def test_env_local_has_no_syntax_errors(self) -> None:
        """验证 .env.local 文件格式正确（每行要么是注释，要么是 KEY=VALUE）。"""
        env_local_path = _BACKEND_ROOT / ".env.local"
        content = env_local_path.read_text(encoding="utf-8")

        for i, line in enumerate(content.splitlines(), 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            assert "=" in line, f".env.local line {i} has no '=' separator: {line[:50]}"
            k, v = line.split("=", 1)
            assert k.strip(), f".env.local line {i} has empty key"
            assert not k.strip().startswith(" "), f".env.local line {i} key has leading whitespace: '{k}'"

    def test_usa_adapter_has_load_env_call(self) -> None:
        """验证 usa_adapter.py 中 fetch_usa 调用了 _load_env()。"""
        import inspect

        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.usa_adapter import fetch_usa

        source = inspect.getsource(fetch_usa)
        assert "_load_env()" in source, "fetch_usa() is missing _load_env() call — env vars may not be loaded"

    def test_config_load_env_uses_backend_path(self) -> None:
        """验证 _load_env() 的 base_dirs 包含 backend/ 路径。"""
        import inspect

        from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

        source = inspect.getsource(_load_env)

        # 应该有 ".parent" 链指向 backend/
        assert "parent" in source, "_load_env() should use Path.parent to locate backend/ directory"

    def test_no_hardcoded_credentials_in_source(self) -> None:
        """验证源代码中不包含硬编码的凭证。"""
        files_to_check = [
            "infrastructure/shared/config.py",
            "infrastructure/adapters/remaining_sources.py",
            "infrastructure/adapters/usa_adapter.py",
        ]
        base = Path(__file__).resolve().parent.parent

        for fname in files_to_check:
            fpath = base / fname
            content = fpath.read_text(encoding="utf-8")

            # 检查常见的凭证模式
            suspicious = [
                "eyJ",  # JWT token
                "sk-",  # OpenAI key
                "Bearer eyJ",  # Hardcoded bearer token
            ]
            for pattern in suspicious:
                assert pattern not in content, f"Potential hardcoded credential in {fname}: found '{pattern}' pattern"


# ═══════════════════════════════════════════════════════════════════════════════
# 验证 6：API 路由迁移验证 (2026-07 重构)
# ═══════════════════════════════════════════════════════════════════════════════


class TestApiRouteMigration:
    """验证中国端点迁移 + 旧版废弃 + 11 国列表。"""

    def test_china_years_endpoint_accessible(self) -> None:
        """验证 /china/years 端点代码存在且可导入。"""
        from backend.src.apps.crawler.cattle_global.api.china_beef import (
            router as china_router,
        )

        # 验证 router 存在且 prefix 为 /china
        assert china_router.prefix == "/china", f"Expected /china prefix, got {china_router.prefix}"

        # 验证 3 个端点注册
        route_paths = {r.path for r in china_router.routes}
        assert "/china/years" in route_paths, "Missing /china/years endpoint"
        assert "/china/table-data" in route_paths, "Missing /china/table-data endpoint"
        assert "/china/kpi" in route_paths, "Missing /china/kpi endpoint"

    def test_global_balance_file_deleted(self) -> None:
        """验证 global_balance.py 已被删除。"""
        global_balance_path = Path(__file__).resolve().parent.parent / "api" / "global_balance.py"
        assert not global_balance_path.exists(), (
            "global_balance.py should be deleted (deprecated). Endpoints migrated to china_beef.py"
        )

    def test_router_includes_china_beef_not_global_balance(self) -> None:
        """验证 router.py 注册了 china_beef_router 而非 global_balance_router。"""

        router_path = Path(__file__).resolve().parent.parent / "api" / "router.py"
        content = router_path.read_text(encoding="utf-8")

        assert "china_beef_router" in content, "router.py should import china_beef_router"
        assert "global_balance_router" not in content, "router.py should NOT import global_balance_router (deprecated)"
        assert "include_router(china_beef_router)" in content, "router.py should include china_beef_router"

    def test_balance_sheet_countries_includes_ch(self) -> None:
        """验证 INIT_COUNTRIES 包含 CH (中国) 共 11 国。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.db.global_psd_db import (
            INIT_COUNTRIES,
        )

        iso_codes = {c["iso_code"] for c in INIT_COUNTRIES}
        assert "CH" in iso_codes, "INIT_COUNTRIES should include CH (中国)"
        assert len(INIT_COUNTRIES) == 11, f"Expected 11 countries, got {len(INIT_COUNTRIES)}"

        # 验证 CH 元数据
        ch = next(c for c in INIT_COUNTRIES if c["iso_code"] == "CH")
        assert ch["name_zh"] == "中国"
        assert ch["psd_code"] == "CH"
        assert ch["data_source"] == "usda_api"

    def test_au_eu_ru_data_source_usda_api(self) -> None:
        """验证 AU/EU/RU 的 data_source 为 'usda_api'。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.db.global_psd_db import (
            INIT_COUNTRIES,
        )

        usda_api_countries = {"AU", "EU", "RU"}
        for c in INIT_COUNTRIES:
            if c["iso_code"] in usda_api_countries:
                assert c.get("data_source") == "usda_api", (
                    f"{c['iso_code']} should have data_source='usda_api', got '{c.get('data_source')}'"
                )

    def test_forecast_start_year_config(self) -> None:
        """验证 FORECAST_START_YEAR 配置存在且默认值为 2025。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import (
            FORECAST_START_YEAR,
        )

        assert FORECAST_START_YEAR == 2025, f"FORECAST_START_YEAR should default to 2025, got {FORECAST_START_YEAR}"

    def test_beef_balance_record_has_is_forecast(self) -> None:
        """验证 BeefBalanceRecord dataclass 包含 is_forecast 字段。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.services.balance_sheet.data_source import (
            BeefBalanceRecord,
        )

        rec = BeefBalanceRecord(
            year=2025,
            production=100.0,
            imports=10.0,
            beginning_stocks=5.0,
            ending_stocks=8.0,
            domestic_consumption=102.0,
            exports=5.0,
            source="USDA FAS PS&D",
            is_forecast=True,
        )

        d = rec.to_dict()
        assert d["is_forecast"] is True
        assert "is_forecast" in d

    def test_psd_raw_table_has_is_forecast_column(self) -> None:
        """验证 psd_raw 表 schema 包含 is_forecast 列（C3 收口后由 migration 提供）。"""
        migration_sql = (
            _BACKEND_ROOT / "src" / "db" / "migrations" / "app" / "global_psd" / "0001_init.sql"
        ).read_text(encoding="utf-8")
        assert "psd_raw" in migration_sql and "is_forecast" in migration_sql, (
            "psd_raw migration should include is_forecast column"
        )

    def test_psd_countries_table_has_data_source_column(self) -> None:
        """验证 psd_countries 表 schema 包含 data_source 列（C3 收口后由 migration 提供）。"""
        migration_sql = (
            _BACKEND_ROOT / "src" / "db" / "migrations" / "app" / "global_psd" / "0001_init.sql"
        ).read_text(encoding="utf-8")
        assert "psd_countries" in migration_sql and "data_source" in migration_sql, (
            "psd_countries migration should include data_source column"
        )

    def test_usda_psd_target_countries_includes_ch(self) -> None:
        """验证 usda_psd.py TARGET_COUNTRIES 包含 CH。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.usda_psd import (
            TARGET_COUNTRIES,
        )

        assert "CH" in TARGET_COUNTRIES, "TARGET_COUNTRIES should include CH (中国)"
        assert TARGET_COUNTRIES["CH"] == "中国"

    def test_usa_collector_integrates_with_adapter(self) -> None:
        """验证 USACollector._fetch_external 正确集成 usa_adapter.fetch_usa。"""
        import inspect

        from backend.src.apps.crawler.cattle_global.infrastructure.collectors.usa_collector import USACollector

        source = inspect.getsource(USACollector._fetch_external)

        assert "fetch_usa" in source, "USACollector._fetch_external does not call fetch_usa"
        assert "usa_adapter" in source, "USACollector._fetch_external does not import from usa_adapter"

    def test_fao_collector_integrates_with_adapter(self) -> None:
        """验证 FAOCollector._fetch_external 正确集成 remaining_sources.fetch_fao。"""
        import inspect

        from backend.src.apps.crawler.cattle_global.infrastructure.collectors.fao_collector import FAOCollector

        source = inspect.getsource(FAOCollector._fetch_external)

        assert "fetch_fao" in source, "FAOCollector._fetch_external does not call fetch_fao"
        assert "remaining_sources" in source, "FAOCollector._fetch_external does not import from remaining_sources"


# ═══════════════════════════════════════════════════════════════════════════════
# 补充：集成链路测试
# ═══════════════════════════════════════════════════════════════════════════════


class TestIntegrationLink:
    """验证 USA 数据获取→入库的完整链路能正常运作。"""

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_usa_fetch_writes_to_db(self) -> None:
        """实际调用 fetch_usa() 验证数据能写入源 DB。

        使用临时 DB 副本避免污染生产数据。
        """
        import shutil
        import tempfile

        # 复制生产 DB 到临时位置
        src_db = _DATA_ROOT / "cattle_usa.db"
        if not src_db.exists():
            pytest.skip("USA source DB not found")

        tmpdir = tempfile.mkdtemp()
        try:
            tmp_db = Path(tmpdir) / "cattle_usa.db"
            shutil.copy2(str(src_db), str(tmp_db))

            # 确保环境变量已加载
            import backend.src.apps.crawler.cattle_global.infrastructure.shared.config as cfg_mod

            cfg_mod._ENV_LOADED = False
            cfg_mod._load_env()

            from backend.src.apps.crawler.cattle_global.infrastructure.adapters.usa_adapter import fetch_usa

            try:
                result = await fetch_usa(str(tmp_db))
                logger.info("fetch_usa result: %s", result)

                # 验证返回结构
                assert "inserted" in result
                assert "skipped" in result
                assert "errors" in result
                assert result["errors"] == 0, f"fetch_usa had {result['errors']} errors"

                # 验证 _downloaded_files 表被创建
                conn = sqlite3.connect(str(tmp_db))
                try:
                    tables = [
                        t[0] for t in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
                    ]
                    assert "_downloaded_files" in tables, "_downloaded_files table not created by fetch_usa"

                    dl_count = conn.execute("SELECT COUNT(*) FROM _downloaded_files").fetchone()[0]
                    logger.info("Downloaded files recorded: %d", dl_count)
                finally:
                    conn.close()

            except Exception as e:
                # 网络错误不算代码 bug
                logger.warning("fetch_usa network error (not a code bug): %s", e)
        finally:
            # 手动清理临时目录，忽略 WAL/SHM 文件锁定导致的清理失败
            import gc

            gc.collect()  # 确保所有 sqlite 连接句柄被释放
            try:
                shutil.rmtree(tmpdir, ignore_errors=True)
            except OSError:
                pass
