"""
单元测试: backend/src/apps/inventory/domain/entities.py

覆盖 Product、Warehouse、InventoryRecord 实体的核心业务行为。
"""

import pytest

from backend.src.apps.inventory.domain.entities import InventoryRecord, Product, Warehouse


class TestProduct:
    def _make(self, **kwargs) -> Product:
        defaults = {"name": "测试产品", "sku": "SKU001", "price": 100.0, "cost": 60.0}
        defaults.update(kwargs)
        return Product(**defaults)

    def test_create_basic(self):
        p = self._make()
        assert p.name == "测试产品"
        assert p.sku == "SKU001"
        assert p.created_at is not None
        assert p.updated_at is not None

    def test_calculate_profit_margin(self):
        p = self._make(price=100.0, cost=60.0)
        assert p.calculate_profit_margin() == 40.0

    def test_calculate_profit_margin_zero_price(self):
        p = self._make(price=0.0, cost=0.0)
        assert p.calculate_profit_margin() == 0.0

    def test_update_info(self):
        p = self._make()
        p.update_info(name="新产品名", price=200.0)
        assert p.name == "新产品名"
        assert p.price == 200.0
        assert p.sku == "SKU001"  # 未变

    def test_update_sku(self):
        p = self._make()
        p.update_sku("SKU999")
        assert p.sku == "SKU999"

    def test_to_dict(self):
        p = self._make()
        d = p.to_dict()
        assert d["name"] == "测试产品"
        assert d["sku"] == "SKU001"
        assert "profitMargin" in d
        assert "createdAt" in d


class TestWarehouse:
    def _make(self, **kwargs) -> Warehouse:
        defaults = {"name": "主仓库", "location": "北京", "capacity": 1000}
        defaults.update(kwargs)
        return Warehouse(**defaults)

    def test_create_basic(self):
        w = self._make()
        assert w.name == "主仓库"
        assert w.enabled is True

    def test_enable_disable(self):
        w = self._make()
        w.disable()
        assert w.enabled is False
        w.enable()
        assert w.enabled is True

    def test_update_info(self):
        w = self._make()
        w.update_info(name="备用仓库", capacity=2000)
        assert w.name == "备用仓库"
        assert w.capacity == 2000

    def test_to_dict(self):
        w = self._make()
        d = w.to_dict()
        assert d["name"] == "主仓库"
        assert d["enabled"] is True


class TestInventoryRecord:
    def _make(self, quantity: int = 100, min_quantity: int = 10, max_quantity: int = 500) -> InventoryRecord:
        return InventoryRecord(
            product_id="p001",
            warehouse_id="w001",
            quantity=quantity,
            min_quantity=min_quantity,
            max_quantity=max_quantity,
        )

    def test_initial_status_in_stock(self):
        r = self._make(quantity=100, min_quantity=10, max_quantity=500)
        assert r.status == "in_stock"

    def test_initial_status_out_of_stock(self):
        r = self._make(quantity=0)
        assert r.status == "out_of_stock"

    def test_initial_status_low_stock(self):
        r = self._make(quantity=5, min_quantity=10)
        assert r.status == "low_stock"

    def test_inbound(self):
        r = self._make(quantity=100)
        r.inbound(50)
        assert r.quantity == 150
        assert r.last_inbound is not None

    def test_inbound_invalid_quantity(self):
        r = self._make()
        with pytest.raises(ValueError):
            r.inbound(0)
        with pytest.raises(ValueError):
            r.inbound(-1)

    def test_outbound(self):
        r = self._make(quantity=100)
        r.outbound(30)
        assert r.quantity == 70

    def test_outbound_insufficient_stock(self):
        r = self._make(quantity=10)
        with pytest.raises(ValueError, match="库存不足"):
            r.outbound(20)

    def test_outbound_invalid_quantity(self):
        r = self._make()
        with pytest.raises(ValueError):
            r.outbound(0)

    def test_adjust(self):
        r = self._make(quantity=100)
        r.adjust(200)
        assert r.quantity == 200

    def test_adjust_to_zero_status(self):
        r = self._make(quantity=100)
        r.adjust(0)
        assert r.status == "out_of_stock"

    def test_set_min_quantity(self):
        r = self._make(quantity=100, min_quantity=10)
        r.set_min_quantity(20)
        assert r.min_quantity == 20

    def test_set_min_quantity_negative(self):
        r = self._make()
        with pytest.raises(ValueError):
            r.set_min_quantity(-1)

    def test_set_max_quantity(self):
        r = self._make(min_quantity=10, max_quantity=500)
        r.set_max_quantity(1000)
        assert r.max_quantity == 1000

    def test_set_max_quantity_less_than_min(self):
        r = self._make(min_quantity=100, max_quantity=500)
        with pytest.raises(ValueError):
            r.set_max_quantity(50)

    def test_is_low_stock(self):
        r = self._make(quantity=5, min_quantity=10)
        assert r.is_low_stock() is True

    def test_is_out_of_stock(self):
        r = self._make(quantity=0)
        assert r.is_out_of_stock() is True

    def test_is_overstocked(self):
        r = self._make(quantity=500, max_quantity=500)
        assert r.is_overstocked() is True

    def test_to_dict(self):
        r = self._make()
        d = r.to_dict()
        assert d["productId"] == "p001"
        assert d["warehouseId"] == "w001"
        assert "quantity" in d
        assert "status" in d
