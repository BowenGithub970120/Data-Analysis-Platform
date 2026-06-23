"""将酷快 Excel 数据导入 wechat_miniapp.db，每种价位一行"""

import json
import os
import sqlite3

import openpyxl

EXCEL_PATH = r"C:\Users\Scarcity\Desktop\json-excel_1781840501628.xlsx"
DB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "database", "data")
DB_PATH = os.path.join(DB_DIR, "wechat_miniapp.db")
SOURCE_URL = "https://admin.cokuai.com/api/minipro/list"


def import_data():
    wb = openpyxl.load_workbook(EXCEL_PATH)
    ws = wb.active
    headers = [ws.cell(1, c).value for c in range(1, ws.max_column + 1)]
    print(f"Excel: {ws.max_row - 1} 行数据, 列: {headers}")

    conn = sqlite3.connect(DB_PATH)
    total = 0
    skipped = 0

    for row_idx in range(2, ws.max_row + 1):
        raw = {headers[c]: ws.cell(row_idx, c + 1).value for c in range(len(headers))}

        avg = _safe_float(raw.get("average"))
        lo = _safe_float(raw.get("lowest"))
        hi = _safe_float(raw.get("highest"))
        release = raw.get("releaseTime", "")

        published = _fix_date(release)
        base = {
            "source_miniapp": "cokuai",
            "product_name": raw.get("fullSpec", "") or f"{raw.get('factoryNumber', '')}{raw.get('category', '')}",
            "product_category": raw.get("category", ""),
            "origin": raw.get("country", ""),
            "part": raw.get("factoryNumber", ""),
            "price_unit": "",
            "quantity": str(raw.get("quantity") or ""),
            "quantity_unit": "",
            "published_date": published,
            "article_url": SOURCE_URL,
            "article_title": "",
            "raw_data": json.dumps(raw, ensure_ascii=False),
        }

        # 每种价位一行
        rows_to_insert = []
        if avg is not None:
            rows_to_insert.append({**base, "price": avg, "price_type": "均价"})
        if lo is not None and lo != avg:
            rows_to_insert.append({**base, "price": lo, "price_type": "最低价"})
        if hi is not None and hi != avg:
            rows_to_insert.append({**base, "price": hi, "price_type": "最高价"})

        for r in rows_to_insert:
            try:
                conn.execute(
                    """INSERT OR IGNORE INTO wechat_miniapp_prices
                    (source_miniapp, product_name, product_category, origin, part,
                     price, price_unit, price_type, quantity, quantity_unit,
                     published_date, article_url, article_title, raw_data)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        r["source_miniapp"],
                        r["product_name"],
                        r["product_category"],
                        r["origin"],
                        r["part"],
                        r["price"],
                        r["price_unit"],
                        r["price_type"],
                        r["quantity"],
                        r["quantity_unit"],
                        r["published_date"],
                        r["article_url"],
                        r["article_title"],
                        r["raw_data"],
                    ),
                )
                if conn.total_changes > total:
                    total += 1
                else:
                    skipped += 1
            except Exception as e:
                print(f"  插入失败 row={row_idx}: {e}")

        if row_idx % 100 == 0:
            print(f"  进度: {row_idx - 1}/{ws.max_row - 1}")

    conn.commit()
    conn.close()
    print(f"\n完成: 写入 {total} 行, 跳过 {skipped} 行 (重复)")
    print(f"DB: {DB_PATH}")


def _safe_float(val):
    if val is None:
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def _fix_date(release_time):
    if not release_time or "-" not in str(release_time):
        return str(release_time)
    try:
        from datetime import datetime

        month, day = str(release_time).split("-")
        year = datetime.now().year
        return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
    except ValueError:
        return str(release_time)


if __name__ == "__main__":
    import_data()
