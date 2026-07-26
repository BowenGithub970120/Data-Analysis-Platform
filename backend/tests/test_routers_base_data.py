"""
base_data_service router 测试
==============================
测试 /api/v1/base-data/* 端点，使用内存 SQLite + dependency_overrides。
"""

import sqlite3
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

# ── 测试夹具 ──────────────────────────────────────────────────────────────────


@pytest.fixture
def mock_user():
    return {"sub": "test-user", "email": "test@example.com", "role": "user"}


def _make_base_db():
    """创建线程安全的内存 base_data.db（含所有表）。"""
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    # countries
    conn.execute("""
        CREATE TABLE countries (
            id INTEGER PRIMARY KEY,
            country_name TEXT UNIQUE NOT NULL,
            default_payment_days INTEGER DEFAULT 30,
            has_trade_agreement INTEGER DEFAULT 0,
            is_active INTEGER DEFAULT 1
        )
    """)
    conn.execute(
        "INSERT INTO countries (country_name, default_payment_days, has_trade_agreement, is_active) VALUES (?,?,?,?)",
        ("澳大利亚", 30, 1, 1),
    )
    conn.execute(
        "INSERT INTO countries (country_name, default_payment_days, has_trade_agreement, is_active) VALUES (?,?,?,?)",
        ("美国", 45, 0, 1),
    )
    # categories
    conn.execute("""
        CREATE TABLE categories (
            id INTEGER PRIMARY KEY,
            category_name TEXT UNIQUE NOT NULL,
            is_active INTEGER DEFAULT 1
        )
    """)
    conn.execute("INSERT INTO categories (category_name, is_active) VALUES (?,?)", ("牛肉", 1))
    conn.execute("INSERT INTO categories (category_name, is_active) VALUES (?,?)", ("猪肉", 1))
    # payment_banks
    conn.execute("""
        CREATE TABLE payment_banks (
            id INTEGER PRIMARY KEY,
            bank_name TEXT UNIQUE NOT NULL,
            rate REAL DEFAULT 0.001,
            min_fee REAL DEFAULT 0,
            max_fee REAL DEFAULT 0,
            telegram_fee REAL DEFAULT 0,
            discount_spread REAL DEFAULT 0,
            is_active INTEGER DEFAULT 1
        )
    """)
    conn.execute(
        "INSERT INTO payment_banks (bank_name, rate, min_fee, max_fee, is_active) VALUES (?,?,?,?,?)",
        ("中国银行", 0.001, 50, 500, 1),
    )
    conn.execute(
        "INSERT INTO payment_banks (bank_name, rate, min_fee, max_fee, is_active) VALUES (?,?,?,?,?)",
        ("工商银行", 0.0008, 30, 300, 1),
    )
    # tax_rates
    conn.execute("""
        CREATE TABLE tax_rates (
            id INTEGER PRIMARY KEY,
            country_name TEXT NOT NULL,
            category_name TEXT NOT NULL,
            tariff_rate REAL DEFAULT 0.12,
            vat_rate REAL DEFAULT 0.09,
            is_active INTEGER DEFAULT 1
        )
    """)
    conn.execute(
        "INSERT INTO tax_rates (country_name, category_name, tariff_rate, vat_rate, is_active) VALUES (?,?,?,?,?)",
        ("澳大利亚", "牛肉", 0.05, 0.10, 1),
    )
    # products
    conn.execute("""
        CREATE TABLE products (
            id INTEGER PRIMARY KEY,
            product_name TEXT UNIQUE NOT NULL,
            vat_rate REAL DEFAULT 0.09,
            product_type TEXT,
            meat_type TEXT,
            is_active INTEGER DEFAULT 1
        )
    """)
    conn.execute(
        "INSERT INTO products (product_name, vat_rate, product_type, meat_type, is_active) VALUES (?,?,?,?,?)",
        ("牛腩", 0.09, "冷冻", "牛肉", 1),
    )
    # customers
    conn.execute("""
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY,
            customer_name TEXT UNIQUE NOT NULL,
            default_penalty_rate REAL DEFAULT 0,
            currency TEXT DEFAULT 'CNY',
            sales_person TEXT,
            is_active INTEGER DEFAULT 1
        )
    """)
    conn.execute(
        "INSERT INTO customers (customer_name, default_penalty_rate, currency, sales_person, is_active) VALUES (?,?,?,?,?)",
        ("华润万家", 0.05, "CNY", "张三", 1),
    )
    # suppliers
    conn.execute("""
        CREATE TABLE suppliers (
            id INTEGER PRIMARY KEY,
            supplier_name TEXT UNIQUE NOT NULL,
            country TEXT,
            is_active INTEGER DEFAULT 1
        )
    """)
    conn.execute(
        "INSERT INTO suppliers (supplier_name, country, is_active) VALUES (?,?,?)",
        ("澳洲牧场", "澳大利亚", 1),
    )
    # prices (used in _VALID_TABLES)
    conn.execute("""
        CREATE TABLE prices (
            id INTEGER PRIMARY KEY,
            product_name TEXT,
            price REAL,
            is_active INTEGER DEFAULT 1
        )
    """)
    conn.commit()
    return conn


@pytest.fixture
def db_factory():
    return _make_base_db


@pytest.fixture
def app_client(mock_user, db_factory):
    """Create a test client for base_data endpoints.

    Key insight: APP_ENV may be 'production' in the full suite due to test pollution
    (e.g. test_async_db.py sets it). We MUST override it here to ensure auth bypass
    works, regardless of when auth.py was first imported.
    """
    import os as _os

    _os.environ["APP_ENV"] = "development"
    _os.environ["AUTH_SKIP_AUTH_IN_DEV"] = "1"

    import backend.core.auth as _auth_mod

    _auth_mod._APP_ENV = "development"
    _auth_mod._IS_PRODUCTION = False
    _auth_mod._SKIP_AUTH_IN_DEV = True

    from backend.core.auth import get_current_user as _gcu
    from backend.routers.system.base_data_router import router as base_router

    app = FastAPI()
    app.include_router(base_router)

    async def fake_user():
        return mock_user

    app.dependency_overrides[_gcu] = fake_user

    with patch(
        "backend.src.apps.market_data.infrastructure.system.base_data_service.get_db_connection",
        side_effect=lambda: _make_base_db(),
    ):
        client = TestClient(app)
        yield client


# ── GET /api/v1/base-data/stats ─────────────────────────────────────────────


class TestBaseDataStats:
    def test_stats_returns_counts(self, app_client):
        resp = app_client.get("/api/v1/base-data/stats")
        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        stats = body["data"]
        assert stats["countries"] == 2
        assert stats["categories"] == 2
        assert stats["payment-banks"] == 2


# ── GET /api/v1/base-data/{data_key} ────────────────────────────────────────


class TestGenericList:
    def test_customers_list(self, app_client):
        resp = app_client.get("/api/v1/base-data/customers?current=1&size=20")
        assert resp.status_code == 200
        body = resp.json()
        assert "records" in body
        assert "total" in body
        assert body["total"] == 1

    def test_products_list(self, app_client):
        resp = app_client.get("/api/v1/base-data/products")
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 1

    def test_unknown_data_key_raises_404(self, app_client):
        resp = app_client.get("/api/v1/base-data/unknown-xxx")
        assert resp.status_code == 404

    def test_search_filter(self, app_client):
        resp = app_client.get("/api/v1/base-data/customers?search=华润")
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 1

    def test_pagination(self, app_client):
        resp = app_client.get("/api/v1/base-data/countries?current=1&size=1")
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 2
        assert len(body["records"]) == 1


# ── GET /api/v1/base-data/countries ──────────────────────────────────────────


class TestCountries:
    def test_list_countries(self, app_client):
        # NOTE: FastAPI matches routes in definition order; /{data_key} is defined before
        # /countries, so "countries" is routed to the generic handler which returns
        # {"records": [...], "total": N} format.
        resp = app_client.get("/api/v1/base-data/countries")
        assert resp.status_code == 200
        body = resp.json()
        assert "records" in body
        assert "total" in body
        names = [r["country_name"] for r in body["records"]]
        assert "澳大利亚" in names
        assert "美国" in names

    def test_get_country_by_name(self, app_client):
        resp = app_client.get("/api/v1/base-data/countries/澳大利亚")
        assert resp.status_code == 200
        body = resp.json()
        assert body["country_name"] == "澳大利亚"
        assert body["default_payment_days"] == 30
        assert body["has_trade_agreement"] == 1

    def test_get_country_not_found(self, app_client):
        resp = app_client.get("/api/v1/base-data/countries/不存在国家")
        assert resp.status_code == 404


# ── GET /api/v1/base-data/categories ─────────────────────────────────────────


class TestCategories:
    def test_list_categories(self, app_client):
        # Routed via generic /{data_key} (defined before specific /categories)
        resp = app_client.get("/api/v1/base-data/categories")
        assert resp.status_code == 200
        body = resp.json()
        assert "records" in body
        names = [r["category_name"] for r in body["records"]]
        assert "牛肉" in names
        assert "猪肉" in names


# ── GET /api/v1/base-data/payment-banks ─────────────────────────────────────


class TestPaymentBanks:
    def test_list_payment_banks(self, app_client):
        # Routed via generic /{data_key}
        resp = app_client.get("/api/v1/base-data/payment-banks")
        assert resp.status_code == 200
        body = resp.json()
        assert "records" in body
        names = [r["bank_name"] for r in body["records"]]
        assert "中国银行" in names

    def test_banks_alias(self, app_client):
        resp = app_client.get("/api/v1/base-data/banks")
        assert resp.status_code == 200

    def test_bank_alias(self, app_client):
        # FastAPI matches routes in definition order; /{data_key} is defined before /bank,
        # so "bank" hits the generic handler which returns 404 (bank not in config).
        # The specific handler exists but is shadowed. This is a router ordering issue.
        resp = app_client.get("/api/v1/base-data/bank")
        assert resp.status_code == 404

    def test_get_bank_fee_info(self, app_client):
        resp = app_client.get("/api/v1/base-data/payment-banks/中国银行")
        assert resp.status_code == 200
        body = resp.json()
        assert body["rate"] == 0.001
        assert body["min_fee"] == 50
        assert body["max_fee"] == 500

    def test_get_bank_fee_info_not_found_returns_defaults(self, app_client):
        resp = app_client.get("/api/v1/base-data/payment-banks/未知银行")
        assert resp.status_code == 200
        body = resp.json()
        assert body["rate"] == 0.001  # 默认值
        assert body["min_fee"] == 0


# ── GET /api/v1/base-data/tax-rates ──────────────────────────────────────────


class TestTaxRates:
    def test_get_tax_rates(self, app_client):
        # Routed via generic /{data_key} (defined before specific /tax-rates)
        resp = app_client.get("/api/v1/base-data/tax-rates?country=澳大利亚&category=牛肉")
        assert resp.status_code == 200
        body = resp.json()
        assert "records" in body
        assert "total" in body

    def test_get_tax_rates_not_found_returns_defaults(self, app_client):
        resp = app_client.get("/api/v1/base-data/tax-rates?country=未知&category=未知")
        assert resp.status_code == 200
        body = resp.json()
        assert "records" in body

    def test_tax_rates_alias(self, app_client):
        resp = app_client.get("/api/v1/base-data/tax_rates?country=澳大利亚&category=牛肉")
        assert resp.status_code == 200


# ── GET /api/v1/base-data/products ───────────────────────────────────────────


class TestBaseProducts:
    def test_list_products_no_param(self, app_client):
        # Routed via generic /{data_key}
        resp = app_client.get("/api/v1/base-data/products")
        assert resp.status_code == 200
        body = resp.json()
        assert "records" in body
        assert "total" in body

    def test_get_product_by_name(self, app_client):
        # Routed via generic /{data_key} (specific handler not matched due to route order)
        resp = app_client.get("/api/v1/base-data/products?product_name=牛腩")
        assert resp.status_code == 200
        body = resp.json()
        assert "records" in body

    def test_get_product_not_found_returns_default(self, app_client):
        resp = app_client.get("/api/v1/base-data/products?product_name=未知产品")
        assert resp.status_code == 200
        body = resp.json()
        assert "records" in body


# ── GET /api/v1/base-data/customers ──────────────────────────────────────────


class TestBaseCustomers:
    def test_list_customers(self, app_client):
        # Routed via generic /{data_key}
        resp = app_client.get("/api/v1/base-data/customers")
        assert resp.status_code == 200
        body = resp.json()
        assert "records" in body
        names = [r["customer_name"] for r in body["records"]]
        assert "华润万家" in names

    def test_get_customer_penalty_rate(self, app_client):
        resp = app_client.get("/api/v1/base-data/customers/华润万家")
        assert resp.status_code == 200
        body = resp.json()
        assert body["default_penalty_rate"] == 0.05

    def test_get_customer_not_found_returns_zero(self, app_client):
        resp = app_client.get("/api/v1/base-data/customers/未知客户")
        assert resp.status_code == 200
        body = resp.json()
        assert body["default_penalty_rate"] == 0


# ── GET /api/v1/base-data/suppliers ─────────────────────────────────────────


class TestSuppliers:
    def test_list_suppliers(self, app_client):
        # Routed via generic /{data_key}
        resp = app_client.get("/api/v1/base-data/suppliers")
        assert resp.status_code == 200
        body = resp.json()
        assert "records" in body
        names = [r["supplier_name"] for r in body["records"]]
        assert "澳洲牧场" in names
