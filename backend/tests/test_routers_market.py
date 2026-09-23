"""
routers/market 测试文件
========================
测试 market 目录下需要覆盖的 routers:
- market_insight_router.py
- beeftochina_data_router.py
"""

from io import BytesIO
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

# ── 测试夹具 ──────────────────────────────────────────────────────────────────


@pytest.fixture
def mock_user():
    return {"sub": "test-user-123", "email": "test@example.com", "role": "user"}


# ── market_insight_router 测试 ───────────────────────────────────────────────


class TestMarketInsightRouter:
    """测试 market_insight_router 端点 - 使用 mock service"""

    @pytest.fixture
    def mi_app(self, mock_user):
        from backend.src.apps.market_insight.api.routers.market_insight_router import get_market_insight_service
        from backend.src.apps.market_insight.api.routers.market_insight_router import router as mi_router
        from backend.src.shared.core.auth import get_current_user

        mock_service = MagicMock()
        mock_service.sync_excel_to_sqlite.return_value = {
            "sheets": ["Sheet1"],
            "rows_imported": 100,
        }
        mock_service.analyze_excel_structure.return_value = {
            "sheet_name": "Sheet1",
            "row_count": 100,
            "header_row_index": 0,
            "columns": ["Date", "Price", "Volume"],
            "segments": [],
        }
        mock_service.get_source_config.return_value = {"excel_path": "/tmp/test.xlsx"}
        mock_service.get_source_config_public.return_value = {"last_synced_at": "2024-01-01T10:00:00"}
        mock_service.get_history_table.return_value = {
            "data": [{"date": "2024-01-01", "import_value": 1000, "export_value": 800}],
            "total": 1,
            "page": 1,
            "page_size": 20,
        }
        mock_service.save_forecast_version.return_value = {
            "id": "version-1",
            "version": {"forecast": "data"},
        }
        mock_service.delete_forecast_version.return_value = {"message": "Deleted"}
        mock_service.get_runtime_config.return_value = {
            "horizon": 1,
            "model_mode": "auto",
        }
        mock_service.set_runtime_config.return_value = {"message": "Saved"}
        mock_service.calculate.return_value = {
            "forecast": [{"month": "2024-02", "value": 1000}],
            "metrics": {"mape": 0.05},
        }
        mock_service.get_available_indicators.return_value = {"indicators": ["pca", "famd", "correlation"]}
        mock_service.calculate_factor_analysis.return_value = {
            "method": "pca",
            "components": [{"pc1": 0.5, "pc2": 0.3}],
        }
        mock_service.diagnose_factor_data.return_value = {
            "variables": ["var1", "var2"],
            "missing_rate": 0.02,
            "valid_rows": 98,
        }

        async def mock_get_service():
            return mock_service

        app = FastAPI()
        app.include_router(mi_router)
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_market_insight_service] = mock_get_service
        return TestClient(app)

    def test_upload_source_invalid_format(self, mi_app):
        """测试上传不支持的文件格式"""
        file_content = b"not an excel file"
        response = mi_app.post(
            "/api/v1/market-insight/upload-source",
            files={"file": ("test.txt", BytesIO(file_content), "text/plain")},
        )
        assert response.status_code == 400
        assert "仅支持上传 Excel 文件" in response.json()["detail"]

    def test_get_source_config(self, mi_app):
        """测试获取数据源配置"""
        response = mi_app.get("/api/v1/market-insight/source-config")
        assert response.status_code == 200
        assert "data" in response.json()

    def test_get_runtime_config(self, mi_app):
        """测试获取运行配置"""
        response = mi_app.get("/api/v1/market-insight/runtime-config")
        assert response.status_code == 200

    def test_get_report(self, mi_app):
        """测试获取行情报告"""
        response = mi_app.get("/api/v1/market-insight/report")
        assert response.status_code == 200

    def test_get_factor_indicators(self, mi_app):
        """测试获取因子指标列表"""
        response = mi_app.get("/api/v1/market-insight/factor-indicators")
        assert response.status_code == 200

    def test_get_factor_analysis_pca(self, mi_app):
        """测试 PCA 因子分析"""
        response = mi_app.get("/api/v1/market-insight/factor-analysis?method=pca&variables=import_value,export_value")
        assert response.status_code == 200

    def test_get_factor_analysis_famd(self, mi_app):
        """测试 FAMD 因子分析"""
        response = mi_app.get("/api/v1/market-insight/factor-analysis?method=famd&variables=import_value")
        assert response.status_code == 200

    def test_get_factor_data_quality(self, mi_app):
        """测试数据质量诊断"""
        response = mi_app.get("/api/v1/market-insight/factor-data-quality?variables=import_value,export_value")
        assert response.status_code == 200


# ── beeftochina_data_router 测试 ───────────────────────────────────────────────────
# NOTE: TestBeefoDataRouter 已移除（引用已删除的 backend.routers.market.beeftochina_data_router）
# 完整备份见 _backup/tests/test_routers_market.py


class _RemovedTestBeefoDataRouter:
    """测试 beeftochina_data_router 端点"""

    SAMPLE_PRODUCTS = [
        {
            "id": 1,
            "供货类型": "进口",
            "产地": "澳洲",
            "部位": "牛腩",
            "价格": 45.5,
            "货币类型": "RMB",
            "等级": "一级",
            "厂号": "A001",
            "饲养方式": "谷饲",
        },
        {
            "id": 2,
            "供货类型": "国产",
            "产地": "内蒙",
            "部位": "牛腱",
            "价格": 38.0,
            "货币类型": "RMB",
            "等级": "特级",
            "厂号": "B002",
            "饲养方式": "草饲",
        },
    ]

    @pytest.fixture
    def beefo_app(self, mock_user):
        from backend.routers.market.beeftochina_data_router import router as beefo_router
        from backend.src.shared.core.auth import get_current_user

        app = FastAPI()
        app.include_router(beefo_router, prefix="/api/v1/beeftochina-data")

        async def fake_user():
            return mock_user

        app.dependency_overrides[get_current_user] = fake_user
        return TestClient(app)

    def _mock_services(self, paginated=True):
        products = self.SAMPLE_PRODUCTS
        patches = []

        def _query_products(**kwargs):
            filtered = products
            page_size = kwargs.get("page_size", 20)
            page = kwargs.get("page", 1)
            keyword = kwargs.get("keyword")
            supply_type = kwargs.get("supply_type")
            location = kwargs.get("location")
            part = kwargs.get("part")
            grade = kwargs.get("grade")
            factory_number = kwargs.get("factory_number")
            feeding_method = kwargs.get("feeding_method")
            price_min = kwargs.get("price_min")
            price_max = kwargs.get("price_max")
            sort_by = kwargs.get("sort_by")

            if keyword:
                filtered = [p for p in filtered if keyword in str(p.values())]
            if supply_type:
                filtered = [p for p in filtered if p.get("供货类型") == supply_type]
            if location:
                filtered = [p for p in filtered if p.get("产地") == location]
            if part:
                filtered = [p for p in filtered if p.get("部位") == part]
            if grade:
                filtered = [p for p in filtered if p.get("等级") == grade]
            if factory_number:
                filtered = [p for p in filtered if p.get("厂号") == factory_number]
            if feeding_method:
                filtered = [p for p in filtered if p.get("饲养方式") == feeding_method]
            if price_min is not None:
                filtered = [p for p in filtered if p.get("价格", 0) >= price_min]
            if price_max is not None:
                filtered = [p for p in filtered if p.get("价格", 0) <= price_max]

            total = len(filtered)
            if sort_by:
                filtered = sorted(filtered, key=lambda p: p.get(sort_by, 0), reverse=kwargs.get("sort_order") == "desc")

            if paginated:
                start = (page - 1) * page_size
                filtered = filtered[start : start + page_size]

            return {
                "data": filtered,
                "total": total,
                "page": page,
                "page_size": page_size,
                "totalPages": max(1, (total + page_size - 1) // page_size) if page_size else 1,
            }

        p = patch("backend.routers.market.beeftochina_data_router.query_products", side_effect=_query_products)
        p.start()
        patches.append(p)

        def _get_product(product_id):
            for prod in products:
                if prod["id"] == product_id:
                    return prod
            from fastapi import HTTPException

            raise HTTPException(status_code=404, detail="产品不存在")

        p = patch("backend.routers.market.beeftochina_data_router.get_product", side_effect=_get_product)
        p.start()
        patches.append(p)

        def _create_product(data):
            new_id = max(p["id"] for p in products) + 1
            new_product = {"id": new_id, **data}
            if "部位" in data:
                new_product["部位"] = data["部位"]
            products.append(new_product)
            return new_product

        p = patch("backend.routers.market.beeftochina_data_router.create_product", side_effect=_create_product)
        p.start()
        patches.append(p)

        def _update_product(product_id, data):
            for prod in products:
                if prod["id"] == product_id:
                    prod.update(data)
                    return prod
            from fastapi import HTTPException

            raise HTTPException(status_code=404, detail="产品不存在")

        p = patch("backend.routers.market.beeftochina_data_router.update_product", side_effect=_update_product)
        p.start()
        patches.append(p)

        def _delete_product(product_id):
            for i, prod in enumerate(products):
                if prod["id"] == product_id:
                    products.pop(i)
                    return {"message": "删除成功"}
            from fastapi import HTTPException

            raise HTTPException(status_code=404, detail="产品不存在")

        p = patch("backend.routers.market.beeftochina_data_router.delete_product", side_effect=_delete_product)
        p.start()
        patches.append(p)

        def _batch_delete_products(data):
            return {"message": "批量删除成功"}

        p = patch(
            "backend.routers.market.beeftochina_data_router.batch_delete_products", side_effect=_batch_delete_products
        )
        p.start()
        patches.append(p)

        def _get_statistics(**kwargs):
            return {
                "data": [
                    {"供货类型": "进口", "count": 1, "avg_price": 45.5},
                    {"供货类型": "国产", "count": 1, "avg_price": 38.0},
                ],
                "totalCount": 2,
            }

        p = patch("backend.routers.market.beeftochina_data_router.get_statistics", side_effect=_get_statistics)
        p.start()
        patches.append(p)

        def _get_distinct_all():
            return {
                "供货类型": ["进口", "国产"],
                "产地": ["澳洲", "内蒙"],
                "部位": ["牛腩", "牛腱"],
                "等级": ["一级", "特级"],
                "厂号": ["A001", "B002"],
                "饲养方式": ["谷饲", "草饲"],
                "货币类型": ["RMB"],
            }

        p = patch("backend.routers.market.beeftochina_data_router.get_distinct_all", side_effect=_get_distinct_all)
        p.start()
        patches.append(p)

        return patches

    @pytest.fixture(autouse=True)
    def _setup_services(self):
        patches = self._mock_services()
        yield
        for p in patches:
            p.stop()

    def test_get_products(self, beefo_app):
        """测试获取产品列表"""
        response = beefo_app.get("/api/v1/beeftochina-data/products")
        assert response.status_code == 200
        data = response.json()
        assert "data" in data
        assert "total" in data
        assert data["total"] == 2

    def test_get_products_pagination(self, beefo_app):
        """测试分页"""
        response = beefo_app.get("/api/v1/beeftochina-data/products?page=1&pageSize=1")
        assert response.status_code == 200
        data = response.json()
        assert len(data["data"]) == 1
        assert data["total"] == 2
        assert data["totalPages"] == 2

    def test_get_products_keyword_filter(self, beefo_app):
        """测试关键词搜索"""
        response = beefo_app.get("/api/v1/beeftochina-data/products?keyword=牛腩")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["data"][0]["部位"] == "牛腩"

    def test_get_products_supply_type_filter(self, beefo_app):
        """测试供货类型过滤"""
        response = beefo_app.get("/api/v1/beeftochina-data/products?supplyType=进口")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1

    def test_get_products_location_filter(self, beefo_app):
        """测试产地过滤"""
        response = beefo_app.get("/api/v1/beeftochina-data/products?location=澳洲")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1

    def test_get_products_part_filter(self, beefo_app):
        """测试部位过滤"""
        response = beefo_app.get("/api/v1/beeftochina-data/products?part=牛腱")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1

    def test_get_products_grade_filter(self, beefo_app):
        """测试等级过滤"""
        response = beefo_app.get("/api/v1/beeftochina-data/products?grade=特级")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1

    def test_get_products_factory_number_filter(self, beefo_app):
        """测试厂号过滤"""
        response = beefo_app.get("/api/v1/beeftochina-data/products?factoryNumber=A001")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1

    def test_get_products_feeding_method_filter(self, beefo_app):
        """测试饲养方式过滤"""
        response = beefo_app.get("/api/v1/beeftochina-data/products?feedingMethod=草饲")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1

    def test_get_products_price_range_filter(self, beefo_app):
        """测试价格范围过滤"""
        response = beefo_app.get("/api/v1/beeftochina-data/products?priceMin=40&priceMax=50")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["data"][0]["价格"] == 45.5

    def test_get_products_sort(self, beefo_app):
        """测试排序"""
        response = beefo_app.get("/api/v1/beeftochina-data/products?sortBy=价格&sortOrder=asc")
        assert response.status_code == 200
        data = response.json()
        prices = [r["价格"] for r in data["data"]]
        assert prices == sorted(prices)

    def test_get_product_by_id(self, beefo_app):
        """测试获取单个产品"""
        response = beefo_app.get("/api/v1/beeftochina-data/products/1")
        assert response.status_code == 200
        data = response.json()
        assert data["部位"] == "牛腩"

    def test_get_product_by_id_not_found(self, beefo_app):
        """测试获取不存在的产品"""
        response = beefo_app.get("/api/v1/beeftochina-data/products/999")
        assert response.status_code == 404
        assert "产品不存在" in response.json()["detail"]

    def test_create_product(self, beefo_app):
        """测试创建产品"""
        response = beefo_app.post(
            "/api/v1/beeftochina-data/products",
            json={
                "supplyType": "进口",
                "origin": "美国",
                "part": "西冷",
                "price": 55.0,
                "currencyType": "RMB",
                "grade": "特级",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert "id" in data
        assert data["部位"] == "西冷"

    def test_batch_delete_products(self, beefo_app):
        """测试批量删除产品"""
        response = beefo_app.post(
            "/api/v1/beeftochina-data/products/batch-delete",
            json={"ids": [1, 2]},
        )
        assert response.status_code == 200
        assert "批量删除成功" in response.json()["message"]

    def test_update_product(self, beefo_app):
        """测试更新产品"""
        response = beefo_app.put(
            "/api/v1/beeftochina-data/products/1",
            json={
                "supplyType": "国产",
                "origin": "山东",
                # 只更新存在的字段
            },
        )
        assert response.status_code == 200

    def test_delete_product(self, beefo_app):
        """测试删除产品"""
        response = beefo_app.delete("/api/v1/beeftochina-data/products/1")
        assert response.status_code == 200
        assert "删除成功" in response.json()["message"]

    def test_get_distinct_all(self, beefo_app):
        """测试获取所有维度值"""
        response = beefo_app.get("/api/v1/beeftochina-data/distinct-all")
        assert response.status_code == 200
        data = response.json()
        assert "供货类型" in data
        assert "产地" in data
        assert "部位" in data
        assert "等级" in data
        assert "厂号" in data
        assert "饲养方式" in data

    def test_get_statistics(self, beefo_app):
        response = beefo_app.get("/api/v1/beeftochina-data/statistics")
        assert response.status_code == 200
        data = response.json()
        assert "totalCount" in data
        assert "data" in data
        assert data["totalCount"] == 2
        assert len(data["data"]) == 2
