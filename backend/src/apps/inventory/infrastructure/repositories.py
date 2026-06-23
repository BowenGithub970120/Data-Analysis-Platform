"""库存分析基础设施层 - SQLite仓储实现

实现领域层定义的仓储接口（Repository Implementation）
"""

import sqlite3

from ..domain.entities import InventoryRecord, Product, Warehouse
from ..domain.repositories import (
    InventoryRecordRepository,
    ProductRepository,
    WarehouseRepository,
)


class SQLiteProductRepository(ProductRepository):
    """产品SQLite仓储实现"""

    def __init__(self, db_path: str = "inventory.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        """初始化数据库表"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                sku TEXT UNIQUE NOT NULL,
                description TEXT,
                category TEXT,
                price REAL DEFAULT 0.0,
                cost REAL DEFAULT 0.0,
                created_at TEXT,
                updated_at TEXT
            )
        """
        )
        conn.commit()
        conn.close()

    def _row_to_product(self, row: tuple) -> Product:
        """将数据库行转换为Product实体"""
        return Product(
            id=row[0],
            name=row[1],
            sku=row[2],
            description=row[3] or "",
            category=row[4] or "",
            price=row[5],
            cost=row[6],
            created_at=row[7],
            updated_at=row[8],
        )

    def get_by_id(self, product_id: str) -> Product | None:
        """根据ID获取产品"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM products WHERE id = ?", (product_id,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return self._row_to_product(row)
        return None

    def get_by_sku(self, sku: str) -> Product | None:
        """根据SKU获取产品"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM products WHERE sku = ?", (sku,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return self._row_to_product(row)
        return None

    def list_all(self, skip: int = 0, limit: int = 100) -> list[Product]:
        """列出所有产品"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM products LIMIT ? OFFSET ?", (limit, skip))
        rows = cursor.fetchall()
        conn.close()
        return [self._row_to_product(row) for row in rows]

    def create(self, product: Product) -> Product:
        """创建产品"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            """INSERT INTO products (id, name, sku, description, category, price, cost, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                product.id or "",
                product.name,
                product.sku,
                product.description,
                product.category,
                product.price,
                product.cost,
                product.created_at.isoformat() if product.created_at else None,
                product.updated_at.isoformat() if product.updated_at else None,
            ),
        )
        conn.commit()
        conn.close()
        return product

    def update(self, product: Product) -> Product:
        """更新产品"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            """UPDATE products
               SET name = ?, sku = ?, description = ?, category = ?, price = ?, cost = ?, updated_at = ?
               WHERE id = ?""",
            (
                product.name,
                product.sku,
                product.description,
                product.category,
                product.price,
                product.cost,
                product.updated_at.isoformat() if product.updated_at else None,
                product.id,
            ),
        )
        conn.commit()
        conn.close()
        return product

    def delete(self, product_id: str) -> bool:
        """删除产品"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM products WHERE id = ?", (product_id,))
        deleted = cursor.rowcount > 0
        conn.commit()
        conn.close()
        return deleted

    def exists_by_sku(self, sku: str) -> bool:
        """检查SKU是否存在"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM products WHERE sku = ?", (sku,))
        exists = cursor.fetchone() is not None
        conn.close()
        return exists


class SQLiteWarehouseRepository(WarehouseRepository):
    """仓库SQLite仓储实现"""

    def __init__(self, db_path: str = "inventory.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        """初始化数据库表"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS warehouses (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                location TEXT,
                capacity INTEGER DEFAULT 0,
                manager TEXT,
                contact TEXT,
                enabled INTEGER DEFAULT 1,
                created_at TEXT,
                updated_at TEXT
            )
        """
        )
        conn.commit()
        conn.close()

    def _row_to_warehouse(self, row: tuple) -> Warehouse:
        """将数据库行转换为Warehouse实体"""
        return Warehouse(
            id=row[0],
            name=row[1],
            location=row[2] or "",
            capacity=row[3],
            manager=row[4] or "",
            contact=row[5] or "",
            enabled=bool(row[6]),
            created_at=row[7],
            updated_at=row[8],
        )

    def get_by_id(self, warehouse_id: str) -> Warehouse | None:
        """根据ID获取仓库"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM warehouses WHERE id = ?", (warehouse_id,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return self._row_to_warehouse(row)
        return None

    def list_all(self, skip: int = 0, limit: int = 100) -> list[Warehouse]:
        """列出所有仓库"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM warehouses LIMIT ? OFFSET ?", (limit, skip))
        rows = cursor.fetchall()
        conn.close()
        return [self._row_to_warehouse(row) for row in rows]

    def create(self, warehouse: Warehouse) -> Warehouse:
        """创建仓库"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            """INSERT INTO warehouses (id, name, location, capacity, manager, contact, enabled, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                warehouse.id or "",
                warehouse.name,
                warehouse.location,
                warehouse.capacity,
                warehouse.manager,
                warehouse.contact,
                1 if warehouse.enabled else 0,
                warehouse.created_at.isoformat() if warehouse.created_at else None,
                warehouse.updated_at.isoformat() if warehouse.updated_at else None,
            ),
        )
        conn.commit()
        conn.close()
        return warehouse

    def update(self, warehouse: Warehouse) -> Warehouse:
        """更新仓库"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            """UPDATE warehouses
               SET name = ?, location = ?, capacity = ?, manager = ?, contact = ?, enabled = ?, updated_at = ?
               WHERE id = ?""",
            (
                warehouse.name,
                warehouse.location,
                warehouse.capacity,
                warehouse.manager,
                warehouse.contact,
                1 if warehouse.enabled else 0,
                warehouse.updated_at.isoformat() if warehouse.updated_at else None,
                warehouse.id,
            ),
        )
        conn.commit()
        conn.close()
        return warehouse

    def delete(self, warehouse_id: str) -> bool:
        """删除仓库"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM warehouses WHERE id = ?", (warehouse_id,))
        deleted = cursor.rowcount > 0
        conn.commit()
        conn.close()
        return deleted


class SQLiteInventoryRecordRepository(InventoryRecordRepository):
    """库存记录SQLite仓储实现"""

    def __init__(self, db_path: str = "inventory.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        """初始化数据库表"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS inventory_records (
                id TEXT PRIMARY KEY,
                product_id TEXT NOT NULL,
                warehouse_id TEXT NOT NULL,
                quantity INTEGER DEFAULT 0,
                min_quantity INTEGER DEFAULT 0,
                max_quantity INTEGER DEFAULT 999999,
                status TEXT DEFAULT 'in_stock',
                last_inbound TEXT,
                last_outbound TEXT,
                created_at TEXT,
                updated_at TEXT,
                UNIQUE(product_id, warehouse_id)
            )
        """
        )
        conn.commit()
        conn.close()

    def _row_to_record(self, row: tuple) -> InventoryRecord:
        """将数据库行转换为InventoryRecord实体"""
        return InventoryRecord(
            id=row[0],
            product_id=row[1],
            warehouse_id=row[2],
            quantity=row[3],
            min_quantity=row[4],
            max_quantity=row[5],
            status=row[6],
            last_inbound=row[7],
            last_outbound=row[8],
            created_at=row[9],
            updated_at=row[10],
        )

    def get_by_id(self, record_id: str) -> InventoryRecord | None:
        """根据ID获取库存记录"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM inventory_records WHERE id = ?", (record_id,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return self._row_to_record(row)
        return None

    def get_by_product_and_warehouse(self, product_id: str, warehouse_id: str) -> InventoryRecord | None:
        """根据产品和仓库获取库存记录"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM inventory_records WHERE product_id = ? AND warehouse_id = ?",
            (product_id, warehouse_id),
        )
        row = cursor.fetchone()
        conn.close()
        if row:
            return self._row_to_record(row)
        return None

    def list_by_product(self, product_id: str) -> list[InventoryRecord]:
        """列出指定产品的所有库存记录"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM inventory_records WHERE product_id = ?", (product_id,))
        rows = cursor.fetchall()
        conn.close()
        return [self._row_to_record(row) for row in rows]

    def list_by_warehouse(self, warehouse_id: str) -> list[InventoryRecord]:
        """列出指定仓库的所有库存记录"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM inventory_records WHERE warehouse_id = ?", (warehouse_id,))
        rows = cursor.fetchall()
        conn.close()
        return [self._row_to_record(row) for row in rows]

    def list_all(self) -> list[InventoryRecord]:
        """列出所有库存记录"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM inventory_records")
        rows = cursor.fetchall()
        conn.close()
        return [self._row_to_record(row) for row in rows]

    def list_low_stock(self) -> list[InventoryRecord]:
        """列出低库存记录"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            """SELECT * FROM inventory_records
               WHERE quantity > 0 AND quantity <= min_quantity"""
        )
        rows = cursor.fetchall()
        conn.close()
        return [self._row_to_record(row) for row in rows]

    def list_out_of_stock(self) -> list[InventoryRecord]:
        """列出缺货记录"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM inventory_records WHERE quantity <= 0")
        rows = cursor.fetchall()
        conn.close()
        return [self._row_to_record(row) for row in rows]

    def create(self, record: InventoryRecord) -> InventoryRecord:
        """创建库存记录"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            """INSERT INTO inventory_records
               (id, product_id, warehouse_id, quantity, min_quantity, max_quantity, status, last_inbound, last_outbound, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                record.id or "",
                record.product_id,
                record.warehouse_id,
                record.quantity,
                record.min_quantity,
                record.max_quantity,
                record.status,
                record.last_inbound.isoformat() if record.last_inbound else None,
                record.last_outbound.isoformat() if record.last_outbound else None,
                record.created_at.isoformat() if record.created_at else None,
                record.updated_at.isoformat() if record.updated_at else None,
            ),
        )
        conn.commit()
        conn.close()
        return record

    def update(self, record: InventoryRecord) -> InventoryRecord:
        """更新库存记录"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            """UPDATE inventory_records
               SET quantity = ?, min_quantity = ?, max_quantity = ?, status = ?,
                   last_inbound = ?, last_outbound = ?, updated_at = ?
               WHERE id = ?""",
            (
                record.quantity,
                record.min_quantity,
                record.max_quantity,
                record.status,
                record.last_inbound.isoformat() if record.last_inbound else None,
                record.last_outbound.isoformat() if record.last_outbound else None,
                record.updated_at.isoformat() if record.updated_at else None,
                record.id,
            ),
        )
        conn.commit()
        conn.close()
        return record

    def delete(self, record_id: str) -> bool:
        """删除库存记录"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM inventory_records WHERE id = ?", (record_id,))
        deleted = cursor.rowcount > 0
        conn.commit()
        conn.close()
        return deleted
