"""回填 fetch_state 表 —— 为通过外部脚本导入但 adapter 未执行的 DB 补全增量标记。

背景：
    6 个 DB (brazil, canada, fao, new_zealand, uruguay, usa) 有数据但 fetch_state=0 行。
    数据是通过早期 import 脚本导入的，adapter 的增量逻辑从未实际执行。
    本脚本扫描现有数据表并回填 fetch_state 记录，使后续 adapter 运行能正确跳过已导入数据。

用法:
    python data/cattle_global/backfill_fetch_state.py

执行后每个 DB 的 fetch_state 会包含所有已有数据表的标记。
"""

from __future__ import annotations

import logging
import os
import sqlite3
from datetime import datetime
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

DB_DIR = Path(__file__).parent

# 每个 DB 对应的 source 标识和表名前缀/映射
# 格式: { db_filename: { source: str, datasets: { table_name: (dataset, slice_key) } } }
# 如果 datasets 为 None，则自动扫描所有非元数据表
DB_CONFIG: dict[str, dict] = {
    "cattle_brazil.db": {
        "source": "brazil_secex",
        # Brazil 有两个 adapter: secex (table=secex_trade) + cepea (table=cepea_cattle_price)
        # 还有外部导入的表: b3_bgi_futures, cepea_precos, ibge_*, ipea_*
        "dataset_map": {
            "secex_trade": ("secex_brazil", "full"),
            "cepea_cattle_price": ("brazil_cepea", "latest"),
            "cepea_precos": ("brazil_cepea", "latest"),
            "b3_bgi_futures": ("brazil_external", "full"),
            "ibge_slaughter_monthly": ("brazil_external", "full"),
            "ibge_slaughter_state": ("brazil_external", "full"),
        },
        "catch_all_source": "brazil_external",
    },
    "cattle_canada.db": {
        "source": "canada",
        # StatCan adapter uses (SOURCE, str(pid), "full") as fetch_state key
        # Table names map to PIDs
        "dataset_map": {
            "statcan_cattle_inventory": ("canada", "32100130"),
            "statcan_cattle_supply_disp": ("canada", "32100139"),
            "statcan_livestock_value_per_head": ("canada", "32100124"),
            "statcan_farm_product_prices": ("canada", "32100077"),
            "statcan_sheep_supply_disp": ("canada", "32100256"),
            "statcan_crop_acreage": ("canada", "32100143"),
            "statcan_greenhouse_ops": ("canada", "32100150"),
            "statcan_greenhouse_plants": ("canada", "32100160"),
            "statcan_seed_crush": ("canada", "32100203"),
            "statcan_hog_carcass_grades": ("canada", "32100127"),
            "statcan_hog_stats": ("canada", "32100137"),
        },
        "catch_all_source": "canada",
    },
    "cattle_fao.db": {
        "source": "fao",
        "dataset_map": {
            "fao_prices": ("fao", "PP"),
            "fao_production_crops_livestock_e_areacodes": ("fao", "meta_areacodes"),
            "fao_production_crops_livestock_e_elements": ("fao", "meta_elements"),
            "fao_production_crops_livestock_e_flags": ("fao", "meta_flags"),
            "fao_production_crops_livestock_e_itemcodes": ("fao", "meta_itemcodes"),
        },
        "catch_all_source": "fao",
    },
    "cattle_new_zealand.db": {
        "source": "new_zealand",
        # NZ adapter dynamically discovers dataflows; use table name as dataset
        "dataset_map": {
            "nz_livestock": ("new_zealand", "nz_livestock"),
            "nz_weekly_slaughter": ("new_zealand", "nz_weekly_slaughter"),
        },
        "catch_all_source": "new_zealand",
    },
    "cattle_uruguay.db": {
        "source": "uruguay",
        # Uruguay adapter uses (SOURCE, panel_key, "latest") as fetch_state key
        # But external import used different table names
        "dataset_map": {
            "inac_weekly_dressing_dcp3_bdd": ("uruguay", "weekly_dressing"),
            "inac_monthly_slaughter_serie_faena": ("uruguay", "monthly_slaughter"),
            "inac_annual_slaughter_faenaxdpto_1991_al_2000": ("uruguay", "annual_slaughter_1991_2000"),
            "inac_annual_slaughter_faenaxdpto_2001": ("uruguay", "annual_slaughter_2001"),
            "inac_annual_slaughter_faenaxdpto_2002_en_adelante": ("uruguay", "annual_slaughter_2002_plus"),
            "inac_annual_slaughter_tabla_din_mica_1": ("uruguay", "annual_slaughter_mica_1"),
            "inac_annual_slaughter_tabla_din_mica_2": ("uruguay", "annual_slaughter_mica_2"),
            "inac_monthly_slaughter_tabla_din_mica_1": ("uruguay", "monthly_slaughter_mica_1"),
            "inac_monthly_slaughter_tabla_din_mica_2": ("uruguay", "monthly_slaughter_mica_2"),
            "inac_monthly_weights_bovinos": ("uruguay", "monthly_weights"),
            "inac_monthly_weights_tabla_din_mica": ("uruguay", "monthly_weights_mica"),
            "inac_weekly_dressing_grafico": ("uruguay", "weekly_dressing_grafico"),
            "inac_weekly_slaughter_bovinos": ("uruguay", "weekly_slaughter_bovinos"),
            "inac_weekly_slaughter_ovinos": ("uruguay", "weekly_slaughter_ovinos"),
            "inac_exportacion_destino": ("uruguay", "export_destino"),
            "inac_exportacion_evolucion": ("uruguay", "export_evolucion"),
            "inac_exportacion_exportador": ("uruguay", "export_exportador"),
            "inac_exportacion_mercados": ("uruguay", "export_mercados"),
            "inac_exportacion_producto": ("uruguay", "export_producto"),
            "inac_faena_bovinos_mensual": ("uruguay", "faena_bovinos_mensual"),
            "inac_faena_edad": ("uruguay", "faena_edad"),
            "inac_faena_especie": ("uruguay", "faena_especie"),
            "inac_faena_establecimiento": ("uruguay", "faena_establecimiento"),
            "inac_faena_establecimiento_mes": ("uruguay", "faena_establecimiento_mes"),
            "inac_faena_peso_categoria": ("uruguay", "faena_peso_categoria"),
            "inac_faena_peso_especie": ("uruguay", "faena_peso_especie"),
            "inac_precios": ("uruguay", "precios"),
        },
        "catch_all_source": "uruguay",
    },
    "cattle_usa.db": {
        "source": "usa",
        # USA adapter uses _downloaded_files table, not fetch_state
        # But we create fetch_state entries for the data tables that exist
        "dataset_map": {
            "nass_cattle_data": ("usa", "nass_cattle"),
            "usda_cattle_all_inventory": ("usa", "cattle_all_inventory"),
            "usda_cattle_calf_crop": ("usa", "cattle_calf_crop"),
            "usda_cattle_cows": ("usa", "cattle_cows"),
            "usda_cattle_feeding": ("usa", "cattle_feeding"),
            "usda_cattle_heifers": ("usa", "cattle_heifers"),
            "usda_cattle_inshipments": ("usa", "cattle_inshipments"),
            "usda_cattle_inventory": ("usa", "cattle_inventory"),
            "usda_cattle_marketings": ("usa", "cattle_marketings"),
            "usda_cattle_operations": ("usa", "cattle_operations"),
            "usda_cattle_steers": ("usa", "cattle_steers"),
            "usda_dairy_annual": ("usa", "dairy_annual"),
            "usda_dairy_cows_state": ("usa", "dairy_cows_state"),
            "usda_dairy_milk_prod": ("usa", "dairy_milk_prod"),
            "usda_dairy_milk_supply": ("usa", "dairy_milk_supply"),
            "usda_dairy_product_supply": ("usa", "dairy_product_supply"),
            "usda_dairy_situation": ("usa", "dairy_situation"),
            "usda_feeder_supply": ("usa", "feeder_supply"),
            "usda_heifers_herd": ("usa", "heifers_herd"),
            "usda_livestock_prices": ("usa", "livestock_prices"),
            "usda_livestock_slaughter": ("usa", "livestock_slaughter"),
            "usda_meat_stats": ("usa", "meat_stats"),
            "usda_meat_supply": ("usa", "meat_supply"),
            "usda_slaughter_avg_dressed_weight": ("usa", "slaughter_avg_dressed_weight"),
            "usda_slaughter_avg_live_weight": ("usa", "slaughter_avg_live_weight"),
            "usda_slaughter_calves_commercial": ("usa", "slaughter_calves_commercial"),
            "usda_slaughter_cattle_commercial": ("usa", "slaughter_cattle_commercial"),
            "usda_slaughter_cattle_fi": ("usa", "slaughter_cattle_fi"),
            "usda_slaughter_hogs_fi": ("usa", "slaughter_hogs_fi"),
            "usda_slaughter_pct_change": ("usa", "slaughter_pct_change"),
            "usda_slaughter_red_meat_comm": ("usa", "slaughter_red_meat_comm"),
            "usda_slaughter_red_meat_prod": ("usa", "slaughter_red_meat_prod"),
            "usda_slaughter_red_meat_prod_state": ("usa", "slaughter_red_meat_prod_state"),
            "usda_slaughter_sheep_fi": ("usa", "slaughter_sheep_fi"),
            "usda_weekly_meat_production": ("usa", "weekly_meat_production"),
            "usda_wholesale_prices": ("usa", "wholesale_prices"),
        },
        "catch_all_source": "usa",
    },
}

# 元数据表，不纳入 fetch_state
META_TABLES = {"fetch_state", "_meta_crawl", "_meta_table_info", "_meta_translation",
               "_downloaded_files", "sqlite_sequence", "sqlite_stat1"}


def ensure_fetch_state_table(conn: sqlite3.Connection) -> None:
    """确保 fetch_state 表存在。"""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT,
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    conn.commit()


def backfill_db(db_path: Path, config: dict) -> int:
    """为单个 DB 回填 fetch_state 记录。

    Args:
        db_path: DB 文件路径
        config: DB 配置 (source, dataset_map, catch_all_source)

    Returns:
        回填的记录数
    """
    if not db_path.exists():
        logger.warning("DB not found: %s", db_path)
        return 0

    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode=WAL")
    ensure_fetch_state_table(conn)

    # 获取所有数据表
    cur = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    )
    all_tables = [r[0] for r in cur.fetchall()]

    dataset_map = config.get("dataset_map", {})
    catch_all_source = config.get("catch_all_source", "external")

    backfilled = 0
    for table in all_tables:
        if table in META_TABLES:
            continue

        # 获取行数
        try:
            cur = conn.execute(f'SELECT COUNT(*) FROM "{table}"')
            row_count = cur.fetchone()[0]
        except sqlite3.OperationalError:
            continue

        # 确定 source/dataset/slice_key
        if table in dataset_map:
            source, slice_key = dataset_map[table]
            dataset = table
        else:
            source = catch_all_source
            dataset = table
            slice_key = "full"

        # 检查是否已存在
        cur = conn.execute(
            "SELECT 1 FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
            (source, dataset, slice_key),
        )
        if cur.fetchone():
            logger.debug("  %s: fetch_state already exists for %s", db_path.name, table)
            continue

        # 插入 fetch_state 记录
        conn.execute(
            "INSERT OR REPLACE INTO fetch_state(source,dataset,slice_key,completed,row_count,updated_at) "
            "VALUES(?,?,?,1,?,datetime('now'))",
            (source, dataset, slice_key, row_count),
        )
        backfilled += 1
        logger.info("  %s: backfilled %s → %d rows", db_path.name, table, row_count)

    conn.commit()
    conn.close()
    return backfilled


def main() -> None:
    """主入口：遍历所有需要回填的 DB 并执行。"""
    total = 0
    for db_filename, config in DB_CONFIG.items():
        db_path = DB_DIR / db_filename
        logger.info("Processing %s ...", db_filename)
        count = backfill_db(db_path, config)
        total += count
        logger.info("  → %d records backfilled", count)

    logger.info("Done. Total backfilled: %d fetch_state records across %d DBs", total, len(DB_CONFIG))


if __name__ == "__main__":
    main()
