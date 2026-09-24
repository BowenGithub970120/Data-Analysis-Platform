"""巴西 IBGE SIDRA API 数据获取适配器。

数据来源：IBGE SIDRA API (https://apisidra.ibge.gov.br/)
采集内容：
  - Table 1092: 牛屠宰量（全国 + 州级）
  - Table 1093: 猪屠宰量（仅全国）
  - Table 1088: 牛生皮收购量（全国，季度，Pesquisa Trimestral do Couro）

写入表：
  - ibge_slaughter_monthly（全国月度/季度数据，含 species 列区分牛羊猪）
  - ibge_slaughter_state（州级数据，仅牛）
  - ibge_cattle_hides（全国牛生皮收购量，季度）

迁移自 cattle_global/src/brazil/。
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from datetime import datetime, timezone

import httpx

from backend.src.shared.core.ssrf import guarded_async_httpx_client
from backend.src.apps.crawler.infrastructure.db.connection_factory import connect

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------

SIDRA_BASE = "https://apisidra.ibge.gov.br/values"

# 变量映射：SIDRA 变量编码 → (variable, unit)
VARIABLE_MAP: dict[str, tuple[str, str]] = {
    "284": ("Animais abatidos", "Cabeças"),
    "285": ("Peso total das carcaças", "Quilogramas"),
    "151": ("Número de informantes", "Unidades"),
    "1000284": ("Animais abatidos", "Percentual"),
    "1000285": ("Peso total das carcaças", "Percentual"),
    "1000151": ("Número de informantes", "Percentual"),
}

# C18 维度 → herd_type 标签（仅表 1092 有）
HERD_TYPE_MAP: dict[str, str] = {
    "992": "Total",
    "55": "Bois",
    "56": "Vacas",
    "111734": "Novilhos",
    "111735": "Novilhas",
    "57": "Vitelos",
}

# 表 1088（牛生皮收购量）变量映射：SIDRA 变量编码 → (variable, unit)
# 622 = 牛生皮收购量（用于鞣制），151 = 申报企业数；均排除 "- percentual" 变体。
HIDES_VARIABLE_MAP: dict[str, tuple[str, str]] = {
    "622": ("Quantidade de couro cru inteiro de bovino adquirido para curtimento", "Unidades"),
    "151": ("Número de informantes", "Unidades"),
}

# C12716 维度 → referencia_temporal / inspection_type 标签
INSPECTION_TYPE_MAP: dict[str, str] = {
    "115236": "Total do trimestre",
    "115233": "1º mês",
    "115234": "2º mês",
    "115235": "3º mês",
}

# C12529 维度 → tipo_inspecao 标签
INSPECTION_CATEGORY_MAP: dict[str, str] = {
    "118225": "Total",
    "111737": "Federal",
    "111738": "Estadual",
    "111739": "Municipal",
}

# IBGE 州代码 → 州名
UF_MAP: dict[int, str] = {
    11: "Rondônia",
    12: "Acre",
    13: "Amazonas",
    14: "Roraima",
    15: "Pará",
    16: "Amapá",
    17: "Tocantins",
    21: "Maranhão",
    22: "Piauí",
    23: "Ceará",
    24: "Rio Grande do Norte",
    25: "Paraíba",
    26: "Pernambuco",
    27: "Alagoas",
    28: "Sergipe",
    29: "Bahia",
    31: "Minas Gerais",
    32: "Espírito Santo",
    33: "Rio de Janeiro",
    35: "São Paulo",
    41: "Paraná",
    42: "Santa Catarina",
    43: "Rio Grande do Sul",
    50: "Mato Grosso do Sul",
    51: "Mato Grosso",
    52: "Goiás",
    53: "Distrito Federal",
}

# 特殊值标记（SIDRA 使用这些字符串表示缺失/抑制数据）
_SPECIAL_VALUES = frozenset({"X", "-", "..", "..."})

# 每次 API 调用的间隔（秒），避免触发限流
_REQUEST_DELAY = 0.5


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------


def sidra_period_to_display(code: str) -> str:
    """将 SIDRA 期间编码转换为可读格式。

    Args:
        code: 期间编码，如 "202601"

    Returns:
        可读格式，如 "1º trimestre 2026"
    """
    quarter = int(code[4:])
    year = code[:4]
    return f"{quarter}º trimestre {year}"


def sidra_period_to_period_norm(code: str) -> str | None:
    """将 SIDRA 期间编码转为 period_norm (YYYY-MM)。

    Args:
        code: 期间编码，如 "202601" (YYYY + QN，QN=01/02/03/04)

    Returns:
        period_norm 如 "2026-03" (Q1→03, Q2→06, Q3→09, Q4→12)
    """
    if not code or len(code) < 6:
        return None
    try:
        year = code[:4]
        quarter = int(code[4:])
        if quarter < 1 or quarter > 4:
            return None
        month = quarter * 3
        return f"{year}-{month:02d}"
    except (ValueError, IndexError):
        return None


def _safe_float(raw: str) -> float | None:
    """将 SIDRA 值字符串转换为 float，特殊值返回 None。

    SIDRA API 的 V 字段可能是:
      - 正常数值字符串
      - "X" (被抑制)
      - "-" (零)
      - ".." (不适用)
      - "..." (不可用)
    """
    if not raw or raw in _SPECIAL_VALUES:
        return None
    try:
        return float(raw)
    except (ValueError, TypeError):
        return None


def _compute_row_hash(*fields: str) -> str:
    """计算行去重哈希。"""
    raw = "|".join(fields)
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# 数据库操作
# ---------------------------------------------------------------------------


def _ensure_species_column(conn) -> None:
    """确保 ibge_slaughter_monthly 表有 species 列。"""
    try:
        conn.execute("ALTER TABLE ibge_slaughter_monthly ADD COLUMN species TEXT DEFAULT 'bovinos'")
        logger.info("Added species column to ibge_slaughter_monthly")
    except Exception:
        # 列已存在，忽略
        pass


def _get_latest_bovinos_period(conn) -> str | None:
    """获取 ibge_slaughter_monthly 中 species='bovinos' 的最新 period。

    注意：必须用真实时间列 period_norm（YYYY-MM，由 SIDRA 季度码映射），
    不能用展示文本列 period（"Nº trimestre YYYY"）。后者按字典序 MAX 会把
    "4º trimestre 2025" 误判为大于 "1º trimestre 2026"。
    """
    try:
        row = conn.execute("SELECT MAX(period_norm) FROM ibge_slaughter_monthly WHERE species='bovinos'").fetchone()
        return row[0] if row and row[0] else None
    except Exception:
        return None


def _ensure_hides_table(conn) -> None:
    """确保 ibge_cattle_hides 表存在（幂等）。"""
    conn.execute(
        """CREATE TABLE IF NOT EXISTS ibge_cattle_hides (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            crawled_at TEXT,
            row_hash TEXT UNIQUE,
            territory TEXT,
            period TEXT,
            period_norm TEXT,
            variable TEXT,
            value REAL,
            unit TEXT
        )"""
    )
    conn.commit()


def _get_latest_hides_period(conn) -> str | None:
    """获取 ibge_cattle_hides 的最新 period_norm（YYYY-MM）。"""
    try:
        row = conn.execute("SELECT MAX(period_norm) FROM ibge_cattle_hides").fetchone()
        return row[0] if row and row[0] else None
    except Exception:
        return None


# ---------------------------------------------------------------------------
# 主入口
# ---------------------------------------------------------------------------


async def fetch_brazil_ibge(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 IBGE SIDRA API 拉取屠宰 + 牛生皮数据并写入源 DB。

    采集范围:
      - 表 1092 (牛): 全国级 → ibge_slaughter_monthly (species='bovinos')
                     州级   → ibge_slaughter_state
      - 表 1093 (猪): 全国级 → ibge_slaughter_monthly (species='suínos')
      - 表 1088 (牛生皮): 全国级 → ibge_cattle_hides（季度）

    Args:
        source_db_path: 源 DB 路径（如 cattle_brazil.db）
        full_refresh: 是否全量刷新。False 时增量拉取最近 4 个季度。

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    conn = connect(source_db_path)
    conn.execute("PRAGMA foreign_keys=ON")

    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    # 确保 species 列存在
    _ensure_species_column(conn)
    # 确保牛生皮表存在
    _ensure_hides_table(conn)
    conn.commit()

    # 确定 period 参数（屠宰：沿用 bovinos 最新期滚动 last 4）
    if full_refresh:
        period_param = "/p/all"
    else:
        latest = _get_latest_bovinos_period(conn)
        if latest:
            logger.info("Incremental mode: latest bovinos period=%s, fetching last 4", latest)
        else:
            logger.info("Incremental mode: no existing data, fetching all")
        period_param = "/p/last 4"

    # 牛生皮 period：全量刷新或库内无数据时回填全部历史，否则滚动 last 4
    if full_refresh or not _get_latest_hides_period(conn):
        hides_period_param = "/p/all"
    else:
        hides_period_param = "/p/last 4"

    # 审计 #23：州级按年分片后单请求实测 80~105s（约 13MB JSON），120s 余量不足，
    # 曾出现 RemoteProtocolError（响应未收完连接就被关闭）。放宽到 180s。
    async with guarded_async_httpx_client(timeout=180.0) as client:
        # --- 表 1092：牛屠宰 - 全国级 ---
        try:
            ins, skip = await _fetch_table_1092_national(client, conn, period_param)
            total_inserted += ins
            total_skipped += skip
            logger.info("Table 1092 national: inserted=%d skipped=%d", ins, skip)
        except Exception:
            logger.exception("Table 1092 national fetch failed")
            total_errors += 1

        await asyncio.sleep(_REQUEST_DELAY)

        # --- 表 1092：牛屠宰 - 州级 ---
        try:
            ins, skip = await _fetch_table_1092_state(client, conn, period_param)
            total_inserted += ins
            total_skipped += skip
            logger.info("Table 1092 state: inserted=%d skipped=%d", ins, skip)
        except Exception:
            logger.exception("Table 1092 state fetch failed")
            total_errors += 1

        await asyncio.sleep(_REQUEST_DELAY)

        # --- 表 1093：猪屠宰 - 全国级 ---
        try:
            ins, skip = await _fetch_table_1093_national(client, conn, period_param)
            total_inserted += ins
            total_skipped += skip
            logger.info("Table 1093 national: inserted=%d skipped=%d", ins, skip)
        except Exception:
            logger.exception("Table 1093 national fetch failed")
            total_errors += 1

        await asyncio.sleep(_REQUEST_DELAY)

        # --- 表 1088：牛生皮收购量 - 全国级 ---
        try:
            ins, skip = await _fetch_table_1088_national(client, conn, hides_period_param)
            total_inserted += ins
            total_skipped += skip
            logger.info("Table 1088 national: inserted=%d skipped=%d", ins, skip)
        except Exception:
            logger.exception("Table 1088 national fetch failed")
            total_errors += 1

    conn.close()
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ---------------------------------------------------------------------------
# 表 1092 - 牛屠宰
# ---------------------------------------------------------------------------


async def _fetch_table_1092_national(client: httpx.AsyncClient, conn, period_param: str) -> tuple[int, int]:
    """拉取表 1092 全国级牛屠宰数据，写入 ibge_slaughter_monthly。

    维度顺序: D1=Brasil, D2=Variável, D3=Trimestre, D4=Tipo de rebanho,
              D5=Referência temporal, D6=Tipo de inspeção
    """
    url = f"{SIDRA_BASE}/t/1092/n1/all/v/284,285,151{period_param}/c18/all/c12716/all/c12529/all"
    logger.debug("Fetching table 1092 national: %s", url)
    response = await client.get(url)
    response.raise_for_status()
    data = response.json()

    if not data or len(data) < 2:
        logger.warning("Table 1092 national: empty or header-only response")
        return 0, 0

    rows = data[1:]
    inserted = 0
    skipped = 0

    for row in rows:
        # SIDRA 返回 dict，直接用键名取值
        period_code = row.get("D3C", "")
        variable_code = row.get("D2C", "")
        herd_type_code = row.get("D4C", "")
        inspection_code = row.get("D5C", "")
        inspection_cat_code = row.get("D6C", "")
        raw_value = row.get("V", "")

        if not period_code:
            continue

        period_display = row.get("D3N", sidra_period_to_display(period_code))
        var_name, unit = VARIABLE_MAP.get(variable_code, (row.get("D2N", variable_code), ""))
        herd_type = HERD_TYPE_MAP.get(herd_type_code, row.get("D4N", herd_type_code))
        inspection_type = INSPECTION_TYPE_MAP.get(inspection_code, row.get("D5N", inspection_code))
        inspection_category = INSPECTION_CATEGORY_MAP.get(inspection_cat_code, row.get("D6N", inspection_cat_code))
        value = _safe_float(raw_value)

        row_hash = _compute_row_hash(
            "Brasil",
            period_display,
            var_name,
            herd_type,
            inspection_type,
            inspection_category,
            "bovinos",
        )

        period_norm = sidra_period_to_period_norm(period_code)

        try:
            conn.execute(
                """INSERT OR REPLACE INTO ibge_slaughter_monthly
                   (crawled_at, row_hash, territory, period, period_norm, variable, herd_type,
                    inspection_type, value, unit, species)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    datetime.now(timezone.utc).isoformat(),
                    row_hash,
                    "Brasil",
                    period_display,
                    period_norm,
                    var_name,
                    herd_type,
                    f"{inspection_type} - {inspection_category}",
                    value,
                    unit,
                    "bovinos",
                ),
            )
            inserted += 1
        except Exception:
            logger.debug("Skipping duplicate row for table 1092 national", exc_info=True)
            skipped += 1

    conn.commit()
    return inserted, skipped


async def _fetch_table_1092_state(client: httpx.AsyncClient, conn, period_param: str) -> tuple[int, int]:
    """拉取表 1092 州级牛屠宰数据，写入 ibge_slaughter_state。

    审计 #22：SIDRA API 单次请求上限 50,000 个值。
    对于州级维度 (n3/all)，/p/all 极易超限导致 400 错误。
    此处检测到 /p/all 时，自动拆分为按年分片拉取。
    """
    if period_param == "/p/all":
        current_year = datetime.now().year
        total_ins, total_skip = 0, 0
        for year in range(1997, current_year + 1):
            year_param = f"/p/{year}01,{year}02,{year}03,{year}04"
            ins, skip = await _fetch_table_1092_state_batch(client, conn, year_param)
            total_ins += ins
            total_skip += skip
            await asyncio.sleep(_REQUEST_DELAY)
        return total_ins, total_skip

    return await _fetch_table_1092_state_batch(client, conn, period_param)


async def _fetch_table_1092_state_batch(client: httpx.AsyncClient, conn, period_param: str) -> tuple[int, int]:
    """底层拉取单批次州级数据。"""
    url = f"{SIDRA_BASE}/t/1092/n3/all/v/284,285,151{period_param}/c18/all/c12716/all/c12529/all"
    logger.debug("Fetching table 1092 state batch: %s", url)
    response = await client.get(url)
    if response.status_code == 400:
        logger.warning("SIDRA 400 for url: %s", url)
        return 0, 0
    response.raise_for_status()
    data = response.json()

    if not data or len(data) < 2:
        return 0, 0

    rows = data[1:]
    inserted = 0
    skipped = 0

    for row in rows:
        state_code_str = row.get("D1C", "")
        variable_code = row.get("D2C", "")
        period_code = row.get("D3C", "")
        herd_type_code = row.get("D4C", "")
        inspection_code = row.get("D5C", "")
        inspection_cat_code = row.get("D6C", "")
        raw_value = row.get("V", "")

        if not state_code_str or not period_code:
            continue

        # 解析 state code
        try:
            state_code = int(state_code_str)
        except (ValueError, TypeError):
            continue
        uf = UF_MAP.get(state_code)
        if uf is None:
            continue

        trimestre = row.get("D3N", sidra_period_to_display(period_code))
        var_name, unit = VARIABLE_MAP.get(variable_code, (row.get("D2N", variable_code), ""))
        herd_type = HERD_TYPE_MAP.get(herd_type_code, row.get("D4N", herd_type_code))
        inspection_type = INSPECTION_TYPE_MAP.get(inspection_code, row.get("D5N", inspection_code))
        inspection_category = INSPECTION_CATEGORY_MAP.get(inspection_cat_code, row.get("D6N", inspection_cat_code))
        value = _safe_float(raw_value)

        row_hash = _compute_row_hash(
            uf,
            var_name,
            trimestre,
            herd_type,
            f"{inspection_type} - {inspection_category}",
            inspection_type,
        )

        try:
            conn.execute(
                """INSERT OR REPLACE INTO ibge_slaughter_state
                   (crawled_at, row_hash, uf, variavel, trimestre, tipo_rebanho,
                    tipo_inspecao, referencia_temporal, unidade, valor)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    datetime.now(timezone.utc).isoformat(),
                    row_hash,
                    uf,
                    var_name,
                    trimestre,
                    herd_type,
                    f"{inspection_type} - {inspection_category}",
                    inspection_type,
                    unit,
                    value,
                ),
            )
            inserted += 1
        except Exception:
            skipped += 1

    conn.commit()
    return inserted, skipped


# ---------------------------------------------------------------------------
# 表 1093 - 猪屠宰（仅全国）
# ---------------------------------------------------------------------------


async def _fetch_table_1093_national(client: httpx.AsyncClient, conn, period_param: str) -> tuple[int, int]:
    """拉取表 1093 全国级猪屠宰数据，写入 ibge_slaughter_monthly。

    注意：表 1093 没有 C18 维度（无 herd_type），维度顺序为:
      D1=Brasil, D2=Variável, D3=Trimestre, D4=Referência temporal, D5=Tipo de inspeção
    """
    url = f"{SIDRA_BASE}/t/1093/n1/all/v/284,285,151{period_param}/c12716/all/c12529/all"
    logger.debug("Fetching table 1093 national: %s", url)
    response = await client.get(url)
    response.raise_for_status()
    data = response.json()

    if not data or len(data) < 2:
        logger.warning("Table 1093 national: empty or header-only response")
        return 0, 0

    rows = data[1:]
    inserted = 0
    skipped = 0

    for row in rows:
        variable_code = row.get("D2C", "")
        period_code = row.get("D3C", "")
        inspection_code = row.get("D4C", "")
        inspection_cat_code = row.get("D5C", "")
        raw_value = row.get("V", "")

        if not period_code:
            continue

        period_display = row.get("D3N", sidra_period_to_display(period_code))
        var_name, unit = VARIABLE_MAP.get(variable_code, (row.get("D2N", variable_code), ""))
        inspection_type = INSPECTION_TYPE_MAP.get(inspection_code, row.get("D4N", inspection_code))
        inspection_category = INSPECTION_CATEGORY_MAP.get(inspection_cat_code, row.get("D5N", inspection_cat_code))
        value = _safe_float(raw_value)
        period_norm = sidra_period_to_period_norm(period_code)

        # 猪数据没有 herd_type
        row_hash = _compute_row_hash(
            "Brasil",
            period_display,
            var_name,
            "",
            inspection_type,
            inspection_category,
            "suínos",
        )

        try:
            conn.execute(
                """INSERT OR REPLACE INTO ibge_slaughter_monthly
                   (crawled_at, row_hash, territory, period, period_norm, variable, herd_type,
                    inspection_type, value, unit, species)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    datetime.now(timezone.utc).isoformat(),
                    row_hash,
                    "Brasil",
                    period_display,
                    period_norm,
                    var_name,
                    "",
                    f"{inspection_type} - {inspection_category}",
                    value,
                    unit,
                    "suínos",
                ),
            )
            inserted += 1
        except Exception:
            logger.debug("Skipping duplicate row for table 1093 national", exc_info=True)
            skipped += 1

    conn.commit()
    return inserted, skipped


# ---------------------------------------------------------------------------
# 表 1088 - 牛生皮收购量（全国，季度）
# ---------------------------------------------------------------------------


async def _fetch_table_1088_national(client: httpx.AsyncClient, conn, period_param: str) -> tuple[int, int]:
    """拉取表 1088 全国级牛生皮收购量，写入 ibge_cattle_hides。

    维度顺序: D1=Brasil, D2=Variável, D3=Trimestre, D4=Procedência do couro,
              D5=Referência temporal
    仅采集 "Total" 级聚合（D4=119293 Total, D5=115236 Total do trimestre），
    并排除 "- percentual do total geral" 变体（变量编码 1000xxx）。
    """
    url = f"{SIDRA_BASE}/t/1088/n1/all/v/622,151{period_param}"
    logger.debug("Fetching table 1088 national: %s", url)
    response = await client.get(url)
    response.raise_for_status()
    data = response.json()

    if not data or len(data) < 2:
        logger.warning("Table 1088 national: empty or header-only response")
        return 0, 0

    rows = data[1:]
    inserted = 0
    skipped = 0

    for row in rows:
        variable_code = row.get("D2C", "")
        period_code = row.get("D3C", "")
        raw_value = row.get("V", "")

        # 跳过 percentual 变体（编码以 1000 开头）
        if variable_code.startswith("1000"):
            continue
        if not period_code:
            continue

        period_display = row.get("D3N", sidra_period_to_display(period_code))
        var_name, unit = HIDES_VARIABLE_MAP.get(variable_code, (row.get("D2N", variable_code), row.get("MN", "")))
        value = _safe_float(raw_value)
        period_norm = sidra_period_to_period_norm(period_code)

        row_hash = _compute_row_hash("Brasil", period_display, var_name)

        try:
            conn.execute(
                """INSERT OR REPLACE INTO ibge_cattle_hides
                   (crawled_at, row_hash, territory, period, period_norm, variable, value, unit)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    datetime.now(timezone.utc).isoformat(),
                    row_hash,
                    "Brasil",
                    period_display,
                    period_norm,
                    var_name,
                    value,
                    unit,
                ),
            )
            inserted += 1
        except Exception:
            logger.debug("Skipping duplicate row for table 1088 national", exc_info=True)
            skipped += 1

    conn.commit()
    return inserted, skipped


# ---------------------------------------------------------------------------
# __main__ 测试入口
# ---------------------------------------------------------------------------


if __name__ == "__main__":
    import sys

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    db_path = sys.argv[1] if len(sys.argv) > 1 else "cattle_brazil.db"

    async def main():
        result = await fetch_brazil_ibge(db_path)
        print(f"Done: {result}")

    asyncio.run(main())
