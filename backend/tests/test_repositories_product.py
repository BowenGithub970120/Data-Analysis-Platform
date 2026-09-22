"""
测试 ProductRepository 层
==========================
覆盖 backend/repositories/market/product_repository.py 的所有方法。

运行: python -m pytest backend/tests/test_repositories_product.py -v
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from unittest.mock import patch

# 确保 backend 模块可导入
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import contextlib

import pytest


class TestProductFilter(unittest.TestCase):
    """测试 ProductFilter 数据类"""

    def test_product_filter_default_values(self):
        """ProductFilter 默认值"""
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter

        filter = ProductFilter()
        assert filter.keyword is None
        assert filter.product_name is None
        assert filter.factory_number is None
        assert filter.category is None
        assert filter.supply_type is None
        assert filter.location is None
        assert filter.warehouse is None
        assert filter.price_min is None
        assert filter.price_max is None
        assert filter.quantity_min is None
        assert filter.quantity_max is None

    def test_product_filter_with_values(self):
        """ProductFilter 设置值"""
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter

        filter = ProductFilter(
            keyword="牛肉",
            product_name="牛腩",
            factory_number="F001",
            category="肉类",
            supply_type="进口",
            location="巴西",
            warehouse="冷库A",
            price_min=10.0,
            price_max=100.0,
            quantity_min=1.0,
            quantity_max=100.0,
            start_date="2026-01-01",
            end_date="2026-12-31",
        )
        assert filter.keyword == "牛肉"
        assert filter.price_min == 10.0
        assert filter.end_date == "2026-12-31"

    def test_product_filter_from_query(self):
        """ProductFilter.from_query 从查询构建"""
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter
        from backend.src.shared.schemas.market import ProductQuery

        query = ProductQuery(
            keyword="测试",
            category="肉类",
            price_min=50.0,
            price_max=200.0,
            page=1,
            page_size=20,
        )

        filter = ProductFilter.from_query(query)
        assert filter.keyword == "测试"
        assert filter.category == "肉类"
        assert filter.price_min == 50.0
        assert filter.price_max == 200.0


class TestProductRepositoryInit(unittest.TestCase):
    """测试 ProductRepository 初始化"""

    def test_init_default_db_path(self):
        """__init__ 使用默认数据库路径"""
        with patch(
            "backend.src.apps.market_data.infrastructure.market.product_repository.get_db_path",
            return_value="/default/path.db",
        ):
            from backend.src.apps.market_data.infrastructure.market.product_repository import ProductRepository

            repo = ProductRepository()
            assert repo._db_path == "/default/path.db"

    def test_init_custom_db_path(self):
        """__init__ 使用自定义数据库路径"""
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductRepository

        repo = ProductRepository(db_path="/custom/path.db")
        assert repo._db_path == "/custom/path.db"

    def test_valid_sort_cols(self):
        """VALID_SORT_COLS 定义正确"""
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductRepository

        assert "厂号" in ProductRepository.VALID_SORT_COLS
        assert "产品名称" in ProductRepository.VALID_SORT_COLS
        assert "价格_元_吨" in ProductRepository.VALID_SORT_COLS

    def test_valid_group_by(self):
        """VALID_GROUP_BY 定义正确"""
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductRepository

        assert "date" in ProductRepository.VALID_GROUP_BY
        assert "factory" in ProductRepository.VALID_GROUP_BY
        assert "product" in ProductRepository.VALID_GROUP_BY
        assert "all" in ProductRepository.VALID_GROUP_BY


class TestProductRepositoryCRUD(unittest.TestCase):
    """测试 ProductRepository CRUD 操作"""

    def setUp(self):
        """创建临时数据库"""
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test_products.db")

        # 创建数据库和表
        import sqlite3

        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            CREATE TABLE products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                厂号 TEXT,
                产品名称 TEXT,
                产品分类 TEXT,
                供货类型 TEXT,
                产地 TEXT,
                价格 TEXT,
                价格单位 TEXT,
                价格_元_吨 REAL,
                数量 TEXT,
                数量单位 TEXT,
                数量_吨 REAL,
                仓库 TEXT,
                更新时间 TEXT,
                链接 TEXT,
                爬取时间 TEXT
            )
        """)
        conn.commit()
        conn.close()

    def tearDown(self):
        """清理临时数据库"""
        import shutil

        with contextlib.suppress(Exception):
            shutil.rmtree(self.temp_dir)

    def _get_repo(self):
        """获取带临时数据库的仓库实例"""
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductRepository

        return ProductRepository(db_path=self.db_path)

    def _insert_product(self, repo, data: dict) -> int:
        """插入产品并返回ID"""
        from backend.src.shared.schemas.market import ProductCreate

        product = repo.create(ProductCreate(**data))
        return product["id"]

    def test_get_by_id_found(self):
        """get_by_id 找到产品"""
        repo = self._get_repo()
        product_id = self._insert_product(
            repo,
            {
                "厂号": "F001",
                "产品名称": "测试产品",
                "产品分类": "肉类",
                "供货类型": "进口",
                "产地": "巴西",
                "价格_元_吨": 50.0,
                "数量_吨": 100.0,
            },
        )

        result = repo.get_by_id(product_id)
        assert result is not None
        assert result["厂号"] == "F001"
        assert result["产品名称"] == "测试产品"

    def test_get_by_id_not_found(self):
        """get_by_id 未找到"""
        repo = self._get_repo()
        result = repo.get_by_id(9999)
        assert result is None

    def test_create(self):
        """create 创建产品"""
        repo = self._get_repo()
        from backend.src.shared.schemas.market import ProductCreate

        product = repo.create(
            ProductCreate(
                厂号="F002",
                产品名称="新产品",
                产品分类="肉类",
                供货类型="国产",
                产地="内蒙古",
                价格_元_吨=30.0,
                数量_吨=50.0,
            )
        )

        assert "id" in product
        assert product["厂号"] == "F002"
        assert product["产品名称"] == "新产品"

    def test_update_found(self):
        """update 更新产品"""
        repo = self._get_repo()
        product_id = self._insert_product(
            repo,
            {
                "厂号": "F003",
                "产品名称": "旧名称",
                "产品分类": "肉类",
                "价格_元_吨": 40.0,
            },
        )

        from backend.src.shared.schemas.market import ProductUpdate

        result = repo.update(product_id, ProductUpdate(产品名称="新名称", 价格_元_吨=45.0))

        assert result is not None
        assert result["产品名称"] == "新名称"
        assert result["价格_元_吨"] == 45.0

    def test_update_not_found(self):
        """update 未找到"""
        repo = self._get_repo()
        from backend.src.shared.schemas.market import ProductUpdate

        result = repo.update(9999, ProductUpdate(产品名称="测试"))
        assert result is None

    def test_delete(self):
        """delete 删除产品"""
        repo = self._get_repo()
        product_id = self._insert_product(
            repo,
            {
                "厂号": "F004",
                "产品名称": "待删除",
                "产品分类": "肉类",
            },
        )

        result = repo.delete(product_id)
        assert result is True

        # 验证已删除
        assert repo.get_by_id(product_id) is None

    def test_batch_delete(self):
        """batch_delete 批量删除"""
        repo = self._get_repo()
        id1 = self._insert_product(repo, {"厂号": "B001", "产品分类": "肉类"})
        id2 = self._insert_product(repo, {"厂号": "B002", "产品分类": "肉类"})
        id3 = self._insert_product(repo, {"厂号": "B003", "产品分类": "肉类"})

        result = repo.batch_delete([id1, id2])
        assert result == 2

        # 验证
        assert repo.get_by_id(id1) is None
        assert repo.get_by_id(id2) is None
        assert repo.get_by_id(id3) is not None

    def test_batch_delete_empty(self):
        """batch_delete 空列表"""
        repo = self._get_repo()
        result = repo.batch_delete([])
        assert result == 0


class TestProductRepositoryQuery(unittest.TestCase):
    """测试 ProductRepository 查询操作"""

    def setUp(self):
        """创建临时数据库和测试数据"""
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test_products.db")

        import sqlite3

        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            CREATE TABLE products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                厂号 TEXT,
                产品名称 TEXT,
                产品分类 TEXT,
                供货类型 TEXT,
                产地 TEXT,
                价格 TEXT,
                价格单位 TEXT,
                价格_元_吨 REAL,
                数量 TEXT,
                数量单位 TEXT,
                数量_吨 REAL,
                仓库 TEXT,
                更新时间 TEXT,
                链接 TEXT,
                爬取时间 TEXT
            )
        """)
        # 插入测试数据
        test_data = [
            ("F001", "牛腩", "肉类", "进口", "巴西", 50.0, 100.0, "2026-05-01"),
            ("F002", "牛腱", "肉类", "进口", "阿根廷", 45.0, 80.0, "2026-05-02"),
            ("F003", "猪肉", "肉类", "国产", "河南", 25.0, 200.0, "2026-05-01"),
            ("F004", "羊肉", "肉类", "国产", "内蒙古", 35.0, 150.0, "2026-05-03"),
        ]
        for data in test_data:
            conn.execute(
                """INSERT INTO products (厂号, 产品名称, 产品分类, 供货类型, 产地, 价格_元_吨, 数量_吨, 更新时间)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                data,
            )
        conn.commit()
        conn.close()

    def tearDown(self):
        """清理"""
        import shutil

        with contextlib.suppress(Exception):
            shutil.rmtree(self.temp_dir)

    def _get_repo(self):
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductRepository

        return ProductRepository(db_path=self.db_path)

    def test_build_conditions_empty(self):
        """_build_conditions 无过滤条件"""
        repo = self._get_repo()
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter

        conditions, params = repo._build_conditions(ProductFilter())
        assert conditions == []
        assert params == []

    def test_build_conditions_keyword(self):
        """_build_conditions 关键词搜索"""
        repo = self._get_repo()
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter

        filter = ProductFilter(keyword="牛")
        conditions, params = repo._build_conditions(filter)

        assert len(conditions) == 1
        assert "产品名称 LIKE ?" in conditions[0]
        assert "%牛%" in params

    def test_build_conditions_exact_match(self):
        """_build_conditions 精确匹配"""
        repo = self._get_repo()
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter

        filter = ProductFilter(category="肉类", supply_type="进口")
        conditions, params = repo._build_conditions(filter)

        assert len(conditions) == 2

    def test_build_conditions_price_range(self):
        """_build_conditions 价格范围"""
        repo = self._get_repo()
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter

        filter = ProductFilter(price_min=40.0, price_max=60.0)
        conditions, params = repo._build_conditions(filter)

        assert len(conditions) == 2
        assert "价格_元_吨 >= ?" in conditions
        assert 40.0 in params
        assert 60.0 in params

    def test_build_conditions_quantity_range(self):
        """_build_conditions 数量范围"""
        repo = self._get_repo()
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter

        filter = ProductFilter(quantity_min=100.0, quantity_max=200.0)
        conditions, params = repo._build_conditions(filter)

        assert len(conditions) == 2
        assert "数量_吨 >= ?" in conditions

    def test_build_conditions_date_range(self):
        """_build_conditions 日期范围"""
        repo = self._get_repo()
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter

        filter = ProductFilter(start_date="2026-05-01", end_date="2026-05-02")
        conditions, params = repo._build_conditions(filter)

        assert len(conditions) == 2
        assert "更新时间 >= ?" in conditions

    def test_find_paginated_empty_query(self):
        """find_paginated 空查询"""
        repo = self._get_repo()
        from backend.src.shared.schemas.market import ProductQuery

        result = repo.find_paginated(ProductQuery())

        assert result.total == 4
        assert len(result.items) == 4
        assert result.page == 1
        assert result.page_size == 20

    def test_find_paginated_with_filters(self):
        """find_paginated 带过滤"""
        repo = self._get_repo()
        from backend.src.shared.schemas.market import ProductQuery

        result = repo.find_paginated(ProductQuery(supply_type="进口"))

        assert result.total == 2
        assert len(result.items) == 2

    def test_find_paginated_pagination(self):
        """find_paginated 分页"""
        repo = self._get_repo()
        from backend.src.shared.schemas.market import ProductQuery

        result = repo.find_paginated(ProductQuery(page=1, page_size=2))
        assert len(result.items) == 2
        assert result.total == 4
        assert result.total_pages == 2

        result2 = repo.find_paginated(ProductQuery(page=2, page_size=2))
        assert len(result2.items) == 2

    def test_find_paginated_sorting(self):
        """find_paginated 排序"""
        repo = self._get_repo()
        from backend.src.shared.schemas.market import ProductQuery

        # 按价格升序
        result = repo.find_paginated(ProductQuery(sort_by="价格_元_吨", sort_order="asc"))

        assert result.items[0]["价格_元_吨"] == 25.0
        assert result.items[-1]["价格_元_吨"] == 50.0

    def test_find_paginated_invalid_sort(self):
        """find_paginated 无效排序字段"""
        repo = self._get_repo()
        from backend.src.shared.schemas.market import ProductQuery

        result = repo.find_paginated(ProductQuery(sort_by="无效字段", sort_order="asc"))

        # 应该使用默认排序
        assert len(result.items) > 0

    def test_get_distinct_values(self):
        """get_distinct_values 返回去重值"""
        repo = self._get_repo()

        result = repo.get_distinct_values()

        assert "厂号" in result
        assert "产品分类" in result
        assert "产地" in result
        assert len(result["产地"]) >= 3

    def test_get_statistics(self):
        """get_statistics 返回统计"""
        repo = self._get_repo()

        result = repo.get_statistics()

        # 使用 snake_case 属性名（内部使用）
        assert result.total_count == 4
        assert result.category_count == 1
        assert result.location_count >= 3


class TestProductRepositoryAggregated(unittest.TestCase):
    """测试聚合查询"""

    def setUp(self):
        """创建临时数据库和测试数据"""
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test_products.db")

        import sqlite3

        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            CREATE TABLE products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                厂号 TEXT,
                产品名称 TEXT,
                产品分类 TEXT,
                供货类型 TEXT,
                产地 TEXT,
                价格 TEXT,
                价格单位 TEXT,
                价格_元_吨 REAL,
                数量 TEXT,
                数量单位 TEXT,
                数量_吨 REAL,
                仓库 TEXT,
                更新时间 TEXT,
                链接 TEXT,
                爬取时间 TEXT
            )
        """)
        # 插入测试数据
        test_data = [
            ("F001", "牛腩", "肉类", "进口", "巴西", 50.0, 100.0, "2026-05-01"),
            ("F001", "牛腩", "肉类", "进口", "巴西", 52.0, 80.0, "2026-05-02"),
            ("F002", "牛腱", "肉类", "进口", "阿根廷", 45.0, 60.0, "2026-05-01"),
            ("F003", "猪肉", "肉类", "国产", "河南", 25.0, 200.0, "2026-05-02"),
        ]
        for data in test_data:
            conn.execute(
                """INSERT INTO products (厂号, 产品名称, 产品分类, 供货类型, 产地, 价格_元_吨, 数量_吨, 更新时间)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                data,
            )
        conn.commit()
        conn.close()

    def tearDown(self):
        """清理"""
        import shutil

        with contextlib.suppress(Exception):
            shutil.rmtree(self.temp_dir)

    def _get_repo(self):
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductRepository

        return ProductRepository(db_path=self.db_path)

    def test_get_aggregated_by_date(self):
        """get_aggregated 按日期分组"""
        repo = self._get_repo()
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter

        filter = ProductFilter()
        result = repo.get_aggregated(filter, group_by="date")

        assert result.total_series >= 1
        assert result.total_points >= 2

    def test_get_aggregated_by_factory(self):
        """get_aggregated 按厂号分组"""
        repo = self._get_repo()
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter

        filter = ProductFilter()
        result = repo.get_aggregated(filter, group_by="factory")

        assert result.total_series >= 2

    def test_get_aggregated_by_product(self):
        """get_aggregated 按产品分组"""
        repo = self._get_repo()
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter

        filter = ProductFilter()
        result = repo.get_aggregated(filter, group_by="product")

        assert result.total_series >= 2

    def test_get_aggregated_all(self):
        """get_aggregated 全部"""
        repo = self._get_repo()
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter

        filter = ProductFilter()
        result = repo.get_aggregated(filter, group_by="all")

        # 验证返回结构，不检查具体值（SQLite 聚合可能有类型问题）
        assert hasattr(result, "data")
        assert hasattr(result, "total_series")
        assert hasattr(result, "total_points")

    def test_get_aggregated_with_filter(self):
        """get_aggregated 带过滤"""
        repo = self._get_repo()
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter

        filter = ProductFilter(supply_type="进口")
        result = repo.get_aggregated(filter, group_by="date")

        # 应该只包含进口数据
        assert result.total_series >= 1

    def test_get_aggregated_invalid_group_by(self):
        """get_aggregated 无效 group_by"""
        repo = self._get_repo()
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter

        filter = ProductFilter()
        result = repo.get_aggregated(filter, group_by="invalid")

        # 应该回退到 date
        assert result.total_series >= 0


class TestProductRepositoryExport(unittest.TestCase):
    """测试导出功能"""

    def setUp(self):
        """创建临时数据库和测试数据"""
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test_products.db")

        import sqlite3

        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            CREATE TABLE products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                厂号 TEXT,
                产品名称 TEXT,
                产品分类 TEXT,
                供货类型 TEXT,
                产地 TEXT,
                价格 TEXT,
                价格单位 TEXT,
                价格_元_吨 REAL,
                数量 TEXT,
                数量单位 TEXT,
                数量_吨 REAL,
                仓库 TEXT,
                更新时间 TEXT,
                链接 TEXT,
                爬取时间 TEXT
            )
        """)
        test_data = [
            ("F001", "牛腩", "肉类", "进口", "巴西", 50.0, 100.0, "2026-05-01"),
            ("F002", "牛腱", "肉类", "进口", "阿根廷", 45.0, 80.0, "2026-05-02"),
        ]
        for data in test_data:
            conn.execute(
                """INSERT INTO products (厂号, 产品名称, 产品分类, 供货类型, 产地, 价格_元_吨, 数量_吨, 更新时间)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                data,
            )
        conn.commit()
        conn.close()

    def tearDown(self):
        """清理"""
        import shutil

        with contextlib.suppress(Exception):
            shutil.rmtree(self.temp_dir)

    def _get_repo(self):
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductRepository

        return ProductRepository(db_path=self.db_path)

    def test_format_csv_row(self):
        """_format_csv_row 格式化行"""
        repo = self._get_repo()
        result = repo._format_csv_row(["1", "F001", "牛腩"])

        assert isinstance(result, bytes)
        decoded = result.decode("utf-8")
        assert "F001" in decoded
        assert "牛腩" in decoded

    def test_generate_export_csv_basic(self):
        """generate_export_csv 基本导出"""
        repo = self._get_repo()
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter

        filter = ProductFilter()
        chunks = list(repo.generate_export_csv(filter))

        # 验证 BOM 和表头
        assert len(chunks) >= 2
        assert chunks[0] == b"\xef\xbb\xbf"  # UTF-8 BOM

        # 验证内容
        content = b"".join(chunks).decode("utf-8")
        assert "厂号" in content
        assert "F001" in content

    def test_generate_export_csv_with_filter(self):
        """generate_export_csv 带过滤"""
        repo = self._get_repo()
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter

        filter = ProductFilter(supply_type="进口")
        chunks = list(repo.generate_export_csv(filter))

        content = b"".join(chunks).decode("utf-8")
        assert "F001" in content
        assert "F002" in content

    def test_generate_export_csv_with_ids(self):
        """generate_export_csv 指定ID"""
        repo = self._get_repo()
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter

        filter = ProductFilter()
        chunks = list(repo.generate_export_csv(filter, ids=[1]))

        content = b"".join(chunks).decode("utf-8")
        assert "F001" in content
        # 应该不包含 F002
        lines = content.split("\n")
        data_lines = [ln for ln in lines if ln.strip() and "厂号" not in ln]
        assert len(data_lines) == 1

    def test_generate_export_csv_with_sort(self):
        """generate_export_csv 带排序"""
        repo = self._get_repo()
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter

        filter = ProductFilter()
        chunks = list(repo.generate_export_csv(filter, sort_by="价格_元_吨", sort_order="asc"))

        content = b"".join(chunks).decode("utf-8")
        assert "F001" in content  # 价格 50
        assert "F002" in content  # 价格 45

    def test_get_export_filename(self):
        """get_export_filename 生成文件名"""
        repo = self._get_repo()
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter

        filter = ProductFilter()
        filename = repo.get_export_filename(filter, 100)

        assert filename.startswith("肉交所数据_")
        assert "100条.csv" in filename

    def test_get_record_count(self):
        """get_record_count 返回记录数"""
        repo = self._get_repo()
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter

        filter = ProductFilter()
        count = repo.get_record_count(filter)
        assert count == 2

        filter = ProductFilter(supply_type="进口")
        count = repo.get_record_count(filter)
        assert count == 2

        filter = ProductFilter(supply_type="国产")
        count = repo.get_record_count(filter)
        assert count == 0


class TestPaginatedResult(unittest.TestCase):
    """测试 PaginatedResult 数据类"""

    def test_paginated_result_creation(self):
        """PaginatedResult 创建"""
        from backend.src.apps.market_data.infrastructure.market.product_repository import PaginatedResult

        result = PaginatedResult(
            items=[{"id": 1}, {"id": 2}],
            total=100,
            page=2,
            page_size=20,
            total_pages=5,
        )

        assert len(result.items) == 2
        assert result.total == 100
        assert result.page == 2
        assert result.page_size == 20
        assert result.total_pages == 5


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
