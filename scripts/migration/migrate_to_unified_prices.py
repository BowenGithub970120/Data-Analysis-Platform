import hashlib
import os
import sqlite3

# 路径配置
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

MOOKET_DB = os.path.join(ROOT_DIR, "data", "crawler", "mooket_products.db")
BEEFO_DB = os.path.join(ROOT_DIR, "data", "crawler", "beeftochina_prices.db")
NEW_DB = os.path.join(ROOT_DIR, "data", "app", "market_prices.db")


def create_new_db():
    if os.path.exists(NEW_DB):
        os.remove(NEW_DB)

    conn = sqlite3.connect(NEW_DB)
    conn.execute("PRAGMA journal_mode=WAL")

    # 创建 products 表
    conn.execute("""
        CREATE TABLE products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku_code TEXT NOT NULL UNIQUE,
            data_source TEXT NOT NULL,
            product_category TEXT,
            origin TEXT NOT NULL,
            feeding_mode TEXT,
            product_name TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)
    conn.execute("CREATE INDEX idx_products_data_source ON products(data_source)")
    conn.execute("CREATE INDEX idx_products_category ON products(product_category)")
    conn.execute("CREATE INDEX idx_products_origin ON products(origin)")

    # 创建 prices 表
    conn.execute("""
        CREATE TABLE prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku_code TEXT NOT NULL,
            factory_code TEXT,
            date TEXT NOT NULL,
            supply_type TEXT,
            price_type TEXT,
            price REAL,
            change_value REAL,
            change_ratio REAL,
            compare_date TEXT,
            currency_type TEXT DEFAULT 'CNY',
            grade TEXT,
            created_at TEXT NOT NULL
        )
    """)
    conn.execute("CREATE INDEX idx_prices_sku_code ON prices(sku_code)")
    conn.execute("CREATE INDEX idx_prices_date ON prices(date)")
    conn.execute("CREATE INDEX idx_prices_supply_type ON prices(supply_type)")

    # 创建 mooket_macro_data 表
    conn.execute("""
        CREATE TABLE mooket_macro_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            factor_name TEXT NOT NULL,
            category_path TEXT NOT NULL,
            product_category TEXT,
            date TEXT NOT NULL,
            metric_value REAL,
            unit TEXT,
            price_type TEXT,
            change_value REAL,
            change_ratio REAL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)
    conn.execute("CREATE INDEX idx_macro_factor ON mooket_macro_data(factor_name)")
    conn.execute("CREATE INDEX idx_macro_date ON mooket_macro_data(date)")

    conn.commit()
    return conn


def migrate_mooket(new_conn):
    if not os.path.exists(MOOKET_DB):
        print(f"Mooket DB not found: {MOOKET_DB}")
        return

    print("Migrating Mooket data...")
    old_conn = sqlite3.connect(MOOKET_DB)

    # 迁移 products
    products = old_conn.execute(
        "SELECT sku_code, product_category, origin, feeding_mode, product_name, created_at, updated_at FROM products"
    ).fetchall()
    new_conn.executemany(
        """
        INSERT INTO products (sku_code, data_source, product_category, origin, feeding_mode, product_name, created_at, updated_at)
        VALUES (?, '牧集数据', ?, ?, ?, ?, ?, ?)
    """,
        products,
    )
    print(f"  Inserted {len(products)} products from Mooket.")

    # 迁移 prices
    prices = old_conn.execute(
        "SELECT sku_code, factory_code, date, price_type, spot_price, change_value, change_ratio, compare_date, created_at FROM prices"
    ).fetchall()
    # 映射: supply_type='现货', price=spot_price, currency_type='CNY', grade=NULL
    new_prices = []
    for p in prices:
        new_prices.append((p[0], p[1], p[2], "现货", p[3], p[4], p[5], p[6], p[7], "CNY", None, p[8]))

    new_conn.executemany(
        """
        INSERT INTO prices (sku_code, factory_code, date, supply_type, price_type, price, change_value, change_ratio, compare_date, currency_type, grade, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """,
        new_prices,
    )
    print(f"  Inserted {len(new_prices)} prices from Mooket.")

    # 迁移 macro data
    try:
        macros = old_conn.execute(
            "SELECT factor_name, category_path, product_category, date, metric_value, unit, price_type, change_value, change_ratio, created_at, updated_at FROM mooket_macro_data"
        ).fetchall()
        new_conn.executemany(
            """
            INSERT INTO mooket_macro_data (factor_name, category_path, product_category, date, metric_value, unit, price_type, change_value, change_ratio, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            macros,
        )
        print(f"  Inserted {len(macros)} macro data from Mooket.")
    except sqlite3.OperationalError:
        print("  No mooket_macro_data table found in Mooket DB.")

    old_conn.close()
    new_conn.commit()


def migrate_beefo(new_conn):
    if not os.path.exists(BEEFO_DB):
        print(f"Beefo DB not found: {BEEFO_DB}")
        return

    print("Migrating BeefToChina data...")
    old_conn = sqlite3.connect(BEEFO_DB)

    # 必孚数据只有 prices 表: 供货类型, 产地, 部位, 厂号, 价格, 等级, 更新时间, 饲养方式, 货币类型
    rows = old_conn.execute(
        "SELECT 供货类型, 产地, 部位, 厂号, 价格, 等级, 更新时间, 饲养方式, 货币类型 FROM prices"
    ).fetchall()

    products_dict = {}  # sku_code -> tuple
    new_prices = []

    for row in rows:
        supply_type, origin, part, factory_code, price, grade, updated_at, feeding_mode, currency_type = row

        # 处理 None 值
        origin = origin or ""
        part = part or ""
        feeding_mode = feeding_mode or ""

        # 生成虚拟 SKU (不包含厂号，因为厂号属于 price 维度)
        raw_str = f"必孚数据|{origin}|{part}|{feeding_mode}"
        sku_code = "BTC_" + hashlib.md5(raw_str.encode("utf-8")).hexdigest()[:12].upper()

        if sku_code not in products_dict:
            # 默认分类为 '牛产品'
            products_dict[sku_code] = (
                sku_code,
                "必孚数据",
                "牛产品",
                origin,
                feeding_mode,
                part,
                updated_at,
                updated_at,
            )

        new_prices.append(
            (
                sku_code,
                factory_code,
                updated_at,
                supply_type,
                None,
                price,
                None,
                None,
                None,
                currency_type,
                grade,
                updated_at,
            )
        )

    # 插入 products
    new_conn.executemany(
        """
        INSERT OR IGNORE INTO products (sku_code, data_source, product_category, origin, feeding_mode, product_name, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """,
        list(products_dict.values()),
    )
    print(f"  Inserted {len(products_dict)} unique products from BeefToChina.")

    # 插入 prices
    new_conn.executemany(
        """
        INSERT INTO prices (sku_code, factory_code, date, supply_type, price_type, price, change_value, change_ratio, compare_date, currency_type, grade, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """,
        new_prices,
    )
    print(f"  Inserted {len(new_prices)} prices from BeefToChina.")

    old_conn.close()
    new_conn.commit()


if __name__ == "__main__":
    print("Starting migration...")
    new_conn = create_new_db()
    migrate_mooket(new_conn)
    migrate_beefo(new_conn)
    new_conn.close()
    print("Migration completed successfully.")
    print(f"New database created at: {NEW_DB}")
