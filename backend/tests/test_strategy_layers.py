"""
Strategy 业务域分层架构测试
========================

测试 Model、Repository、Service 层的功能。
"""

from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest

from backend.src.apps.strategies.infrastructure.strategy_repository import (
    StrategyVersionRepository,
    _normalize_asset_class,
)
from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService
from backend.src.shared.schemas.strategy import (
    StrategyCreateRequest,
    StrategyUpdateRequest,
    VersionSaveRequest,
)


class TestStrategyModels:
    """Model 层测试"""

    def test_strategy_create_request(self):
        """测试 StrategyCreateRequest 验证"""
        request = StrategyCreateRequest(
            name="测试策略",
            description="策略描述",
            code="print('hello')",
            params={"period": 20},
            asset_class="stock",
            tags=["trend"],
        )
        assert request.name == "测试策略"
        assert request.asset_class == "stock"

    def test_strategy_create_request_defaults(self):
        """测试默认值"""
        request = StrategyCreateRequest(name="策略")
        assert request.description == ""
        assert request.code == ""
        assert request.params == {}
        assert request.asset_class == "stock"
        assert request.tags == []

    def test_strategy_update_request_partial(self):
        """测试部分更新"""
        request = StrategyUpdateRequest(name="新名称")
        assert request.name == "新名称"
        assert request.description is None
        assert request.code is None

    def test_version_save_request(self):
        """测试 VersionSaveRequest"""
        request = VersionSaveRequest(
            version_name="v2",
            code="print('v2')",
            params={"period": 30},
            summary="更新说明",
            set_as_default=True,
        )
        assert request.version_name == "v2"
        assert request.set_as_default is True


class TestStrategyRepository:
    """Repository 层测试"""

    def test_normalize_asset_class_future(self):
        """测试 future -> futures 转换"""
        assert _normalize_asset_class("future") == "futures"

    def test_normalize_asset_class_option(self):
        """测试 option -> options 转换"""
        assert _normalize_asset_class("option") == "options"

    def test_normalize_asset_class_stock(self):
        """测试 stock 保持不变"""
        assert _normalize_asset_class("stock") == "stock"
        assert _normalize_asset_class(None) == "stock"

    def test_normalize_asset_class_already_futures(self):
        """测试已经是 futures 的保持不变"""
        assert _normalize_asset_class("futures") == "futures"


class TestStrategyService:
    """Service 层测试"""

    def test_get_strategy_registry(self):
        """测试获取策略注册表"""
        strategy_repo = MagicMock()
        version_repo = MagicMock()
        service = StrategyService(strategy_repo, version_repo)

        with patch("backend.src.apps.backtrader_engine.strategies.get_strategy_list") as mock_list:  # noqa: SIM117
            with patch(
                "backend.src.apps.backtrader_engine.strategies.library_loader.get_library_strategy_list"
            ) as mock_lib:
                mock_list.return_value = [{"id": "s1", "name": "策略1", "category": "trend"}]
                mock_lib.return_value = [{"id": "s2", "name": "策略2"}]

                result = service.get_strategy_registry()

                assert result["ok"] is True
                assert result["total"] == 2
                assert result["sources"]["builtin"] == 1
                assert result["sources"]["library"] == 1

    def test_get_strategy_registry_filter_category(self):
        """测试按类别筛选"""
        strategy_repo = MagicMock()
        version_repo = MagicMock()
        service = StrategyService(strategy_repo, version_repo)

        with patch("backend.src.apps.backtrader_engine.strategies.get_strategy_list") as mock_list:  # noqa: SIM117
            with patch(
                "backend.src.apps.backtrader_engine.strategies.library_loader.get_library_strategy_list"
            ) as mock_lib:
                mock_list.return_value = [
                    {"id": "s1", "name": "策略1", "category": "trend"},
                    {"id": "s2", "name": "策略2", "category": "mean_reversion"},
                ]
                mock_lib.return_value = []

                result = service.get_strategy_registry(category="trend")

                assert result["total"] == 1
                assert result["data"][0]["id"] == "s1"

    def test_get_strategy_registry_filter_keyword(self):
        """测试关键词搜索"""
        strategy_repo = MagicMock()
        version_repo = MagicMock()
        service = StrategyService(strategy_repo, version_repo)

        with patch("backend.src.apps.backtrader_engine.strategies.get_strategy_list") as mock_list:  # noqa: SIM117
            with patch(
                "backend.src.apps.backtrader_engine.strategies.library_loader.get_library_strategy_list"
            ) as mock_lib:
                mock_list.return_value = [
                    {"id": "s1", "name": "移动平均策略", "description": "基于MA"},
                    {"id": "s2", "name": "布林带策略", "description": "基于BB"},
                ]
                mock_lib.return_value = []

                result = service.get_strategy_registry(keyword="移动")

                assert result["total"] == 1
                assert result["data"][0]["name"] == "移动平均策略"

    def test_get_bridge_library_strategies(self):
        """测试获取桥接策略库"""
        strategy_repo = MagicMock()
        version_repo = MagicMock()
        service = StrategyService(strategy_repo, version_repo)

        with patch(
            "backend.src.apps.system.infrastructure.quant_bridge.template_loader.list_migration_strategies"
        ) as mock_bridge:
            mock_bridge.return_value = [{"id": "bridge1", "name": "桥接策略"}]

            result = service.get_bridge_library_strategies()

            assert "data" in result
            assert len(result["data"]) == 1


class TestVersionCompare:
    """版本比较测试"""

    def test_compare_versions_code_diff(self):
        """测试代码差异比较"""
        version_repo = StrategyVersionRepository()

        # 创建两个版本对象
        v1 = MagicMock()
        v1.id = str(uuid4())[:8]
        v1.version_name = "v1"
        v1.code = "print('hello')"
        v1.params = "{}"

        v2 = MagicMock()
        v2.id = str(uuid4())[:8]
        v2.version_name = "v2"
        v2.code = "print('hello world')"
        v2.params = '{"period": 20}'

        result = version_repo.compare_versions(v1, v2)

        assert "comparison_id" in result
        assert "code_diff" in result
        assert "params_diff" in result
        assert "changed_lines" in result


class TestStrategyServiceCRUD:
    """Strategy CRUD 操作测试"""

    def test_list_strategies_empty(self):
        """测试空列表"""
        strategy_repo = MagicMock()
        version_repo = MagicMock()
        strategy_repo.list_strategies.return_value = ([], 0)
        service = StrategyService(strategy_repo, version_repo)

        with patch("backend.src.apps.strategies.infrastructure.strategy_service.SessionLocal") as mock_session:
            mock_db = MagicMock()
            mock_session.return_value.__enter__.return_value = mock_db

            result = service.list_strategies("user123")

            assert result["data"] == []
            assert result["total"] == 0

    def test_get_strategy_not_found(self):
        """测试获取不存在的策略"""
        strategy_repo = MagicMock()
        version_repo = MagicMock()
        strategy_repo.get_by_id.return_value = None
        service = StrategyService(strategy_repo, version_repo)

        with patch("backend.src.apps.strategies.infrastructure.strategy_service.SessionLocal") as mock_session:
            mock_db = MagicMock()
            mock_session.return_value.__enter__.return_value = mock_db

            with pytest.raises(Exception) as exc_info:
                service.get_strategy("nonexistent", "user123")

            assert "404" in str(exc_info.value)
