"""P3 跨边界契约测试：后端归一化键 == 前端期望键。

锁死阿根廷列名归一化（小写 + 去重音）在「后端输出层(query_table/get_table_schema)」与
「前端消费层」之间的不变量。四类断言：

1) 真实 DB 零碰撞：对全部表 PRAGMA table_info 取列名，断言
   normalize_columns 逐键结果 == [normalize_column_name(c) for c in cols]。过去仅断言
   len 相等是空转（normalize_columns 永不删列）；现在一旦未来出现重名归一化，normalize_columns
   会追加 _N 后缀，二者即不等并立即失败。
2) 前端期望键 ⊆ 后端真实列名归一化并集：硬编码前端实际依赖的归一化列名清单（取自
   argentina-labels / extractors-core / argentina-data / data-cleaner / use-argentina-*
   / 各 .vue，并经 column_normalization_map.txt 权威映射逐字核对；注意
   Mes/Año -> 'mes/ano'（o 非 i）、'año' -> 'ano'、多空格 / \n 换行逐字保留）。
   任一处前端拼错键 / 后端改坏归一化 / DB schema 漂移，本测试立即失败——这是根因修复
   最该锁死的不变量。
3) 分表定位：TABLE_EXPECTED_KEYS 的键必须存在于「对应表」而非仅全库并集，
   锁死 query_table/get_table_schema 在指定表内确实可读到该字段。
4) 仓储集成回归（SqlDataQueryRepository）：get_table_schema 列名 ==
   normalize_columns(真实 PRAGMA 列)；query_table 每行键集合 == schema 列名集合，
   证明前端 rowObj[col.name] 能取到值；多空格 / \n 换行列名在 schema 中逐字保留。
"""

import sqlite3
from pathlib import Path

from backend.src.apps.crawler.cattle_global.infrastructure.repositories._base_repositories import (
    SqlDataQueryRepository,
    normalize_column_name,
    normalize_columns,
)
from backend.src.shared.core.config import settings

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
    """真实 DB 全部表：normalize_columns 无碰撞参考 == 逐键 normalize_column_name。

    注意 normalize_columns 永不删列、长度恒等，旧断言（len(normed)==len(cols)）无法捕获
    碰撞，属空转。现改为逐键比对：无碰撞时两者必须逐字相等；一旦未来重名归一化出现
    _N 后缀即不等，立即失败报警。
    """
    assert _DB_PATH.exists(), f"Argentina DB not found at {_DB_PATH}"
    conn = sqlite3.connect(str(_DB_PATH))
    try:
        for table in _all_tables(conn):
            cols = _real_columns(conn, table)
            normed = normalize_columns(cols)
            raw_norm = [normalize_column_name(c) for c in cols]
            assert normed == raw_norm, (
                f"Column collision in '{table}': normalize_columns appended _N suffix -> "
                f"{[n for n, r in zip(normed, raw_norm, strict=True) if n != r]}"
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
    # S2 补全：extractors-core / data-cleaner / use-argentina-live-cattle-charts 实际读取的
    # magyp 归一化键（已用 grep 收集并与真实 DB 归一化并集核对，仅补真实存在的键）。
    # 注意：data-cleaner.ts 里还有 1 空格别名 'transformacion / produccion (en miles de
    # toneladas res con hueso)'，但真实 DB 该列只有 4 空格形态，故不加入（勿臆造）。
    "transformacion / produccion    (en miles de toneladas res con hueso)",
    "transformacion / peso promedio res",
    "clasificacion por sexo y edad / novillos",
    "ternero 160-180 / precio (kgvivo en pesos)",
    "ternero / precio (kgvivo en pesos)",
    "liviano hasta 390 kg vivo / precio (kgvivo en pesos)",
    "novillos / precio (kg vivo en dolares)",
    "minorista / precio integrado 4 cortes indec [$/kg]",
    "mercado interno / consumo per capita (kg./hab.)",
    "mercado interno / per capita - promedio movil\n[kg./hab./ano]",
    "exportacion de carne vacuna / precio (usd/toneladas res c/hueso)",
]


def test_frontend_keys_subset_of_normalized_columns():
    """前端期望键 全部出现在 后端真实列名归一化并集 中（全库全局兜底）。"""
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


# 分表定位：这些键必须存在于对应表（而非仅全库并集）。键值已用 PRAGMA + normalize_columns
# 逐表核对（magyp_* 表时间轴键为 'mes/ano' 与 'period'，无 'periodo'）。
TABLE_EXPECTED_KEYS: dict[str, list[str]] = {
    "magyp_cattle_price": [
        "mes/ano",
        "novillos / precio (kgvivo en pesos)",
        "novillos / precio (kg vivo en dolares)",
        "minorista / precio integrado 4 cortes indec [$/kg]",
        "ternero / precio (kgvivo en pesos)",
    ],
    "magyp_cattle_slaughter": [
        "mes/ano",
        "transformacion / faena total pais (cabezas)",
        "clasificacion por sexo y edad / novillos",
        "clasificacion por sexo y edad / vaquillonas",
    ],
    "magyp_industry_indicators": [
        "mes/ano",
        "transformacion / faena total pais (cabezas)",
        "transformacion / % hembras",
        "transformacion / produccion    (en miles de toneladas res con hueso)",
        "ternero 160-180 / precio (kgvivo en pesos)",
    ],
}


def test_table_expected_keys_exist_in_their_table():
    """分表定位：TABLE_EXPECTED_KEYS 的每个键必须出现在对应表的归一化列名中。"""
    assert _DB_PATH.exists(), f"Argentina DB not found at {_DB_PATH}"
    conn = sqlite3.connect(str(_DB_PATH))
    try:
        for table, keys in TABLE_EXPECTED_KEYS.items():
            normed = normalize_columns(_real_columns(conn, table))
            missing = [k for k in keys if k not in normed]
            assert not missing, (
                f"Table '{table}' missing front-end expected keys: {missing}. Full normalized columns: {normed}"
            )
    finally:
        conn.close()


# ━━━ S1b 仓储集成回归：SqlDataQueryRepository（真实 DB，非空表） ━━━

# 集成就近作用于代表表（PRAGMA 已核对非空，query_table 可取到行做行键断言）。
REPO_E2E_TABLES = ("magyp_industry_indicators", "magyp_cattle_slaughter")


async def test_repo_get_table_schema_matches_normalized_columns(monkeypatch):
    """get_table_schema 列名 == normalize_columns(PRAGMA 真实列)，无大写/重音泄漏。

    若未来有人绕过 normalize_columns 直接输出原始列名（如 'Mes/Año' / 'TRANSFORMACIÓN'），
    该断言立即失败，锁死后端输出层 schema 入口仍走归一化。
    """
    # 仓储经 settings.DB_PATHS 取库路径；测试环境 ART_DATA_DIR 可能重定向数据根，
    # 这里把 argentina 指向真实 DB（与直接用 sqlite3 读 _DB_PATH 的用例保持一致）。
    # DB_PATHS 是 property（非 pydantic 字段），实例级 setattr 会 AttributeError。
    # 在 class 层替换描述符，monkeypatch 会在 teardown 还原原 property。
    monkeypatch.setattr(type(settings), "DB_PATHS", {**settings.DB_PATHS, "argentina": _DB_PATH})
    repo = SqlDataQueryRepository()
    conn = sqlite3.connect(str(_DB_PATH))
    try:
        for table in REPO_E2E_TABLES:
            expected = normalize_columns(_real_columns(conn, table))
            schema = await repo.get_table_schema("argentina", table)
            names = [c["name"] for c in schema["columns"]]
            assert names == expected, (
                f"get_table_schema('{table}') columns != normalize_columns(PRAGMA): "
                f"diff={sorted(set(names) ^ set(expected))}"
            )
            joined = "\n".join(names)
            assert "TRANSFORMACIÓN" not in joined, f"Uppercase/accent leaked in '{table}' schema"
            assert "Mes/Año" not in joined, f"Raw date column leaked in '{table}' schema"
            assert {"mes/ano", "transformacion / faena total pais (cabezas)"} <= set(names), (
                f"Required lowercase keys missing from '{table}' schema"
            )
    finally:
        conn.close()


async def test_repo_query_table_row_keys_match_schema(monkeypatch):
    """query_table 每行键集合 == schema 列名集合（两入口键一致）。

    锁死前端 rowObj[col.name] 链路：get_table_schema 与 query_table 必须套同一套
    normalize_columns 键；一旦某入口漏套 / 少套，行键与 schema 列名即出现对称差并失败。
    """
    # DB_PATHS 是 property（非 pydantic 字段），实例级 setattr 会 AttributeError。
    # 在 class 层替换描述符，monkeypatch 会在 teardown 还原原 property。
    monkeypatch.setattr(type(settings), "DB_PATHS", {**settings.DB_PATHS, "argentina": _DB_PATH})
    repo = SqlDataQueryRepository()
    conn = sqlite3.connect(str(_DB_PATH))
    try:
        for table in REPO_E2E_TABLES:
            schema = await repo.get_table_schema("argentina", table)
            schema_set = {c["name"] for c in schema["columns"]}
            result = await repo.query_table("argentina", table)
            rows = result["rows"]
            assert rows, f"query_table('{table}') returned no rows for row-key assertion"
            for row in rows:
                row_keys = set(row)
                assert row_keys == schema_set, (
                    f"query_table('{table}') row keys != schema columns: symmetric diff={sorted(row_keys ^ schema_set)}"
                )
    finally:
        conn.close()


# 保真抽查：多空格 / \n 换行必须逐字保留（不能把 4 空格吞成 1 空格，也不能丢 \n）。
SCHEMA_FIDELITY_KEYS: dict[str, list[str]] = {
    "magyp_industry_indicators": [
        "transformacion / produccion    (en miles de toneladas res con hueso)",
        "mercado interno / per capita - promedio movil\n[kg./hab./ano]",
    ],
    "magyp_cattle_slaughter": [
        "transformacion / produccion    (en miles de toneladas res con hueso)",
    ],
}


async def test_repo_schema_preserves_multi_space_and_newline(monkeypatch):
    """schema 列名逐字保留多空格与 \n 换行（空格/换行不被吞）。"""
    # DB_PATHS 是 property（非 pydantic 字段），实例级 setattr 会 AttributeError。
    # 在 class 层替换描述符，monkeypatch 会在 teardown 还原原 property。
    monkeypatch.setattr(type(settings), "DB_PATHS", {**settings.DB_PATHS, "argentina": _DB_PATH})
    repo = SqlDataQueryRepository()
    for table, keys in SCHEMA_FIDELITY_KEYS.items():
        names = [c["name"] for c in (await repo.get_table_schema("argentina", table))["columns"]]
        for key in keys:
            assert key in names, f"schema('{table}') missing exact key {key!r}: spaces/newline collapsed? names={names}"
