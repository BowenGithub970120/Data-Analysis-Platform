"""重建 magyp_mercosur_price_v2（阿根廷南共市活牛价对比表，替代源）。

独立脚本：import 复用 argentina_magyp 的解析/建表/插入助手，直接连
data/cattle_global/cattle_argentina.db 写入 magyp_mercosur_price_v2。
**不接入正式 collector 调度**，不影响原冻结表 magyp_mercosur_price，不改前端。

数据来源：
- Argentina         : MAGyP 主工作簿 Precio (Kg Vivo en Dólares)  [USD/kg 活重]
- Brasil - SP       : CEPEA boi gordo (cattle_brazil.db.cepea_precos usd_arroba / 15) [USD/kg 活重]
- Brasil - MT/MS    : 无可达/合口径州级源 → 留缺口(NULL)
- Uruguay / Paraguay: 源不可达(INAC/ARP 被网络拦截) → 留缺口(NULL)

运行：
    python scripts/rebuild_arg_mercosur_v2.py
"""
from __future__ import annotations

import io
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

# ── 让脚本能 import backend 包 ──
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import requests  # noqa: E402

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.argentina_magyp import (  # noqa: E402
    MERCOSUR_V2_CONTRACT_COLUMNS,
    _ensure_table_dynamic,
    _extract_argentina_comparison,
    _insert_rows,
)

# 数据库路径（相对项目根）
ARG_DB = ROOT / "data" / "cattle_global" / "cattle_argentina.db"
BRAZIL_DB = ROOT / "data" / "cattle_global" / "cattle_brazil.db"

V2_TABLE = "magyp_mercosur_price_v2"
FROZEN_TABLE = "magyp_mercosur_price"

MAGYP_URL = (
    "https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/archivos/"
    "Planilla_indicadores_bovinos_desde_1990_MENSUAL.xlsx"
)

# v2 起始月份（与原冻结表契约起点一致，便于 diff）
START_PERIOD = "2015-01"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}


def _download_magyp(path: Path) -> None:
    """下载 MAGyP 主工作簿到临时文件。"""
    print(f"[1/4] 下载 MAGyP 工作簿: {MAGYP_URL}")
    r = requests.get(MAGYP_URL, headers=HEADERS, timeout=60)
    r.raise_for_status()
    path.write_bytes(r.content)
    print(f"      已下载 {len(r.content)} 字节 -> {path}")


def _load_brazil_sp(path: str) -> dict[str, float]:
    """从 cattle_brazil.db.cepea_precos 聚合巴西 SP boi gordo 月度 USD/kg。

    usd_arroba 已是 US$/arroba；1 arroba = 15kg → US$/kg = usd_arroba / 15。
    """
    print("[2/4] 读取 CEPEA boi gordo (cattle_brazil.db) 并聚合月度 USD/kg")
    if not Path(path).exists():
        print("      [WARN] cattle_brazil.db 不存在，巴西 SP 列将全为空")
        return {}
    conn = sqlite3.connect(path)
    try:
        cur = conn.execute(
            """
            SELECT substr(data, 1, 7) AS ym, AVG(usd_arroba) AS avg_usd
            FROM cepea_precos
            WHERE indicador = 'Boi Gordo CEPEA/ESALQ'
              AND usd_arroba IS NOT NULL
            GROUP BY ym
            """
        )
        out: dict[str, float] = {}
        for ym, avg_usd in cur.fetchall():
            if ym and avg_usd is not None:
                out[ym] = round(float(avg_usd) / 15.0, 6)
        print(f"      聚合得到 {len(out)} 个月度巴西 SP 值 (样例最早/最晚见下)")
        return out
    finally:
        conn.close()


def _build_rows(arg_rows: list[dict], br_sp: dict[str, float]) -> list[dict]:
    """合并各源 → 逐月合同行。缺口列置 None。"""
    arg_map = {r["period"]: r["Argentina"] for r in arg_rows}

    # 月份索引：START -> 阿根廷最晚可用月份（阿根廷为锚列，避免尾部 Argentina 空行）
    periods = pd.period_range(
        start=START_PERIOD,
        end=max(arg_map.keys()),
        freq="M",
    )
    periods = [str(p) for p in periods]

    rows: list[dict] = []
    for p in periods:
        y, m = p.split("-")
        row = {
            "period": p,
            "year": int(y),
            "month": int(m),
            "Mes y año": f"{p}-01 00:00:00",
            "Argentina": arg_map.get(p),
            "Brasil - SP (San Pablo)": br_sp.get(p),
            # 以下列暂无可达/合口径源 → 留缺口
            "Brasil - MT (Rondonópolis)": None,
            "Brasil - MS (Três Lagoas)": None,
            "Uruguay": None,
            "Paraguay": None,
        }
        rows.append(row)
    return rows


def _create_v2_table(conn: sqlite3.Connection) -> None:
    """显式建 v2 表，确保 6 个契约列逐字存在（含空格/重音/括号）。"""
    cols_ddl = ",\n".join(f'  "{c}" REAL' for c in MERCOSUR_V2_CONTRACT_COLUMNS)
    conn.execute(
        f"""
        CREATE TABLE IF NOT EXISTS "{V2_TABLE}" (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          row_hash TEXT UNIQUE,
          period TEXT,
          year INTEGER,
          month INTEGER,
          crawled_at TEXT,
          "Mes y año" TEXT,
          {cols_ddl}
        )
        """
    )


def _diff_vs_frozen(conn: sqlite3.Connection, period: str = "2025-12") -> None:
    """对比 v2 与原冻结表在边界月份 2025-12 的各国家值。"""
    print(f"\n[diff] 2025-12 边界重叠比对 (v2 vs 冻结表 {FROZEN_TABLE}):")
    frozen = conn.execute(
        f'SELECT "Argentina","Brasil - SP (San Pablo)","Brasil - MT (Rondonópolis)",'
        f'"Brasil - MS (Três Lagoas)","Uruguay","Paraguay" FROM {FROZEN_TABLE} WHERE period=?',
        (period,),
    ).fetchone()
    v2 = conn.execute(
        f'SELECT "Argentina","Brasil - SP (San Pablo)","Brasil - MT (Rondonópolis)",'
        f'"Brasil - MS (Três Lagoas)","Uruguay","Paraguay" FROM {V2_TABLE} WHERE period=?',
        (period,),
    ).fetchone()
    if not frozen:
        print("      冻结表无 2025-12 数据")
        return
    if not v2:
        print("      v2 无 2025-12 数据")
        return
    print(f"  {'国家/列':<28} {'冻结表':>12} {'v2':>12} {'差异%':>10}")
    for i, col in enumerate(MERCOSUR_V2_CONTRACT_COLUMNS):
        fv_raw, vv_raw = frozen[i], v2[i]
        try:
            fv = float(fv_raw) if fv_raw is not None else None
        except (TypeError, ValueError):
            fv = None
        try:
            vv = float(vv_raw) if vv_raw is not None else None
        except (TypeError, ValueError):
            vv = None
        if fv is None or vv is None:
            diff = "缺口/n/a"
        else:
            diff = f"{(vv - fv) / fv * 100:+.1f}%" if fv else "n/a"
        print(f"  {col:<28} {str(fv_raw):>12} {str(vv_raw):>12} {str(diff):>10}")


def main() -> None:
    if not ARG_DB.exists():
        raise SystemExit(f"未找到源 DB: {ARG_DB}")
    print(f"目标 DB: {ARG_DB}")
    print(f"目标表: {V2_TABLE} (临时工作表, 不改动 {FROZEN_TABLE})")

    # 下载 MAGyP 工作簿
    tmp = Path(tempfile.gettempdir()) / "magyp_mercosur_workbook.xlsx"
    _download_magyp(tmp)

    # 提取阿根廷活牛价
    print("[3/4] 解析阿根廷活牛价 (MAGyP 主工作簿)")
    arg_rows = _extract_argentina_comparison(str(tmp))
    if not arg_rows:
        raise SystemExit("阿根廷价格解析为空，终止")
    print(f"      阿根廷行数={len(arg_rows)} 范围 {arg_rows[0]['period']}..{arg_rows[-1]['period']}")

    # 巴西 SP
    br_sp = _load_brazil_sp(str(BRAZIL_DB))

    # 合并
    rows = _build_rows(arg_rows, br_sp)
    print(f"      合并后 v2 行数={len(rows)} 范围 {rows[0]['period']}..{rows[-1]['period']}")

    # 写库
    print(f"[4/4] 写入 {V2_TABLE}")
    conn = sqlite3.connect(str(ARG_DB))
    try:
        conn.execute("PRAGMA foreign_keys=OFF")
        # 重建：先drop确保干净
        conn.execute(f'DROP TABLE IF EXISTS "{V2_TABLE}"')
        _create_v2_table(conn)
        # 补齐 crawled_at
        for r in rows:
            r["crawled_at"] = pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")
        success, errors = _insert_rows(conn, V2_TABLE, rows)
        conn.commit()
        print(f"      插入 success={success} errors={errors}")
    finally:
        conn.close()

    # 校验
    conn = sqlite3.connect(str(ARG_DB))
    try:
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info({V2_TABLE})")]
        n = conn.execute(f"SELECT COUNT(*) FROM {V2_TABLE}").fetchone()[0]
        print("\n[校验] 列名(逐字):", cols)
        print(f"[校验] 行数: {n}")
        print("[校验] 最新 3 条样例行:")
        for r in conn.execute(f'SELECT period,"Argentina","Brasil - SP (San Pablo)" FROM {V2_TABLE} ORDER BY period DESC LIMIT 3'):
            print("       ", r)
        _diff_vs_frozen(conn)
    finally:
        conn.close()

    # 清理临时文件
    try:
        tmp.unlink()
    except Exception:
        pass
    print("\n完成。缺口列: Brasil - MT/MS、Uruguay、Paraguay (源不可达, 见报告)")


if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    main()
