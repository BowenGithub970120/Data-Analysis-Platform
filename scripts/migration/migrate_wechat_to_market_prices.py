import hashlib
import os
import sqlite3
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MARKET_DB_PATH = str(PROJECT_ROOT / "data" / "app" / "market_prices.db")
WECHAT_DB_PATH = str(PROJECT_ROOT / "data" / "crawler" / "wechat_miniapp.db")


def migrate_data():
    if not os.path.exists(WECHAT_DB_PATH):
        print(f"Wechat DB not found at {WECHAT_DB_PATH}")
        return

    market_conn = sqlite3.connect(MARKET_DB_PATH)
    wechat_conn = sqlite3.connect(WECHAT_DB_PATH)

    market_cursor = market_conn.cursor()
    wechat_cursor = wechat_conn.cursor()

    wechat_cursor.execute("SELECT * FROM wechat_miniapp_prices")
    rows = wechat_cursor.fetchall()

    wechat_columns = [description[0] for description in wechat_cursor.description]

    success_count = 0
    error_count = 0

    for row in rows:
        row_dict = dict(zip(wechat_columns, row, strict=False))

        source_miniapp = row_dict.get("source_miniapp", "")
        data_source = (
            "酷快" if source_miniapp == "cokuai" else "阿巴圭" if source_miniapp == "abagui" else source_miniapp
        )

        date = row_dict.get("published_date", "")

        product_category = ""
        product_name = ""

        if source_miniapp == "abagui":
            article_title = row_dict.get("article_title", "")
            if article_title and " - " in article_title:
                product_category = article_title.split(" - ")[0]
            else:
                pos = row_dict.get("product_category", "")
                if "羊" in pos:
                    product_category = "羊产品"
                elif "猪" in pos:
                    product_category = "猪产品"
                else:
                    product_category = "牛产品"
            product_name = row_dict.get("product_category", "")
        else:
            product_category = "牛产品"
            product_name = row_dict.get("product_name", "")

        factory_code = row_dict.get("part", "")
        origin = row_dict.get("origin", "")

        raw_price = row_dict.get("price")
        price = None
        if raw_price is not None:
            if source_miniapp == "cokuai":
                price = float(raw_price) * 1000
            else:
                price = float(raw_price)

        currency_type = "RMB"
        feeding_mode = row_dict.get("feeding_mode", "")
        price_type = row_dict.get("price_type", "")

        spec = row_dict.get("spec", "")
        warehouse = row_dict.get("warehouse", "")

        quantity_val = row_dict.get("quantity", "")
        quantity_unit = row_dict.get("quantity_unit", "")
        quantity = f"{quantity_val} {quantity_unit}".strip() if quantity_val else ""

        created_at = row_dict.get("created_at", datetime.now().isoformat())

        # Generate sku_code
        raw_str = f"{data_source}|{origin}|{product_name}|{feeding_mode}"
        sku_code = "WX_" + hashlib.md5(raw_str.encode("utf-8")).hexdigest()[:12].upper()

        try:
            # Insert into products
            market_cursor.execute(
                """
                INSERT OR IGNORE INTO products (
                    sku_code, data_source, product_category, origin, feeding_mode, product_name, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (sku_code, data_source, product_category, origin, feeding_mode, product_name, created_at, created_at),
            )

            # Insert into prices
            market_cursor.execute(
                """
                INSERT INTO prices (
                    sku_code, factory_code, date, supply_type, price_type, price, currency_type, 
                    grade, created_at, spec, warehouse, quantity
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    sku_code,
                    factory_code,
                    date,
                    "",
                    price_type,
                    price,
                    currency_type,
                    "",
                    created_at,
                    spec,
                    warehouse,
                    quantity,
                ),
            )
            success_count += 1
        except Exception as e:
            print(f"Error inserting row: {e}")
            error_count += 1

    market_conn.commit()
    market_conn.close()
    wechat_conn.close()

    print(f"Migration completed. Success: {success_count}, Errors: {error_count}")


if __name__ == "__main__":
    migrate_data()
