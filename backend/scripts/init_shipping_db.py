"""
海运运价模块数据库初始化脚本

功能：
1. 创建 shipping_freight.db 数据库文件
2. 创建 3 张表（shipping_routes / shipping_prices / shipping_crawl_logs）
3. 插入所有数据源的初始航线记录

用法：
    python backend/scripts/init_shipping_db.py
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

# 确保项目根目录在 sys.path 中
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from sqlalchemy import create_engine, text

import backend.db.models.shipping.shipping_crawl_log  # noqa: F401
import backend.db.models.shipping.shipping_price  # noqa: F401

# 导入 ORM 模型以确保它们被注册到 Base.metadata
import backend.db.models.shipping.shipping_route  # noqa: F401
from backend.core.config import settings
from backend.db.base import Base

# ──────────────────────────────────────────────────────────────────────────────
# 初始航线数据定义
# ──────────────────────────────────────────────────────────────────────────────

_INITIAL_ROUTES: list[dict] = [
    # ── CICFI（4条） ──
    {
        "route_code": "CICFI_SAM",
        "route_name": "南美航线",
        "source": "CICFI",
        "origin_region": "South_America_East",
        "origin_countries": json.dumps(["Brazil", "Argentina", "Uruguay"]),
        "destination": "China",
        "unit": "index_points",
    },
    {
        "route_code": "CICFI_AUS",
        "route_name": "澳新航线",
        "source": "CICFI",
        "origin_region": "Oceania",
        "origin_countries": json.dumps(["Australia", "New_Zealand"]),
        "destination": "China",
        "unit": "index_points",
    },
    {
        "route_code": "CICFI_USW",
        "route_name": "美西航线",
        "source": "CICFI",
        "origin_region": "North_America_West",
        "origin_countries": json.dumps(["United_States"]),
        "destination": "China",
        "unit": "index_points",
    },
    {
        "route_code": "CICFI_USE",
        "route_name": "美东航线",
        "source": "CICFI",
        "origin_region": "North_America_East",
        "origin_countries": json.dumps(["United_States", "Canada"]),
        "destination": "China",
        "unit": "index_points",
    },
    # ── XSI-C（2条） ──
    {
        "route_code": "XSIC_FE_ECSA",
        "route_name": "远东→南美东岸",
        "source": "XSIC",
        "origin_region": "East_Asia",
        "origin_countries": json.dumps(["China"]),
        "destination": "South_America_East",
        "unit": "usd_per_feu",
    },
    {
        "route_code": "XSIC_USWC_FE",
        "route_name": "美国西岸→远东",
        "source": "XSIC",
        "origin_region": "North_America_West",
        "origin_countries": json.dumps(["United_States"]),
        "destination": "East_Asia",
        "unit": "usd_per_feu",
    },
    # ── FBX（2条） ──
    {
        "route_code": "FBX02",
        "route_name": "美西→中国",
        "source": "FBX",
        "origin_region": "North_America_West",
        "origin_countries": json.dumps(["United_States"]),
        "destination": "China",
        "unit": "usd_per_feu",
    },
    {
        "route_code": "FBX04",
        "route_name": "美东→中国",
        "source": "FBX",
        "origin_region": "North_America_East",
        "origin_countries": json.dumps(["United_States", "Canada"]),
        "destination": "China",
        "unit": "usd_per_feu",
    },
    # ── SCFI（16条） ──
    {
        "route_code": "SCFI_COMP",
        "route_name": "SCFI综合指数",
        "source": "SCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "Global",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_EUR",
        "route_name": "欧洲基本港（出口）",
        "source": "SCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "Europe_North",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_MED",
        "route_name": "地中海基本港（出口）",
        "source": "SCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "Mediterranean",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_USW",
        "route_name": "美西基本港（出口）",
        "source": "SCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "US_West_Coast",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_USE",
        "route_name": "美东基本港（出口）",
        "source": "SCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "US_East_Coast",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_PG",
        "route_name": "波斯湾（出口）",
        "source": "SCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "Persian_Gulf",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_ANZ",
        "route_name": "澳新（出口）",
        "source": "SCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "Australia_New_Zealand",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_SAF",
        "route_name": "南非（出口）",
        "source": "SCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "South_Africa",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_SAM",
        "route_name": "南美（桑托斯）（出口）",
        "source": "SCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "South_America_East",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_WAF",
        "route_name": "西非（出口）",
        "source": "SCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "West_Africa",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_JPN_KOR",
        "route_name": "日本关西/韩国（出口）",
        "source": "SCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "Japan_Korea",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_SEA",
        "route_name": "东南亚（出口）",
        "source": "SCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "Southeast_Asia",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_KOR",
        "route_name": "韩国（出口）",
        "source": "SCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "Korea",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_TAIWAN",
        "route_name": "台湾（出口）",
        "source": "SCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "Taiwan",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_HKG",
        "route_name": "香港（出口）",
        "source": "SCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "Hong_Kong",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_EAST_AFR",
        "route_name": "东非（出口）",
        "source": "SCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "East_Africa",
        "unit": "USD",
    },
    # ── CCFI（13条） ──
    {
        "route_code": "CCFI_COMP",
        "route_name": "CCFI综合指数",
        "source": "CCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_EUR",
        "route_name": "欧洲航线（出口）",
        "source": "CCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "Europe_North",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_MED",
        "route_name": "地中海航线（出口）",
        "source": "CCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "Mediterranean",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_USW",
        "route_name": "美西航线（出口）",
        "source": "CCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "US_West_Coast",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_USE",
        "route_name": "美东航线（出口）",
        "source": "CCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "US_East_Coast",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_PG",
        "route_name": "波斯湾/红海航线（出口）",
        "source": "CCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "Persian_Gulf",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_ANZ",
        "route_name": "澳新航线（出口）",
        "source": "CCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "Australia_New_Zealand",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_SAF",
        "route_name": "南非航线（出口）",
        "source": "CCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "South_Africa",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_SAM",
        "route_name": "南美航线（出口）",
        "source": "CCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "South_America_East",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_WA_EA",
        "route_name": "东西非航线（出口）",
        "source": "CCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "West_Africa",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_JPN",
        "route_name": "日本航线（出口）",
        "source": "CCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "Japan_Korea",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_SEA",
        "route_name": "东南亚航线（出口）",
        "source": "CCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "Southeast_Asia",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_KOR",
        "route_name": "韩国航线（出口）",
        "source": "CCFI",
        "origin_region": "China",
        "origin_countries": json.dumps(["China"]),
        "destination": "Korea",
        "unit": "index_points",
    },
    # ── Signal Ocean（2条） ──
    {
        "route_code": "SIGNAL_C3",
        "route_name": "C3 巴西图巴朗→青岛",
        "source": "SIGNAL_OCEAN",
        "origin_region": "Brazil",
        "origin_countries": json.dumps(["Brazil"]),
        "destination": "China_Qingdao",
        "unit": "USD/ton",
    },
    {
        "route_code": "SIGNAL_C5",
        "route_name": "C5 西澳→青岛",
        "source": "SIGNAL_OCEAN",
        "origin_region": "Australia_West",
        "origin_countries": json.dumps(["Australia"]),
        "destination": "China_Qingdao",
        "unit": "USD/ton",
    },
    # ── Compass Maritime（7条） ──
    {
        "route_code": "COMPASS_BDI",
        "route_name": "波罗的海干散货指数",
        "source": "COMPASS_MARITIME",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "COMPASS_BCI",
        "route_name": "好望角型指数",
        "source": "COMPASS_MARITIME",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "COMPASS_BPI",
        "route_name": "巴拿马型指数",
        "source": "COMPASS_MARITIME",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "COMPASS_BSI",
        "route_name": "超灵便型指数",
        "source": "COMPASS_MARITIME",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "COMPASS_BHSI",
        "route_name": "灵便型指数",
        "source": "COMPASS_MARITIME",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "COMPASS_BDTI",
        "route_name": "波罗的海原油油轮指数",
        "source": "COMPASS_MARITIME",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "COMPASS_BCTI",
        "route_name": "波罗的海成品油油轮指数",
        "source": "COMPASS_MARITIME",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
    # ── New ConTex（6条） ──
    {
        "route_code": "CONTEX_1100",
        "route_name": "1100 TEU 租船费率",
        "source": "NEW_CONTEX",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "USD/day",
    },
    {
        "route_code": "CONTEX_1700",
        "route_name": "1700 TEU 租船费率",
        "source": "NEW_CONTEX",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "USD/day",
    },
    {
        "route_code": "CONTEX_2500",
        "route_name": "2500 TEU 租船费率",
        "source": "NEW_CONTEX",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "USD/day",
    },
    {
        "route_code": "CONTEX_2700",
        "route_name": "2700 TEU 租船费率",
        "source": "NEW_CONTEX",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "USD/day",
    },
    {
        "route_code": "CONTEX_3500",
        "route_name": "3500 TEU 租船费率",
        "source": "NEW_CONTEX",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "USD/day",
    },
    {
        "route_code": "CONTEX_4250",
        "route_name": "4250 TEU 租船费率",
        "source": "NEW_CONTEX",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "USD/day",
    },
    # ── HARPEX（9条） ──
    {
        "route_code": "HARPEX_700",
        "route_name": "HARPEX 700 TEU",
        "source": "HARPEX",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "HARPEX_1000",
        "route_name": "HARPEX 1000 TEU",
        "source": "HARPEX",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "HARPEX_1100",
        "route_name": "HARPEX 1100 TEU",
        "source": "HARPEX",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "HARPEX_1700",
        "route_name": "HARPEX 1700 TEU",
        "source": "HARPEX",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "HARPEX_2500",
        "route_name": "HARPEX 2500 TEU",
        "source": "HARPEX",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "HARPEX_2700",
        "route_name": "HARPEX 2700 TEU",
        "source": "HARPEX",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "HARPEX_3500",
        "route_name": "HARPEX 3500 TEU",
        "source": "HARPEX",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "HARPEX_4250",
        "route_name": "HARPEX 4250 TEU",
        "source": "HARPEX",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "HARPEX_8500",
        "route_name": "HARPEX 8500 TEU",
        "source": "HARPEX",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
    # ── BDI（5条） ──
    {
        "route_code": "BDI_IDX",
        "route_name": "波罗的海干散货指数 BDI",
        "source": "BDI",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "BCI_IDX",
        "route_name": "好望角型运价指数 BCI",
        "source": "BDI",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "BPI_IDX",
        "route_name": "巴拿马型运价指数 BPI",
        "source": "BDI",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "BSI_IDX",
        "route_name": "超灵便型运价指数 BSI",
        "source": "BDI",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "BHSI_IDX",
        "route_name": "灵便型运价指数 BHSI",
        "source": "BDI",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
    # ── BDTI（2条） ──
    {
        "route_code": "BDTI_IDX",
        "route_name": "波罗的海原油油轮指数 BDTI",
        "source": "BDTI",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "BCTI_IDX",
        "route_name": "波罗的海成品油油轮指数 BCTI",
        "source": "BDTI",
        "origin_region": "Global",
        "origin_countries": json.dumps([]),
        "destination": "Global",
        "unit": "index_points",
    },
]


# ──────────────────────────────────────────────────────────────────────────────
# 初始化逻辑
# ──────────────────────────────────────────────────────────────────────────────


def ensure_db_dir(db_path: Path) -> None:
    """确保数据库文件所在目录存在。"""
    db_dir = db_path.parent
    if not db_dir.exists():
        db_dir.mkdir(parents=True, exist_ok=True)
        print(f"[INFO] 已创建目录: {db_dir}")


def create_tables(engine) -> int:
    """创建所有表，返回已存在的表数量。

    通过 Base.metadata.create_all() 创建已注册的所有 ORM 表。
    """
    # 先检查数据库中已有哪些表（通过 inspect）
    from sqlalchemy import inspect

    inspector = inspect(engine)
    pre_existing = set(inspector.get_table_names())

    Base.metadata.create_all(engine)

    inspector = inspect(engine)
    post_tables = set(inspector.get_table_names())
    newly_created = post_tables - pre_existing

    print(f"[INFO] 数据库中的表: {sorted(post_tables)}")
    if newly_created:
        print(f"[INFO] 新创建的表: {sorted(newly_created)}")
    else:
        print("[INFO] 所有表已存在，无需新建")

    return len(post_tables)


def insert_routes(engine) -> tuple[int, int]:
    """插入初始航线数据。

    使用 INSERT OR IGNORE 确保幂等性（重复运行不报错、不重复插入）。

    Returns:
        (inserted_count, skipped_count): 新插入的条数、跳过的条数。
    """
    insert_sql = text("""
        INSERT OR IGNORE INTO shipping_routes
            (route_code, route_name, source, origin_region, origin_countries,
             destination, unit, created_at, updated_at)
        VALUES
            (:route_code, :route_name, :source, :origin_region, :origin_countries,
             :destination, :unit, :created_at, :updated_at)
    """)

    inserted = 0
    skipped = 0
    now = datetime.now(timezone.utc)

    with engine.begin() as conn:
        for route in _INITIAL_ROUTES:
            result = conn.execute(
                insert_sql,
                {
                    "route_code": route["route_code"],
                    "route_name": route["route_name"],
                    "source": route["source"],
                    "origin_region": route["origin_region"],
                    "origin_countries": route["origin_countries"],
                    "destination": route["destination"],
                    "unit": route["unit"],
                    "created_at": now,
                    "updated_at": now,
                },
            )
            if result.rowcount and result.rowcount > 0:
                inserted += 1
            else:
                skipped += 1

    return inserted, skipped


def run() -> None:
    """执行数据库初始化主流程。"""
    db_path = settings.DB_PATH_SHIPPING_FREIGHT

    print("=" * 60)
    print("  海运运价模块数据库初始化")
    print("=" * 60)
    print(f"  数据库路径: {db_path}")
    print()

    # 1. 确保目录存在
    ensure_db_dir(db_path)

    # 2. 创建同步 SQLite 引擎
    engine = create_engine(f"sqlite:///{db_path}", echo=False)

    # 3. 创建所有表
    print("[STEP 1] 创建数据库表...")
    table_count = create_tables(engine)
    print(f"  → 共 {table_count} 张表")
    print()

    # 4. 插入航线数据
    print("[STEP 2] 插入初始航线数据...")
    inserted, skipped = insert_routes(engine)
    print(f"  → 新插入: {inserted} 条")
    print(f"  → 已跳过（重复）: {skipped} 条")
    print()

    # 5. 验证
    print("[STEP 3] 验证数据完整性...")
    with engine.connect() as conn:
        total = conn.execute(text("SELECT COUNT(*) FROM shipping_routes")).scalar()
        by_source = conn.execute(
            text("SELECT source, COUNT(*) FROM shipping_routes GROUP BY source ORDER BY source")
        ).fetchall()

    print(f"  → shipping_routes 总记录数: {total}")
    for source, count in by_source:
        print(f"     - {source}: {count} 条")
    print()

    # 6. 摘要
    print("=" * 60)
    print("  初始化完成！")
    print(f"  数据库: {db_path}")
    print(f"  表数量: {table_count}")
    print(f"  航线记录: {total} 条（本次新插入 {inserted} 条）")
    print("=" * 60)

    engine.dispose()


# ──────────────────────────────────────────────────────────────────────────────
# 入口
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    run()
