"""
Tests for ProductService
"""

from unittest.mock import MagicMock, patch

import pytest


class TestProductServiceResultClasses:
    """Test ProductService result dataclasses"""

    def test_create_product_result_success(self):
        """Test CreateProductResult success case"""
        from backend.src.apps.market_data.infrastructure.market.product_service import CreateProductResult

        result = CreateProductResult(success=True, product_id=123, data={"id": 123, "name": "Test"})

        assert result.success is True
        assert result.product_id == 123
        assert result.data["name"] == "Test"
        assert result.error is None

    def test_create_product_result_failure(self):
        """Test CreateProductResult failure case"""
        from backend.src.apps.market_data.infrastructure.market.product_service import CreateProductResult

        result = CreateProductResult(success=False, product_id=None, error="Creation failed")

        assert result.success is False
        assert result.product_id is None
        assert result.error == "Creation failed"

    def test_update_product_result_not_found(self):
        """Test UpdateProductResult not found case"""
        from backend.src.apps.market_data.infrastructure.market.product_service import UpdateProductResult

        result = UpdateProductResult(success=False, product_id=123, not_found=True)

        assert result.success is False
        assert result.not_found is True

    def test_delete_product_result(self):
        """Test DeleteProductResult"""
        from backend.src.apps.market_data.infrastructure.market.product_service import DeleteProductResult

        result = DeleteProductResult(success=True, product_id=123)

        assert result.success is True
        assert result.product_id == 123


class TestProductServiceWithMockedRepository:
    """Test ProductService with mocked repository"""

    @pytest.fixture
    def mock_repository(self):
        """Create a mock repository"""
        return MagicMock()

    def test_create_product_success(self, mock_repository):
        """Test create_product success"""
        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService
        from backend.src.shared.schemas.market import ProductCreate

        mock_repository.create.return_value = {"id": 123, "name": "Test Product"}
        service = ProductService(repository=mock_repository)

        result = service.create_product(ProductCreate(product_name="Test Product"))

        assert result.success is True
        assert result.product_id == 123

    def test_create_product_error(self, mock_repository):
        """Test create_product handles error"""
        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService
        from backend.src.shared.schemas.market import ProductCreate

        mock_repository.create.side_effect = Exception("DB error")
        service = ProductService(repository=mock_repository)

        result = service.create_product(ProductCreate(product_name="Test"))

        assert result.success is False
        assert result.error is not None

    def test_get_product_found(self, mock_repository):
        """Test get_product returns product"""
        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService

        mock_repository.get_by_id.return_value = {"id": 123, "name": "Test"}
        service = ProductService(repository=mock_repository)

        result = service.get_product(123)

        assert result == {"id": 123, "name": "Test"}

    def test_get_product_not_found(self, mock_repository):
        """Test get_product returns None when not found"""
        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService

        mock_repository.get_by_id.return_value = None
        service = ProductService(repository=mock_repository)

        result = service.get_product(999)

        assert result is None

    def test_update_product_success(self, mock_repository):
        """Test update_product success"""
        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService
        from backend.src.shared.schemas.market import ProductUpdate

        mock_repository.update.return_value = {"id": 123, "name": "Updated"}
        service = ProductService(repository=mock_repository)

        result = service.update_product(123, ProductUpdate(name="Updated"))

        assert result.success is True
        assert result.not_found is False

    def test_update_product_not_found(self, mock_repository):
        """Test update_product handles not found"""
        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService
        from backend.src.shared.schemas.market import ProductUpdate

        mock_repository.update.return_value = None
        service = ProductService(repository=mock_repository)

        result = service.update_product(999, ProductUpdate(name="Updated"))

        assert result.success is False
        assert result.not_found is True

    def test_update_product_error(self, mock_repository):
        """Test update_product handles error"""
        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService
        from backend.src.shared.schemas.market import ProductUpdate

        mock_repository.update.side_effect = Exception("Update failed")
        service = ProductService(repository=mock_repository)

        result = service.update_product(123, ProductUpdate(name="Updated"))

        assert result.success is False
        assert "Update failed" in result.error

    def test_delete_product_success(self, mock_repository):
        """Test delete_product success"""
        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService

        mock_repository.get_by_id.return_value = {"id": 123}
        mock_repository.delete.return_value = True
        service = ProductService(repository=mock_repository)

        result = service.delete_product(123)

        assert result.success is True

    def test_delete_product_not_found(self, mock_repository):
        """Test delete_product handles not found"""
        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService

        mock_repository.get_by_id.return_value = None
        service = ProductService(repository=mock_repository)

        result = service.delete_product(999)

        assert result.success is False
        assert "产品不存在" in result.error

    def test_delete_product_error(self, mock_repository):
        """Test delete_product handles error"""
        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService

        mock_repository.get_by_id.return_value = {"id": 123}
        mock_repository.delete.side_effect = Exception("Delete failed")
        service = ProductService(repository=mock_repository)

        result = service.delete_product(123)

        assert result.success is False

    def test_batch_delete_products_success(self, mock_repository):
        """Test batch_delete_products success"""
        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService

        mock_repository.batch_delete.return_value = 3
        service = ProductService(repository=mock_repository)

        result = service.batch_delete_products([1, 2, 3])

        assert result["success"] is True
        assert result["deleted_count"] == 3

    def test_batch_delete_products_error(self, mock_repository):
        """Test batch_delete_products handles error"""
        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService

        mock_repository.batch_delete.side_effect = Exception("Batch delete failed")
        service = ProductService(repository=mock_repository)

        result = service.batch_delete_products([1, 2, 3])

        assert result["success"] is False
        assert result["deleted_count"] == 0

    def test_list_products_success(self, mock_repository):
        """Test list_products success"""

        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService
        from backend.src.shared.schemas.market import ProductQuery

        mock_result = MagicMock()
        mock_result.items = [{"id": 1}, {"id": 2}]
        mock_result.total = 10
        mock_result.page = 1
        mock_result.page_size = 20
        mock_result.total_pages = 1
        mock_repository.find_paginated.return_value = mock_result

        service = ProductService(repository=mock_repository)

        result = service.list_products(ProductQuery())

        assert result["success"] is True
        assert len(result["data"]) == 2
        assert result["total"] == 10

    def test_list_products_error(self, mock_repository):
        """Test list_products handles error"""
        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService
        from backend.src.shared.schemas.market import ProductQuery

        mock_repository.find_paginated.side_effect = Exception("Query failed")
        service = ProductService(repository=mock_repository)

        result = service.list_products(ProductQuery())

        assert result["success"] is False
        assert result["data"] == []

    def test_get_distinct_options_success(self, mock_repository):
        """Test get_distinct_options success"""
        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService

        mock_repository.get_distinct_values.return_value = {"categories": ["A", "B"], "factories": ["Factory1"]}
        service = ProductService(repository=mock_repository)

        result = service.get_distinct_options()

        assert result["success"] is True
        assert "categories" in result["data"]

    def test_get_distinct_options_error(self, mock_repository):
        """Test get_distinct_options handles error"""
        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService

        mock_repository.get_distinct_values.side_effect = Exception("Query failed")
        service = ProductService(repository=mock_repository)

        result = service.get_distinct_options()

        assert result["success"] is False

    def test_get_statistics_success(self, mock_repository):
        """Test get_statistics success"""
        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService

        mock_stats = MagicMock()
        mock_stats.model_dump.return_value = {"total": 100, "active": 80}
        mock_repository.get_statistics.return_value = mock_stats

        service = ProductService(repository=mock_repository)

        result = service.get_statistics()

        assert result["success"] is True

    def test_get_statistics_error(self, mock_repository):
        """Test get_statistics handles error"""
        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService

        mock_repository.get_statistics.side_effect = Exception("Stats failed")
        service = ProductService(repository=mock_repository)

        result = service.get_statistics()

        assert result["success"] is False

    def test_get_aggregated_data_success(self, mock_repository):
        """Test get_aggregated_data success"""
        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService
        from backend.src.shared.schemas.market import ProductQuery

        mock_result = MagicMock()
        mock_result.data = [{"date": "2024-01", "value": 100}]
        mock_result.total_series = 1
        mock_result.total_points = 30
        mock_result.filters_applied = {}
        mock_repository.get_aggregated.return_value = mock_result

        service = ProductService(repository=mock_repository)

        result = service.get_aggregated_data(ProductQuery(), group_by="date")

        assert result["success"] is True
        assert result["total_series"] == 1

    def test_get_aggregated_data_error(self, mock_repository):
        """Test get_aggregated_data handles error"""
        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService
        from backend.src.shared.schemas.market import ProductQuery

        mock_repository.get_aggregated.side_effect = Exception("Aggregation failed")
        service = ProductService(repository=mock_repository)

        result = service.get_aggregated_data(ProductQuery())

        assert result["success"] is False

    def test_export_products(self, mock_repository):
        """Test export_products returns generator"""
        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService
        from backend.src.shared.schemas.market import ProductQuery

        mock_repository.get_record_count.return_value = 100
        mock_repository.get_export_filename.return_value = "export.csv"
        mock_repository.generate_export_csv.return_value = iter([b"header\n", b"data\n"])

        service = ProductService(repository=mock_repository)

        generator, filename, count = service.export_products(ProductQuery())

        assert filename == "export.csv"
        assert count == 100


class TestProductServiceInit:
    """Test ProductService initialization"""

    def test_init_with_repository(self):
        """Test init with provided repository"""
        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService

        mock_repo = MagicMock()
        service = ProductService(repository=mock_repo)

        assert service._repository == mock_repo

    def test_init_without_repository_creates_default(self):
        """Test init without repository creates default"""
        from backend.src.apps.market_data.infrastructure.market.product_service import ProductService

        with patch("backend.src.apps.market_data.infrastructure.market.product_service.ProductRepository") as mock_cls:
            mock_cls.return_value = MagicMock()
            _service = ProductService()

            mock_cls.assert_called_once()
