"""
单元测试: backend/src/apps/inventory/domain/services.py

覆盖 InventoryService、ProductService、WarehouseService 的领域逻辑。
"""

from backend.src.apps.inventory.domain.entities import InventoryRecord, Product, Warehouse
from backend.src.apps.inventory.domain.services import (
    InventoryService,
    ProductService,
    WarehouseService,
)


class TestInventoryService:
    def _make_record(self, quantity=100, min_quantity=10, max_quantity=500) -> InventoryRecord:
        return InventoryRecord(
            product_id="p001",
            warehouse_id="w001",
            quantity=quantity,
            min_quantity=min_quantity,
            max_quantity=max_quantity,
        )

    def test_validate_valid_record(self):
        r = self._make_record()
        ok, msg = InventoryService.validate_inventory_record(r)
        assert ok is True
        assert msg == ""

    def test_validate_missing_product_id(self):
        r = self._make_record()
        r.product_id = ""
        ok, msg = InventoryService.validate_inventory_record(r)
        assert ok is False
        assert "产品ID" in msg

    def test_validate_missing_warehouse_id(self):
        r = self._make_record()
        r.warehouse_id = ""
        ok, msg = InventoryService.validate_inventory_record(r)
        assert ok is False
        assert "仓库ID" in msg

    def test_validate_negative_quantity(self):
        r = self._make_record()
        r.quantity = -1
        r.status = "out_of_stock"
        ok, msg = InventoryService.validate_inventory_record(r)
        assert ok is False

    def test_can_inbound_ok(self):
        r = self._make_record(quantity=100, max_quantity=500)
        ok, msg = InventoryService.can_inbound(r, 50)
        assert ok is True

    def test_can_inbound_exceeds_max(self):
        r = self._make_record(quantity=450, max_quantity=500)
        ok, msg = InventoryService.can_inbound(r, 100)
        assert ok is False
        assert "最大库存" in msg

    def test_can_inbound_zero_quantity(self):
        r = self._make_record()
        ok, msg = InventoryService.can_inbound(r, 0)
        assert ok is False

    def test_can_outbound_ok(self):
        r = self._make_record(quantity=100)
        ok, msg = InventoryService.can_outbound(r, 50)
        assert ok is True

    def test_can_outbound_insufficient(self):
        r = self._make_record(quantity=10)
        ok, msg = InventoryService.can_outbound(r, 20)
        assert ok is False
        assert "库存不足" in msg

    def test_check_stock_alert_out_of_stock(self):
        r = self._make_record(quantity=0)
        alert = InventoryService.check_stock_alert(r)
        assert alert is not None
        assert alert.alert_type == "out_of_stock"

    def test_check_stock_alert_low_stock(self):
        r = self._make_record(quantity=5, min_quantity=10)
        alert = InventoryService.check_stock_alert(r)
        assert alert is not None
        assert alert.alert_type == "low_stock"

    def test_check_stock_alert_overstocked(self):
        r = self._make_record(quantity=500, max_quantity=500)
        alert = InventoryService.check_stock_alert(r)
        assert alert is not None
        assert alert.alert_type == "overstocked"

    def test_check_stock_alert_normal(self):
        r = self._make_record(quantity=100, min_quantity=10, max_quantity=500)
        alert = InventoryService.check_stock_alert(r)
        assert alert is None

    def test_calculate_inventory_value(self):
        r = self._make_record(quantity=10)
        p = Product(name="产品A", sku="A001", cost=50.0)
        value = InventoryService.calculate_inventory_value(r, p)
        assert value == 500.0


class TestProductService:
    def _make_product(self, **kwargs) -> Product:
        defaults = {"name": "产品A", "sku": "A001", "price": 100.0, "cost": 50.0}
        defaults.update(kwargs)
        return Product(**defaults)

    def test_validate_valid_product(self):
        p = self._make_product()
        ok, msg = ProductService.validate_product(p)
        assert ok is True

    def test_validate_missing_name(self):
        p = self._make_product(name="")
        ok, msg = ProductService.validate_product(p)
        assert ok is False
        assert "名称" in msg

    def test_validate_missing_sku(self):
        p = self._make_product(sku="")
        ok, msg = ProductService.validate_product(p)
        assert ok is False
        assert "SKU" in msg

    def test_validate_negative_price(self):
        p = self._make_product(price=-1.0)
        ok, msg = ProductService.validate_product(p)
        assert ok is False

    def test_can_delete_no_stock(self):
        p = self._make_product()
        p.id = "p001"
        ok, msg = ProductService.can_delete(p, [])
        assert ok is True

    def test_can_delete_has_stock(self):
        p = self._make_product()
        p.id = "p001"
        r = InventoryRecord(product_id="p001", warehouse_id="w001", quantity=10)
        ok, msg = ProductService.can_delete(p, [r])
        assert ok is False

    def test_generate_sku(self):
        sku = ProductService.generate_sku("SKU", 1)
        assert sku == "SKU000001"


class TestWarehouseService:
    def _make_warehouse(self, **kwargs) -> Warehouse:
        defaults = {"name": "主仓库", "capacity": 1000}
        defaults.update(kwargs)
        return Warehouse(**defaults)

    def test_validate_valid(self):
        w = self._make_warehouse()
        ok, msg = WarehouseService.validate_warehouse(w)
        assert ok is True

    def test_validate_missing_name(self):
        w = self._make_warehouse(name="")
        ok, msg = WarehouseService.validate_warehouse(w)
        assert ok is False
        assert "名称" in msg

    def test_validate_negative_capacity(self):
        w = self._make_warehouse(capacity=-1)
        ok, msg = WarehouseService.validate_warehouse(w)
        assert ok is False

    def test_can_delete_no_stock(self):
        w = self._make_warehouse()
        w.id = "w001"
        ok, msg = WarehouseService.can_delete(w, [])
        assert ok is True

    def test_can_delete_has_stock(self):
        w = self._make_warehouse()
        w.id = "w001"
        r = InventoryRecord(product_id="p001", warehouse_id="w001", quantity=10)
        ok, msg = WarehouseService.can_delete(w, [r])
        assert ok is False

    def test_calculate_utilization(self):
        w = self._make_warehouse(capacity=1000)
        util = WarehouseService.calculate_utilization(w, 500)
        assert util == 50.0

    def test_calculate_utilization_zero_capacity(self):
        w = self._make_warehouse(capacity=0)
        util = WarehouseService.calculate_utilization(w, 100)
        assert util == 0.0
