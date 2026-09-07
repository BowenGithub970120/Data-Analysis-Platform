"""P3 跨边界契约测试：后端归一化键 == 前端期望键。

锁死阿根廷列名归一化（小写 + 去重音）在「后端输出层(query_table/get_table_schema)」与
「前端消费层」之间的不变量。两类断言：

1) 真实 DB 零碰撞：对全部表 PRAGMA table_info 取列名，断言
   normalize_columns([...]) 结果长度 == 原列数（无 _N 截断即零碰撞；若未来真碰撞会出
   _N，此断言立即失败报警）。
2) 前端期望键 ⊆ 后端真实列名归一化并集：硬编码前端实际依赖的归一化列名清单（取自
   argentina-labels / extractors-core / argentina-data / 各 .vue，并经
   column_normalization_map.txt 权威映射逐字核对；注意 Mes/Año -> 'mes/ano'（o 非 i））。
   任一处前端拼错键 / 后端改坏归一化 / DB schema 漂移，本测试立即失败——这是根因修复
   最该锁死的不变量。
"""

import sqlite3
from pathlib import Path

from backend.src.apps.crawler.cattle_global.infrastructure.repositories._base_repositories import (
    normalize_column_name,
    normalize_columns,
)

_DB_PATH = Path(__file__).resolve().parents[2] / "data" / "cattle_global" / "cattle_argentina.db"


def _all_tables(conn) -> list[str]:
    return [
        r[0]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
    ]


def _real_columns(conn, table: str) -> list[str]:
    return [r[1] for r in conn.execute(f'PRAGMA table_info("{table}")')]


def test_real_db_zero_collision():
    """真实 DB 全部表：normalize_columns 后长度 == 原列数（零碰撞，无 _N 截断）。"""
    assert _DB_PATH.exists(), f"Argentina DB not found at {_DB_PATH}"
    conn = sqlite3.connect(str(_DB_PATH))
    try:
        for table in _all_tables(conn):
            cols = _real_columns(conn, table)
            normed = normalize_columns(cols)
            assert len(normed) == len(cols), (
                f"Column collision detected in '{table}': "
                f"{len(cols)} raw columns -> {len(normed)} normalized "
                f"(duplicate normalized name -> _N truncation)"
            )
    finally:
        conn.close()


# 前端实际依赖的归一化列名（硬编码，逐字锁定跨边界契约）。
FRONTEND_EXPECTED_KEYS = [
    "periodo",
    "ano",
    "peso_promedio",
    "categoria",
    "caidos",
    "indice_arrendamiento",
    "p_r_e_c_i_o_s_prom",
    "p_r_e_c_i_o_s_maximo",
    "novillo_de_exportacion",
    "especiales",
    "asado",
    "vacio",
    "transformacion / faena total pais (cabezas)",
    "transformacion / % hembras",
    "mercado interno / consumo aparente (en miles de toneladas res  c/hueso)",
    "exportacion de carne vacuna / volumen                 (en toneladas equivalentes  res con hueso)",
    "clasificacion por sexo y edad / vaquillonas",
    "novillos / precio (kgvivo en pesos)",
    "mes/ano",
    "mes y ano",
]


def test_frontend_keys_subset_of_normalized_columns():
    """前端期望键 全部出现在 后端真实列名归一化并集 中。"""
    assert _DB_PATH.exists(), f"Argentina DB not found at {_DB_PATH}"
    conn = sqlite3.connect(str(_DB_PATH))
    try:
        normalized_union: set[str] = set()
        for table in _all_tables(conn):
            for col in _real_columns(conn, table):
                normalized_union.add(normalize_column_name(col))
    finally:
        conn.close()

    missing = [k for k in FRONTEND_EXPECTED_KEYS if k not in normalized_union]
    assert not missing, (
        "Frontend expected keys missing from backend normalized columns: "
        f"{missing}. Backend normalization or DB schema drift detected."
    )
