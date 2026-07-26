"""
backend.src.apps.market_data.infrastructure.system.base_data_service._safe_table_name 安全测试
==========================================================
验证 SQL 注入防护和表名白名单机制。
"""

import pytest
from fastapi import HTTPException

from backend.src.apps.market_data.infrastructure.system.base_data_service import safe_table_name as _safe_table_name


class TestSafeTableName:
    """_safe_table_name() 安全测试"""

    def test_valid_table_payment_banks(self):
        result = _safe_table_name("payment_banks")
        assert result == '"payment_banks"'

    def test_valid_table_products(self):
        result = _safe_table_name("products")
        assert result == '"products"'

    def test_valid_table_countries(self):
        result = _safe_table_name("countries")
        assert result == '"countries"'

    def test_sql_injection_rejected(self):
        with pytest.raises(HTTPException) as exc_info:
            _safe_table_name("users; DROP TABLE users; --")
        assert exc_info.value.status_code == 400

    def test_sql_injection_single_quote(self):
        with pytest.raises(HTTPException):
            _safe_table_name("users' OR '1'='1")

    def test_nonexistent_table_rejected(self):
        with pytest.raises(HTTPException) as exc_info:
            _safe_table_name("nonexistent_table")
        assert exc_info.value.status_code == 400

    def test_empty_table_rejected(self):
        with pytest.raises(HTTPException):
            _safe_table_name("")

    def test_table_name_with_spaces_rejected(self):
        with pytest.raises(HTTPException):
            _safe_table_name("table name with spaces")

    def test_all_valid_tables_in_whitelist(self):
        """确保白名单中包含已知使用的所有表名"""
        known_tables = [
            "payment_banks",
            "countries",
            "categories",
            "tax_rates",
            "suppliers",
            "warehouses",
            "transport_types",
            "execution_statuses",
            "document_submission_modes",
            "currencies",
            "receiving_banks",
            "shipping_schedule",
            "customs_clearance_fees",
            "category_overdue_rules",
            "financing_banks",
            "products",
            "customers",
            "prices",
        ]
        for table in known_tables:
            result = _safe_table_name(table)
            assert result == f'"{table}"'
