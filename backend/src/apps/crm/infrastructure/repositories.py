"""CRM 客户管理上下文 - 仓储实现"""

import sqlite3
from datetime import datetime


def _safe_fromisoformat(value):
    """安全解析 ISO 时间字符串，失败返回 None。"""
    if not value:
        return None
    try:
        from datetime import datetime as _dt

        return _dt.fromisoformat(value)
    except (ValueError, TypeError):
        return None


from pathlib import Path
from typing import Any

from backend.src.shared.core.config import settings

from ..domain.entities import Contact, Customer, CustomerCategory
from ..domain.repositories import (
    ContactRepository,
    CustomerCategoryRepository,
    CustomerRepository,
)


class SQLiteCustomerRepository(CustomerRepository):
    """客户 SQLite 仓储实现"""

    _DB_DIR = Path(settings.DB_DIR)

    def __init__(self) -> None:
        self._conn = sqlite3.connect(self._DB_DIR / "unified.db", check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        """初始化数据库"""
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT DEFAULT '',
                phone TEXT DEFAULT '',
                company TEXT DEFAULT '',
                categoryId INTEGER,
                status TEXT DEFAULT 'active',
                notes TEXT DEFAULT '',
                createdAt TEXT NOT NULL,
                updatedAt TEXT NOT NULL
            )
        """)
        self._conn.commit()

    def list_customers(
        self,
        keyword: str | None = None,
        category_id: int | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Customer], int]:
        """获取客户列表"""
        offset = (page - 1) * page_size

        # 构建 WHERE 子句
        where_parts = []
        params: list[Any] = []

        if keyword:
            where_parts.append("(name LIKE ? OR email LIKE ? OR company LIKE ?)")
            keyword_param = f"%{keyword}%"
            params.extend([keyword_param, keyword_param, keyword_param])
        if category_id is not None:
            where_parts.append("categoryId = ?")
            params.append(category_id)
        if status:
            where_parts.append("status = ?")
            params.append(status)

        where_clause = "WHERE " + " AND ".join(where_parts) if where_parts else ""

        cursor = self._conn.cursor()

        # 获取总数
        count_query = f"SELECT COUNT(*) FROM customers {where_clause}"
        cursor.execute(count_query, params)
        total = cursor.fetchone()[0]

        # 获取数据
        data_query = f"""
            SELECT * FROM customers
            {where_clause}
            ORDER BY updatedAt DESC
            LIMIT ? OFFSET ?
        """
        cursor.execute(data_query, (*params, page_size, offset))
        rows = cursor.fetchall()

        customers = []
        for row in rows:
            customers.append(self._row_to_entity(row))

        return customers, total

    def get_customer(self, customer_id: int) -> Customer | None:
        """获取单个客户"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM customers WHERE id = ?", (customer_id,))
        row = cursor.fetchone()

        if not row:
            return None

        return self._row_to_entity(row)

    def create_customer(self, customer: Customer) -> int:
        """创建客户"""
        cursor = self._conn.cursor()
        cursor.execute(
            """
            INSERT INTO customers (name, email, phone, company, categoryId, status, notes, createdAt, updatedAt)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                customer.name,
                customer.email,
                customer.phone,
                customer.company,
                customer.category_id,
                customer.status,
                customer.notes,
                customer.created_at.isoformat(),
                customer.updated_at.isoformat(),
            ),
        )
        self._conn.commit()
        return cursor.lastrowid or 0

    def update_customer(self, customer_id: int, data: dict[str, Any]) -> None:
        """更新客户"""
        # 构建 SET 子句
        set_clauses = []
        params: list[Any] = []

        field_mapping = {
            "name": "name",
            "email": "email",
            "phone": "phone",
            "company": "company",
            "category_id": "categoryId",
            "status": "status",
            "notes": "notes",
        }

        for key, value in data.items():
            db_field = field_mapping.get(key)
            if db_field:
                set_clauses.append(f"{db_field} = ?")
                params.append(value)

        set_clauses.append("updatedAt = ?")
        params.append(datetime.now().isoformat())
        params.append(customer_id)

        self._conn.execute(
            f"UPDATE customers SET {', '.join(set_clauses)} WHERE id = ?",
            params,
        )
        self._conn.commit()

    def delete_customer(self, customer_id: int) -> None:
        """删除客户"""
        cursor = self._conn.cursor()
        cursor.execute("DELETE FROM customers WHERE id = ?", (customer_id,))
        self._conn.commit()

    def get_customers_by_category(self, category_id: int) -> list[Customer]:
        """根据分类获取客户列表"""
        cursor = self._conn.cursor()
        cursor.execute(
            "SELECT * FROM customers WHERE categoryId = ? ORDER BY name",
            (category_id,),
        )
        rows = cursor.fetchall()

        return [self._row_to_entity(row) for row in rows]

    def _row_to_entity(self, row: sqlite3.Row) -> Customer:
        """将数据库行转换为实体"""
        return Customer(
            id=row["id"],
            name=row["name"],
            email=row["email"] or "",
            phone=row["phone"] or "",
            company=row["company"] or "",
            category_id=row["categoryId"],
            status=row["status"] or "active",
            notes=row["notes"] or "",
            created_at=_safe_fromisoformat(row["createdAt"]),
            updated_at=_safe_fromisoformat(row["updatedAt"]),
        )


class SQLiteContactRepository(ContactRepository):
    """联系人 SQLite 仓储实现"""

    _DB_DIR = Path(settings.DB_DIR)

    def __init__(self) -> None:
        self._conn = sqlite3.connect(self._DB_DIR / "unified.db", check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        """初始化数据库"""
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS contacts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customerId INTEGER NOT NULL,
                name TEXT NOT NULL,
                position TEXT DEFAULT '',
                email TEXT DEFAULT '',
                phone TEXT DEFAULT '',
                isPrimary INTEGER DEFAULT 0,
                createdAt TEXT NOT NULL,
                updatedAt TEXT NOT NULL
            )
        """)
        self._conn.commit()

    def list_contacts(
        self,
        customer_id: int | None = None,
        keyword: str | None = None,
    ) -> list[Contact]:
        """获取联系人列表"""
        where_parts = []
        params: list[Any] = []

        if customer_id is not None:
            where_parts.append("customerId = ?")
            params.append(customer_id)
        if keyword:
            where_parts.append("(name LIKE ? OR email LIKE ?)")
            keyword_param = f"%{keyword}%"
            params.extend([keyword_param, keyword_param])

        where_clause = "WHERE " + " AND ".join(where_parts) if where_parts else ""

        cursor = self._conn.cursor()
        cursor.execute(
            f"SELECT * FROM contacts {where_clause} ORDER BY name",
            params,
        )
        rows = cursor.fetchall()

        return [self._row_to_entity(row) for row in rows]

    def get_contact(self, contact_id: int) -> Contact | None:
        """获取单个联系人"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM contacts WHERE id = ?", (contact_id,))
        row = cursor.fetchone()

        if not row:
            return None

        return self._row_to_entity(row)

    def create_contact(self, contact: Contact) -> int:
        """创建联系人"""
        cursor = self._conn.cursor()
        cursor.execute(
            """
            INSERT INTO contacts (customerId, name, position, email, phone, isPrimary, createdAt, updatedAt)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                contact.customer_id,
                contact.name,
                contact.position,
                contact.email,
                contact.phone,
                1 if contact.is_primary else 0,
                contact.created_at.isoformat(),
                contact.updated_at.isoformat(),
            ),
        )
        self._conn.commit()
        return cursor.lastrowid or 0

    def update_contact(self, contact_id: int, data: dict[str, Any]) -> None:
        """更新联系人"""
        set_clauses = []
        params: list[Any] = []

        field_mapping = {
            "name": "name",
            "position": "position",
            "email": "email",
            "phone": "phone",
            "is_primary": "isPrimary",
            "customer_id": "customerId",
        }

        for key, value in data.items():
            db_field = field_mapping.get(key)
            if db_field:
                set_clauses.append(f"{db_field} = ?")
                if db_field == "isPrimary":
                    params.append(1 if value else 0)
                else:
                    params.append(value)

        set_clauses.append("updatedAt = ?")
        params.append(datetime.now().isoformat())
        params.append(contact_id)

        self._conn.execute(
            f"UPDATE contacts SET {', '.join(set_clauses)} WHERE id = ?",
            params,
        )
        self._conn.commit()

    def delete_contact(self, contact_id: int) -> None:
        """删除联系人"""
        cursor = self._conn.cursor()
        cursor.execute("DELETE FROM contacts WHERE id = ?", (contact_id,))
        self._conn.commit()

    def delete_contacts_by_customer(self, customer_id: int) -> None:
        """删除客户下的所有联系人"""
        cursor = self._conn.cursor()
        cursor.execute("DELETE FROM contacts WHERE customerId = ?", (customer_id,))
        self._conn.commit()

    def _row_to_entity(self, row: sqlite3.Row) -> Contact:
        """将数据库行转换为实体"""
        return Contact(
            id=row["id"],
            customer_id=row["customerId"],
            name=row["name"],
            position=row["position"] or "",
            email=row["email"] or "",
            phone=row["phone"] or "",
            is_primary=bool(row["isPrimary"]),
            created_at=_safe_fromisoformat(row["createdAt"]),
            updated_at=_safe_fromisoformat(row["updatedAt"]),
        )


class SQLiteCustomerCategoryRepository(CustomerCategoryRepository):
    """客户分类 SQLite 仓储实现"""

    _DB_DIR = Path(settings.DB_DIR)

    def __init__(self) -> None:
        self._conn = sqlite3.connect(self._DB_DIR / "unified.db", check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        """初始化数据库"""
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS customer_categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                color TEXT DEFAULT '#000000',
                createdAt TEXT NOT NULL,
                updatedAt TEXT NOT NULL
            )
        """)
        self._conn.commit()

    def list_categories(self) -> list[CustomerCategory]:
        """获取分类列表"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM customer_categories ORDER BY name")
        rows = cursor.fetchall()

        return [self._row_to_entity(row) for row in rows]

    def get_category(self, category_id: int) -> CustomerCategory | None:
        """获取单个分类"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM customer_categories WHERE id = ?", (category_id,))
        row = cursor.fetchone()

        if not row:
            return None

        return self._row_to_entity(row)

    def create_category(self, category: CustomerCategory) -> int:
        """创建分类"""
        cursor = self._conn.cursor()
        cursor.execute(
            """
            INSERT INTO customer_categories (name, description, color, createdAt, updatedAt)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                category.name,
                category.description,
                category.color,
                category.created_at.isoformat(),
                category.updated_at.isoformat(),
            ),
        )
        self._conn.commit()
        return cursor.lastrowid or 0

    def update_category(self, category_id: int, data: dict[str, Any]) -> None:
        """更新分类"""
        set_clauses = []
        params: list[Any] = []

        field_mapping = {
            "name": "name",
            "description": "description",
            "color": "color",
        }

        for key, value in data.items():
            db_field = field_mapping.get(key)
            if db_field:
                set_clauses.append(f"{db_field} = ?")
                params.append(value)

        set_clauses.append("updatedAt = ?")
        params.append(datetime.now().isoformat())
        params.append(category_id)

        self._conn.execute(
            f"UPDATE customer_categories SET {', '.join(set_clauses)} WHERE id = ?",
            params,
        )
        self._conn.commit()

    def delete_category(self, category_id: int) -> None:
        """删除分类"""
        cursor = self._conn.cursor()
        cursor.execute("DELETE FROM customer_categories WHERE id = ?", (category_id,))
        self._conn.commit()

    def _row_to_entity(self, row: sqlite3.Row) -> CustomerCategory:
        """将数据库行转换为实体"""
        return CustomerCategory(
            id=row["id"],
            name=row["name"],
            description=row["description"] or "",
            color=row["color"] or "#000000",
            created_at=_safe_fromisoformat(row["createdAt"]),
            updated_at=_safe_fromisoformat(row["updatedAt"]),
        )
