#!/usr/bin/env python3
"""
牛小号 CSV 数据导入脚本
将 cokuai-crawler/data/all.csv 导入 market_prices.db
data_source = "牛小号"，增量填充（不覆盖已有数据）
"""
import csv
import hashlib
import sqlite3
import sys
import os
from datetime import datetime
from pathlib import Path

# Windows 控制台 UTF-8 输出兼容
if sys.platform == "win32":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

# ── 路径配置 ─────────────────────────────────────────────
CSV_PATH = Path(r"C:\Users\Scarcity\Desktop\cokuai-crawler\data\all.csv")
DB_PATH = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\database\data\market_prices.db")
DATA_SOURCE = "牛小号"
YEAR = 2026

# ── sku_code 生成（与爬虫逻辑一致） ─────────────────────
def generate_sku(origin: str, product_name: str, feeding_mode: str) -> str:
    """生成语义化 sku_code，与爬虫 _generate_sku 保持一致"""
    key = f"{DATA_SOURCE}:{origin}:{product_name}:{feeding_mode}"
    h = hashlib.md5(key.encode("utf-8")).hexdigest()[:12].upper()
    return f"NIUXIAOHAO_{h}"

# ── 日期转换 ─────────────────────────────────────────────
def parse_date(date_str: str) -> str:
    """
    将 "06月23日" 转为 "2026-06-23"
    """
    try:
        dt = datetime.strptime(f"{YEAR}年{date_str}", "%Y年%m月%d日")
        return dt.strftime("%Y-%m-%d")
    except Exception:
        # 容错：如果格式不对，尝试直接截断
        print(f"  ⚠ 日期解析失败: {date_str}")
        return date_str

# ── 主导入逻辑 ────────────────────────────────────────────
def main():
    if not CSV_PATH.exists():
        print(f"❌ CSV 文件不存在: {CSV_PATH}")
        sys.exit(1)
    if not DB_PATH.exists():
        print(f"❌ 数据库不存在: {DB_PATH}")
        sys.exit(1)

    # 读取 CSV
    print(f"📖 读取 CSV: {CSV_PATH.name}")
    with open(CSV_PATH, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    print(f"   共 {len(rows)} 条记录")

    # 连接数据库
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 预处理：收集所有产品，批量 upsert
    # 用 (origin, product_name, feeding_mode) 去重产品
    product_keys = {}   # (origin, product_name, feeding_mode) -> sku_code
    price_rows = []     # 待插入的价格记录

    print("🔍 预处理：解析产品与价格记录...")
    for i, row in enumerate(rows):
        # 清洗字段
        origin         = (row.get("产地") or "-").strip()
        product_name   = (row.get("产品名称") or "-").strip()
        feeding_mode   = (row.get("饲养方式") or "-").strip()
        product_cat    = (row.get("产品分类") or "-").strip()
        date_raw       = (row.get("日期") or "").strip()
        factory_code   = (row.get("厂号") or "").strip().lstrip("\t")
        grade          = (row.get("等级") or "-").strip()
        warehouse      = (row.get("仓库") or "").strip()
        price_raw      = (row.get("价格") or "").strip()
        supply_type    = (row.get("供货类型") or "").strip()

        # 跳过无效行
        if not price_raw or not factory_code:
            continue

        # 日期
        date_str = parse_date(date_raw)

        # 价格
        try:
            price_val = float(price_raw)
        except (ValueError, TypeError):
            print(f"  ⚠ 价格解析失败 row={i+1}: {price_raw}")
            continue

        # grade: "-" → None
        grade = None if grade == "-" else grade

        # 产品 key
        pkey = (origin, product_name, feeding_mode)
        if pkey not in product_keys:
            sku = generate_sku(origin, product_name, feeding_mode)
            product_keys[pkey] = {
                "sku_code": sku,
                "data_source": DATA_SOURCE,
                "product_category": product_cat,
                "origin": origin,
                "feeding_mode": feeding_mode,
                "product_name": product_name,
            }

        sku_code = product_keys[pkey]["sku_code"]
        price_rows.append({
            "sku_code": sku_code,
            "factory_code": factory_code,
            "date": date_str,
            "supply_type": supply_type or None,
            "price_type": "报盘价",
            "price": price_val,
            "currency_type": "CNY",
            "grade": grade,
            "warehouse": warehouse or None,
            "created_at": now,
        })

    print(f"   产品数: {len(product_keys)}")
    print(f"   价格记录数: {len(price_rows)}")

    # ── 1. 插入/更新 products 表 ────────────────────────
    print(f"\n📦 写入 products 表 (data_source='{DATA_SOURCE}')...")
    product_insert = 0
    product_update = 0

    for pkey, pdata in product_keys.items():
        # 检查是否已存在（同 data_source + sku_code）
        existing = conn.execute(
            "SELECT id, product_category, origin, feeding_mode, product_name "
            "FROM products WHERE sku_code=? AND data_source=?",
            (pdata["sku_code"], DATA_SOURCE)
        ).fetchone()

        if existing is None:
            # 插入新产品
            conn.execute(
                "INSERT INTO products "
                "(sku_code, data_source, product_category, origin, "
                "feeding_mode, product_name, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    pdata["sku_code"],
                    DATA_SOURCE,
                    pdata["product_category"],
                    pdata["origin"],
                    pdata["feeding_mode"],
                    pdata["product_name"],
                    now,
                    now,
                ),
            )
            product_insert += 1
        else:
            # 已存在，跳过（增量填充，不覆盖）
            pass

    conn.commit()
    print(f"   ✅ 新产品插入: {product_insert} 条")
    print(f"   ⏭ 已存在跳过: {len(product_keys) - product_insert} 条")

    # ── 2. 插入 prices 表（增量去重） ─────────────────
    print(f"\n💰 写入 prices 表（增量去重）...")
    price_insert = 0
    price_skip = 0

    for i, prec in enumerate(price_rows):
        # 去重检查：同 sku + 厂号 + 日期 + price_type + warehouse + grade + price
        existing = conn.execute(
            "SELECT id FROM prices "
            "WHERE sku_code=? AND factory_code=? AND date=? "
            "  AND price_type=? AND COALESCE(warehouse,'')=COALESCE(?,'') "
            "  AND COALESCE(grade,'')=COALESCE(?,'') "
            "  AND ABS(price - ?) < 0.01",
            (
                prec["sku_code"],
                prec["factory_code"],
                prec["date"],
                prec["price_type"],
                prec["warehouse"],
                prec["grade"],
                prec["price"],
            ),
        ).fetchone()

        if existing:
            price_skip += 1
            continue

        conn.execute(
            "INSERT INTO prices "
            "(sku_code, factory_code, date, supply_type, "
            "price_type, price, currency_type, grade, warehouse, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                prec["sku_code"],
                prec["factory_code"],
                prec["date"],
                prec["supply_type"],
                prec["price_type"],
                prec["price"],
                prec["currency_type"],
                prec["grade"],
                prec["warehouse"],
                prec["created_at"],
            ),
        )
        price_insert += 1

        # 每 1000 条 commit 一次
        if price_insert % 1000 == 0:
            conn.commit()
            print(f"   已插入 {price_insert} 条...")

    conn.commit()

    print(f"   ✅ 新价格插入: {price_insert} 条")
    print(f"   ⏭ 去重跳过: {price_skip} 条")

    # ── 3. 最终统计 ─────────────────────────────────────
    print(f"\n{'='*50}")
    print(f"📊 导入统计 (data_source='{DATA_SOURCE}')")
    print(f"{'='*50}")

    total_products = conn.execute(
        "SELECT COUNT(*) FROM products WHERE data_source=?", (DATA_SOURCE,)
    ).fetchone()[0]

    total_prices = conn.execute(
        "SELECT COUNT(*) FROM prices p "
        "JOIN products pr ON p.sku_code=pr.sku_code "
        "WHERE pr.data_source=?", (DATA_SOURCE,)
    ).fetchone()[0]

    # 按日期统计
    print(f"\n  产品数: {total_products}")
    print(f"  价格记录数: {total_prices}")
    print(f"\n  按日期分布:")
    for row in conn.execute(
        "SELECT date, COUNT(*) as cnt "
        "FROM prices p "
        "JOIN products pr ON p.sku_code=pr.sku_code "
        "WHERE pr.data_source=? "
        "GROUP BY date ORDER BY date",
        (DATA_SOURCE,),
    ):
        print(f"    {row[0]}: {row[1]} 条")

    # 所有 data_source 概览
    print(f"\n  数据库总览 (所有数据源):")
    for row in conn.execute(
        "SELECT data_source, COUNT(DISTINCT p.sku_code) as products, COUNT(p.id) as prices "
        "FROM products pr "
        "LEFT JOIN prices p ON pr.sku_code=p.sku_code "
        "GROUP BY pr.data_source"
    ):
        print(f"    {row[0]}: {row[1]} 产品, {row[2]} 价格")

    conn.close()
    print(f"\n✅ 导入完成！")


if __name__ == "__main__":
    main()
