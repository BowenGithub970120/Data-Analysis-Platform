"""
海运运价模块测试
================

覆盖：
  - 配置验证（DB_PATH_SHIPPING_FREIGHT）
  - 数据库注册验证（shipping_freight 在 _KNOWN_DATABASES）
  - 路由注册验证（router_registry 包含 shipping）
  - ORM 模型验证（表结构、字段类型）
  - 领域实体验证（dataclass 字段）
  - 命令/查询对象验证
  - API Schema 验证（ApiResponse）
  - 仓储接口验证
  - API 路由端点验证（7 个端点 + 路径）
  - 空数据库场景验证（无数据时不报错）
"""

import tempfile
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

# ═══════════════════════════════════════════════════════════════════════════════
# 配置验证
# ═══════════════════════════════════════════════════════════════════════════════


class TestShippingConfig:
    """验证 config.py 中 shipping 相关配置。"""

    def test_db_path_shipping_freight_exists(self):
        """DB_PATH_SHIPPING_FREIGHT 属性存在且返回正确的 Path。"""
        from backend.core.config import settings

        path = settings.DB_PATH_SHIPPING_FREIGHT
        assert isinstance(path, Path)
        assert path.name == "shipping_freight.db"
        assert path.parent.name == "data"

    def test_db_path_shipping_freight_is_absolute(self):
        """DB_PATH_SHIPPING_FREIGHT 是绝对路径。"""
        from backend.core.config import settings

        path = settings.DB_PATH_SHIPPING_FREIGHT
        assert path.is_absolute()


# ═══════════════════════════════════════════════════════════════════════════════
# 数据库注册验证
# ═══════════════════════════════════════════════════════════════════════════════


class TestShippingDbInit:
    """验证 db_init.py 中 shipping_freight 注册。"""

    def test_shipping_freight_in_known_databases(self):
        """_KNOWN_DATABASES 中包含 shipping_freight 条目。"""
        from backend.db.db_init import _KNOWN_DATABASES

        shipping_entry = None
        for name, attr_name, is_primary in _KNOWN_DATABASES:
            if name == "shipping_freight":
                shipping_entry = (name, attr_name, is_primary)
                break

        assert shipping_entry is not None, "shipping_freight 不在 _KNOWN_DATABASES 中"
        assert shipping_entry[1] == "DB_PATH_SHIPPING_FREIGHT"
        assert shipping_entry[2] is False  # 非主数据库


# ═══════════════════════════════════════════════════════════════════════════════
# 路由注册验证
# ═══════════════════════════════════════════════════════════════════════════════


class TestShippingRouterRegistry:
    """验证 router_registry.py 中 shipping 路由注册。"""

    def test_shipping_in_ddd_router_modules(self):
        """_DDD_ROUTER_MODULES 包含 shipping 路由。"""
        from backend.core.router_registry import _DDD_ROUTER_MODULES

        assert "backend.src.apps.shipping.api.router" in _DDD_ROUTER_MODULES

    def test_shipping_in_domain_from_path(self):
        """_DOMAIN_FROM_PATH 包含 shipping 域名映射。"""
        from backend.core.router_registry import _DOMAIN_FROM_PATH

        assert "shipping" in _DOMAIN_FROM_PATH
        assert _DOMAIN_FROM_PATH["shipping"] == "Shipping"

    def test_shipping_router_has_meta(self):
        """shipping router 模块包含 __router_meta__ 声明。"""
        from backend.src.apps.shipping.api.router import __router_meta__

        assert "router" in __router_meta__
        meta = __router_meta__["router"]
        assert meta["domain"] == "Shipping"
        assert meta["prefix"] == "/api/v1/shipping"


# ═══════════════════════════════════════════════════════════════════════════════
# ORM 模型验证
# ═══════════════════════════════════════════════════════════════════════════════


class TestShippingOrmModels:
    """验证 shipping ORM 模型的表结构和字段。"""

    def test_shipping_route_orm_tablename(self):
        """ShippingRouteORM 表名为 shipping_routes。"""
        from backend.db.models.shipping.shipping_route import ShippingRouteORM

        assert ShippingRouteORM.__tablename__ == "shipping_routes"

    def test_shipping_route_orm_columns(self):
        """ShippingRouteORM 包含所有必要字段。"""
        from backend.db.models.shipping.shipping_route import ShippingRouteORM

        columns = {c.name for c in ShippingRouteORM.__table__.columns}
        expected = {
            "id",
            "route_code",
            "route_name",
            "source",
            "origin_region",
            "origin_countries",
            "destination",
            "unit",
            "created_at",
            "updated_at",
        }
        assert expected.issubset(columns)

    def test_shipping_price_orm_tablename(self):
        """ShippingPriceORM 表名为 shipping_prices。"""
        from backend.db.models.shipping.shipping_price import ShippingPriceORM

        assert ShippingPriceORM.__tablename__ == "shipping_prices"

    def test_shipping_price_orm_columns(self):
        """ShippingPriceORM 包含所有必要字段。"""
        from backend.db.models.shipping.shipping_price import ShippingPriceORM

        columns = {c.name for c in ShippingPriceORM.__table__.columns}
        expected = {
            "id",
            "route_id",
            "price_date",
            "index_value",
            "prev_value",
            "change_pct",
            "created_at",
        }
        assert expected.issubset(columns)

    def test_shipping_crawl_log_orm_tablename(self):
        """ShippingCrawlLogORM 表名为 shipping_crawl_logs。"""
        from backend.db.models.shipping.shipping_crawl_log import ShippingCrawlLogORM

        assert ShippingCrawlLogORM.__tablename__ == "shipping_crawl_logs"

    def test_shipping_crawl_log_orm_columns(self):
        """ShippingCrawlLogORM 包含所有必要字段。"""
        from backend.db.models.shipping.shipping_crawl_log import ShippingCrawlLogORM

        columns = {c.name for c in ShippingCrawlLogORM.__table__.columns}
        expected = {
            "id",
            "source",
            "status",
            "records_count",
            "error_message",
            "crawled_at",
            "created_at",
        }
        assert expected.issubset(columns)


# ═══════════════════════════════════════════════════════════════════════════════
# 领域实体验证
# ═══════════════════════════════════════════════════════════════════════════════


class TestShippingDomainEntities:
    """验证领域实体的 dataclass 定义。"""

    def test_shipping_route_entity(self):
        """ShippingRoute 实体可正确实例化。"""
        from backend.src.apps.shipping.domain.entities import ShippingRoute

        route = ShippingRoute(
            route_code="CICFI-EUR",
            route_name="中国-欧洲",
            source="CICFI",
            origin_region="东亚",
            origin_countries='["中国"]',
            destination="欧洲",
            unit="USD/FEU",
        )
        assert route.route_code == "CICFI-EUR"
        assert route.id is None  # 新建实体无 ID

    def test_shipping_price_entity(self):
        """ShippingPrice 实体可正确实例化。"""
        from backend.src.apps.shipping.domain.entities import ShippingPrice

        price = ShippingPrice(
            route_id=1,
            price_date=date(2025, 1, 15),
            index_value=1234.56,
            prev_value=1200.00,
            change_pct=0.0288,
        )
        assert price.route_id == 1
        assert price.index_value == 1234.56
        assert price.change_pct == 0.0288

    def test_crawl_log_entity(self):
        """CrawlLog 实体可正确实例化。"""
        from backend.src.apps.shipping.domain.entities import CrawlLog

        log = CrawlLog(
            source="CICFI",
            status="SUCCESS",
            records_count=10,
            crawled_at=datetime.now(timezone.utc),
        )
        assert log.source == "CICFI"
        assert log.status == "SUCCESS"
        assert log.records_count == 10

    def test_crawl_log_defaults(self):
        """CrawlLog 实体使用正确的默认值。"""
        from backend.src.apps.shipping.domain.entities import CrawlLog

        log = CrawlLog(source="FBX", status="FAILED")
        assert log.records_count == 0
        assert log.error_message is None
        assert log.id is None


# ═══════════════════════════════════════════════════════════════════════════════
# 值对象验证
# ═══════════════════════════════════════════════════════════════════════════════


class TestShippingValueObjects:
    """验证值对象枚举。"""

    def test_data_source_enum_values(self):
        """DataSource 枚举包含所有 6 个数据源。"""
        from backend.src.apps.shipping.domain.value_objects import DataSource

        values = {m.value for m in DataSource}
        assert values == {"CICFI", "XSIC", "FBX", "WCI", "SEARATES", "BDI"}

    def test_crawl_status_enum_values(self):
        """CrawlStatus 枚举包含 3 个状态。"""
        from backend.src.apps.shipping.domain.value_objects import CrawlStatus

        values = {m.value for m in CrawlStatus}
        assert values == {"SUCCESS", "PARTIAL", "FAILED"}


# ═══════════════════════════════════════════════════════════════════════════════
# 命令/查询对象验证
# ═══════════════════════════════════════════════════════════════════════════════


class TestShippingCommands:
    """验证 CQRS 命令定义。"""

    def test_crawl_command(self):
        """CrawlCommand 默认 triggered_by 为 manual。"""
        from backend.src.apps.shipping.application.commands import CrawlCommand

        cmd = CrawlCommand(source="CICFI")
        assert cmd.source == "CICFI"
        assert cmd.triggered_by == "manual"

    def test_crawl_command_with_triggered_by(self):
        """CrawlCommand 可指定 triggered_by。"""
        from backend.src.apps.shipping.application.commands import CrawlCommand

        cmd = CrawlCommand(source="FBX", triggered_by="scheduler")
        assert cmd.triggered_by == "scheduler"


class TestShippingQueries:
    """验证 CQRS 查询定义。"""

    def test_get_routes_query_defaults(self):
        """GetRoutesQuery 默认 source 为 None。"""
        from backend.src.apps.shipping.application.queries import GetRoutesQuery

        q = GetRoutesQuery()
        assert q.source is None

    def test_get_prices_query(self):
        """GetPricesQuery 正确存储所有参数。"""
        from backend.src.apps.shipping.application.queries import GetPricesQuery

        q = GetPricesQuery(
            route_ids=[1, 2],
            date_start=date(2025, 1, 1),
            date_end=date(2025, 1, 31),
            source="CICFI",
        )
        assert q.route_ids == [1, 2]
        assert q.date_start == date(2025, 1, 1)
        assert q.date_end == date(2025, 1, 31)
        assert q.source == "CICFI"

    def test_get_ranking_query_defaults(self):
        """GetRankingQuery 默认 limit=10, sort=desc。"""
        from backend.src.apps.shipping.application.queries import GetRankingQuery

        q = GetRankingQuery()
        assert q.limit == 10
        assert q.sort == "desc"

    def test_get_crawl_logs_query_defaults(self):
        """GetCrawlLogsQuery 默认 limit=50。"""
        from backend.src.apps.shipping.application.queries import GetCrawlLogsQuery

        q = GetCrawlLogsQuery()
        assert q.limit == 50
        assert q.source is None

    def test_get_stats_query(self):
        """GetStatsQuery 可正确实例化（无参数）。"""
        from backend.src.apps.shipping.application.queries import GetStatsQuery

        q = GetStatsQuery()
        assert q is not None


# ═══════════════════════════════════════════════════════════════════════════════
# API Schema 验证
# ═══════════════════════════════════════════════════════════════════════════════


class TestShippingApiSchemas:
    """验证 API 层的 Pydantic Schema。"""

    def test_api_response_success(self):
        """ApiResponse success=True 时正确序列化。"""
        from backend.src.apps.shipping.api.schemas import ApiResponse

        resp = ApiResponse(success=True, data=[{"id": 1}])
        assert resp.success is True
        assert resp.data == [{"id": 1}]
        assert resp.error is None

    def test_api_response_error(self):
        """ApiResponse success=False 时包含 error 信息。"""
        from backend.src.apps.shipping.api.schemas import ApiResponse

        resp = ApiResponse(success=False, data=None, error="数据源无效")
        assert resp.success is False
        assert resp.data is None
        assert resp.error == "数据源无效"

    def test_api_response_defaults(self):
        """ApiResponse 默认 success=True, data=None。"""
        from backend.src.apps.shipping.api.schemas import ApiResponse

        resp = ApiResponse()
        assert resp.success is True
        assert resp.data is None
        assert resp.error is None


# ═══════════════════════════════════════════════════════════════════════════════
# 仓储接口验证
# ═══════════════════════════════════════════════════════════════════════════════


class TestShippingRepositoryInterface:
    """验证 ShippingRepository 接口契约。"""

    def test_repository_is_abstract(self):
        """ShippingRepository 是抽象基类，不能直接实例化。"""
        from backend.src.apps.shipping.domain.repositories import ShippingRepository

        with pytest.raises(TypeError):
            ShippingRepository()  # type: ignore[abstract]

    def test_repository_has_all_methods(self):
        """ShippingRepository 定义所有必需的抽象方法。"""
        from backend.src.apps.shipping.domain.repositories import ShippingRepository

        expected_methods = {
            "get_routes",
            "get_route_by_code",
            "get_prices",
            "get_latest_prices",
            "get_ranking",
            "upsert_prices",
            "save_crawl_log",
            "get_crawl_logs",
            "get_stats",
        }
        actual_methods = {
            name
            for name in dir(ShippingRepository)
            if not name.startswith("_") and callable(getattr(ShippingRepository, name, None))
        }
        assert expected_methods.issubset(actual_methods), f"缺少方法: {expected_methods - actual_methods}"


# ═══════════════════════════════════════════════════════════════════════════════
# API 路由端点验证
# ═══════════════════════════════════════════════════════════════════════════════


class TestShippingRouterEndpoints:
    """验证 shipping API 路由的端点定义。"""

    def test_router_has_seven_endpoints(self):
        """shipping router 定义了 7 个端点。"""
        from backend.src.apps.shipping.api.router import router

        routes = router.routes
        assert len(routes) >= 7, f"期望至少 7 个端点，实际 {len(routes)} 个"

    def test_router_endpoint_paths(self):
        """shipping router 包含所有预期的路径。"""
        from backend.src.apps.shipping.api.router import router

        paths = {route.path for route in router.routes}

        expected_paths = {
            "/api/v1/shipping/routes",
            "/api/v1/shipping/prices",
            "/api/v1/shipping/prices/latest",
            "/api/v1/shipping/prices/ranking",
            "/api/v1/shipping/crawl/{source}",
            "/api/v1/shipping/crawl/logs",
            "/api/v1/shipping/stats",
        }

        missing = expected_paths - paths
        assert not missing, f"缺少端点: {missing}"

    def test_router_has_prefix(self):
        """shipping router 设置了 prefix。"""
        from backend.src.apps.shipping.api.router import router

        assert router.prefix == "/api/v1/shipping"

    def test_router_has_tags(self):
        """shipping router 设置了 tags。"""
        from backend.src.apps.shipping.api.router import router

        assert "Shipping 海运运价" in router.tags

    def test_router_methods(self):
        """验证各端点的 HTTP 方法正确。"""
        from backend.src.apps.shipping.api.router import router

        path_methods: dict[str, set[str]] = {}
        for route in router.routes:
            path_methods[route.path] = set(route.methods or [])

        assert path_methods["/api/v1/shipping/routes"] == {"GET"}
        assert path_methods["/api/v1/shipping/prices"] == {"GET"}
        assert path_methods["/api/v1/shipping/prices/latest"] == {"GET"}
        assert path_methods["/api/v1/shipping/prices/ranking"] == {"GET"}
        assert path_methods["/api/v1/shipping/crawl/{source}"] == {"POST"}
        assert path_methods["/api/v1/shipping/crawl/logs"] == {"GET"}
        assert path_methods["/api/v1/shipping/stats"] == {"GET"}


# ═══════════════════════════════════════════════════════════════════════════════
# SQL 仓储实现验证（使用临时 SQLite 数据库）
# ═══════════════════════════════════════════════════════════════════════════════


class TestSqlShippingRepository:
    """验证 SqlShippingRepository 在真实 SQLite 上的行为。"""

    @pytest.fixture
    async def repo_with_db(self):
        """创建临时 SQLite 数据库并返回仓储实例。"""
        from sqlalchemy.ext.asyncio import (
            AsyncSession,
            async_sessionmaker,
            create_async_engine,
        )

        from backend.db.base import Base
        from backend.src.apps.shipping.infrastructure.repositories import SqlShippingRepository

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test_shipping.db"
            engine = create_async_engine(
                f"sqlite+aiosqlite:///{db_path}",
                echo=False,
                connect_args={"check_same_thread": False},
            )

            # 创建所有表
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

            factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

            async with factory() as session:
                repo = SqlShippingRepository(session)
                yield repo, session, db_path

            await engine.dispose()

    @pytest.mark.asyncio
    async def test_get_routes_empty_db(self, repo_with_db):
        """空数据库下 get_routes 返回空列表。"""
        repo, _session, _db_path = repo_with_db
        routes = await repo.get_routes()
        assert routes == []
        assert isinstance(routes, list)

    @pytest.mark.asyncio
    async def test_get_prices_empty_db(self, repo_with_db):
        """空数据库下 get_prices 返回空列表。"""
        repo, _session, _db_path = repo_with_db
        prices = await repo.get_prices()
        assert prices == []
        assert isinstance(prices, list)

    @pytest.mark.asyncio
    async def test_get_latest_prices_empty_db(self, repo_with_db):
        """空数据库下 get_latest_prices 返回空列表。"""
        repo, _session, _db_path = repo_with_db
        prices = await repo.get_latest_prices()
        assert prices == []
        assert isinstance(prices, list)

    @pytest.mark.asyncio
    async def test_get_ranking_empty_db(self, repo_with_db):
        """空数据库下 get_ranking 返回空列表。"""
        repo, _session, _db_path = repo_with_db
        ranking = await repo.get_ranking()
        assert ranking == []
        assert isinstance(ranking, list)

    @pytest.mark.asyncio
    async def test_get_crawl_logs_empty_db(self, repo_with_db):
        """空数据库下 get_crawl_logs 返回空列表。"""
        repo, _session, _db_path = repo_with_db
        logs = await repo.get_crawl_logs()
        assert logs == []
        assert isinstance(logs, list)

    @pytest.mark.asyncio
    async def test_get_stats_empty_db(self, repo_with_db):
        """空数据库下 get_stats 返回零值统计。"""
        repo, _session, _db_path = repo_with_db
        stats = await repo.get_stats()

        assert isinstance(stats, dict)
        assert stats["total_routes"] == 0
        assert stats["total_records"] == 0
        assert stats["latest_crawl"] is None
        assert stats["sources"] == []

    @pytest.mark.asyncio
    async def test_save_crawl_log(self, repo_with_db):
        """保存采集日志后 get_crawl_logs 可查到。"""
        from backend.src.apps.shipping.domain.entities import CrawlLog

        repo, session, _db_path = repo_with_db

        log = CrawlLog(
            source="CICFI",
            status="SUCCESS",
            records_count=5,
            crawled_at=datetime.now(timezone.utc),
        )
        saved = await repo.save_crawl_log(log)
        await session.commit()

        assert saved.id is not None
        assert saved.id > 0

        logs = await repo.get_crawl_logs()
        assert len(logs) == 1
        assert logs[0].source == "CICFI"
        assert logs[0].status == "SUCCESS"
        assert logs[0].records_count == 5

    @pytest.mark.asyncio
    async def test_upsert_prices_empty_list(self, repo_with_db):
        """upsert_prices 传入空列表返回 0。"""
        repo, _session, _db_path = repo_with_db
        count = await repo.upsert_prices([])
        assert count == 0

    @pytest.mark.asyncio
    async def test_upsert_prices_insert(self, repo_with_db):
        """upsert_prices 可插入新运价记录。"""
        from backend.src.apps.shipping.domain.entities import ShippingPrice

        repo, session, _db_path = repo_with_db

        # 先插入一条航线
        from backend.db.models.shipping.shipping_route import ShippingRouteORM

        route = ShippingRouteORM(
            route_code="TEST-001",
            route_name="测试航线",
            source="TEST",
            origin_region="亚洲",
            origin_countries='["中国"]',
            destination="欧洲",
            unit="USD/FEU",
        )
        session.add(route)
        await session.commit()

        price = ShippingPrice(
            route_id=route.id,
            price_date=date(2025, 6, 1),
            index_value=1000.0,
            prev_value=980.0,
            change_pct=0.0204,
        )
        count = await repo.upsert_prices([price])
        await session.commit()

        assert count == 1

        prices = await repo.get_prices()
        assert len(prices) == 1
        assert prices[0]["index_value"] == 1000.0
        assert prices[0]["route_code"] == "TEST-001"

    @pytest.mark.asyncio
    async def test_get_route_by_code_not_found(self, repo_with_db):
        """查询不存在的航线返回 None。"""
        repo, _session, _db_path = repo_with_db
        result = await repo.get_route_by_code("NONEXISTENT")
        assert result is None


# ═══════════════════════════════════════════════════════════════════════════════
# 采集器验证
# ═══════════════════════════════════════════════════════════════════════════════


class TestShippingCollectors:
    """验证采集器工厂函数。"""

    def test_get_collector_valid_sources(self):
        """get_collector 对有效数据源返回采集器实例。"""
        from unittest.mock import AsyncMock

        import pytest as _pytest

        from backend.src.apps.shipping.infrastructure.collectors import get_collector

        # CICFI 和 XSIC 应该有实现
        mock_repo = AsyncMock()

        # 测试 CICFI
        try:
            collector = get_collector("CICFI", mock_repo)
            assert collector is not None
        except ValueError:
            _pytest.fail("CICFI 采集器应该存在")

    def test_get_collector_invalid_source_raises(self):
        """get_collector 对无效数据源抛出 ValueError。"""
        from unittest.mock import AsyncMock

        from backend.src.apps.shipping.infrastructure.collectors import get_collector

        mock_repo = AsyncMock()
        with pytest.raises(ValueError, match="未实现"):
            get_collector("INVALID_SOURCE", mock_repo)


# ═══════════════════════════════════════════════════════════════════════════════
# 调度器验证
# ═══════════════════════════════════════════════════════════════════════════════


class TestShippingScheduler:
    """验证调度器配置。"""

    def test_schedule_config_has_three_sources(self):
        """调度配置包含 CICFI、XSIC、FBX 三个数据源。"""
        from backend.src.apps.shipping.infrastructure.scheduler import _SCHEDULE_CONFIG

        assert "CICFI" in _SCHEDULE_CONFIG
        assert "XSIC" in _SCHEDULE_CONFIG
        assert "FBX" in _SCHEDULE_CONFIG
        assert len(_SCHEDULE_CONFIG) == 3

    def test_schedule_config_job_ids(self):
        """调度配置的 job_id 以 shipping_crawl_ 为前缀。"""
        from backend.src.apps.shipping.infrastructure.scheduler import _SCHEDULE_CONFIG

        for source, config in _SCHEDULE_CONFIG.items():
            assert config["job_id"].startswith("shipping_crawl_"), f"{source} 的 job_id 格式不正确: {config['job_id']}"


# ═══════════════════════════════════════════════════════════════════════════════
# 多数据库引擎验证
# ═══════════════════════════════════════════════════════════════════════════════


class TestMultiDbEngine:
    """验证 async_engine.py 中多数据库支持。"""

    def test_get_async_db_shipping_freight_attr_name(self):
        """get_async_db("shipping_freight") 查找 DB_PATH_SHIPPING_FREIGHT 属性。"""
        from backend.core.config import settings

        # 验证属性存在
        path = getattr(settings, "DB_PATH_SHIPPING_FREIGHT", None)
        assert path is not None
        assert isinstance(path, Path)


# ═══════════════════════════════════════════════════════════════════════════════
# Handler 验证
# ═══════════════════════════════════════════════════════════════════════════════


class TestShippingHandlers:
    """验证 CQRS Handler 行为。"""

    @pytest.mark.asyncio
    async def test_route_query_handler_returns_list(self):
        """RouteQueryHandler.handle 返回列表。"""
        from unittest.mock import AsyncMock

        from backend.src.apps.shipping.application.handlers import RouteQueryHandler
        from backend.src.apps.shipping.application.queries import GetRoutesQuery
        from backend.src.apps.shipping.domain.entities import ShippingRoute

        mock_repo = AsyncMock()
        mock_repo.get_routes.return_value = [
            ShippingRoute(
                id=1,
                route_code="TEST-001",
                route_name="测试航线",
                source="TEST",
                origin_region="亚洲",
                origin_countries='["中国"]',
                destination="欧洲",
                unit="USD/FEU",
            )
        ]

        handler = RouteQueryHandler(mock_repo)
        result = await handler.handle(GetRoutesQuery())

        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]["route_code"] == "TEST-001"
        assert result[0]["route_name"] == "测试航线"

    @pytest.mark.asyncio
    async def test_price_query_handler_get_prices_empty(self):
        """PriceQueryHandler.handle_get_prices 空仓储返回空列表。"""
        from unittest.mock import AsyncMock

        from backend.src.apps.shipping.application.handlers import PriceQueryHandler
        from backend.src.apps.shipping.application.queries import GetPricesQuery

        mock_repo = AsyncMock()
        mock_repo.get_prices.return_value = []

        handler = PriceQueryHandler(mock_repo)
        result = await handler.handle_get_prices(GetPricesQuery())

        assert result == []

    @pytest.mark.asyncio
    async def test_price_query_handler_get_latest_empty(self):
        """PriceQueryHandler.handle_get_latest 空仓储返回空列表。"""
        from unittest.mock import AsyncMock

        from backend.src.apps.shipping.application.handlers import PriceQueryHandler
        from backend.src.apps.shipping.application.queries import GetLatestPricesQuery

        mock_repo = AsyncMock()
        mock_repo.get_latest_prices.return_value = []

        handler = PriceQueryHandler(mock_repo)
        result = await handler.handle_get_latest(GetLatestPricesQuery())

        assert result == []

    @pytest.mark.asyncio
    async def test_crawl_command_handler_invalid_source(self):
        """CrawlCommandHandler 对无效 source 返回 FAILED 状态。"""
        from unittest.mock import AsyncMock

        from backend.src.apps.shipping.application.commands import CrawlCommand
        from backend.src.apps.shipping.application.handlers import CrawlCommandHandler

        mock_repo = AsyncMock()
        handler = CrawlCommandHandler(mock_repo)
        result = await handler.handle(CrawlCommand(source="INVALID"))

        assert result["status"] == "FAILED"
        assert result["records_count"] == 0
        assert "未实现" in result.get("error_message", "")

    @pytest.mark.asyncio
    async def test_crawl_command_handler_saves_fail_log(self):
        """CrawlCommandHandler 失败时保存采集日志。"""
        from unittest.mock import AsyncMock

        from backend.src.apps.shipping.application.commands import CrawlCommand
        from backend.src.apps.shipping.application.handlers import CrawlCommandHandler

        mock_repo = AsyncMock()
        handler = CrawlCommandHandler(mock_repo)
        await handler.handle(CrawlCommand(source="WCI"))  # WCI 可能未实现

        # 确认 save_crawl_log 被调用
        mock_repo.save_crawl_log.assert_called_once()
        saved_log = mock_repo.save_crawl_log.call_args[0][0]
        assert saved_log.status == "FAILED"
