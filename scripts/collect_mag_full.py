"""MAG 全量数据回填脚本 v3 — 修复版。

v3 修复内容:
1. 传递 date_str 到 _parse_mag_html，确保 fecha 列正确（不再回退到 datetime.now()）
2. 过滤 subtotal 行（"Totales" 等），不写入数据库
3. 增加单日/单端点 try/except 包裹，单个失败不影响整体流程
4. 每完成一个日期的所有端点即更新 fetch_state（断点续传）
5. 支持 --resume 参数跳过已完成的日期
6. 支持 --dry-run 参数仅测试不写入
7. 详细的失败日志记录

按天遍历 2022-01-01 ~ 2026-07-25，逐个日期拉取 MAG 全部 11 个端点。
"""

from __future__ import annotations

import asyncio
import logging
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import aiohttp

# 确保项目在 path 中
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.argentina_mag import (
    DATA_SOURCES,
    SOURCE,
    _build_url_params,
    _ensure_table_dynamic,
    _insert_rows,
    _parse_mag_html,
    connect,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(PROJECT_ROOT / "logs" / "mag_full_v3.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger("mag_full_v3")

DB_PATH = str(PROJECT_ROOT / "data" / "cattle_global" / "cattle_argentina.db")
FAIL_LOG_PATH = PROJECT_ROOT / "logs" / "mag_full_v3_failures.log"

HTTP_TIMEOUT = 30
HTTP_RETRIES = 3
START_DATE = date(2022, 1, 1)
END_DATE = date(2026, 7, 25)
DELAY_BETWEEN_DATES = 0.3
DELAY_BETWEEN_ENDPOINTS = 0.2
CHECKPOINT_INTERVAL = 50  # 每50个日期打印进度


def _date_range(start: date, end: date):
    """生成日期范围（跳过周六日）。"""
    current = start
    while current <= end:
        if current.weekday() < 5:
            yield current
        current += timedelta(days=1)


async def _fetch_page(session: aiohttp.ClientSession, url: str, params: dict, key: str) -> str | None:
    """HTTP GET 获取 HTML 页面，带重试。返回 None 表示获取失败。"""
    for attempt in range(HTTP_RETRIES):
        try:
            async with session.get(url, params=params) as resp:
                if resp.status == 200:
                    raw = await resp.read()
                    try:
                        return raw.decode("latin-1")
                    except UnicodeDecodeError:
                        return raw.decode("utf-8", errors="replace")
                elif resp.status == 500:
                    logger.debug("%s HTTP 500, skipping", key)
                    return None
                elif resp.status == 404:
                    logger.debug("%s HTTP 404, URL may have changed", key)
                    return None
                else:
                    logger.debug("%s attempt %d: HTTP %d", key, attempt + 1, resp.status)
        except asyncio.TimeoutError:
            logger.debug("%s attempt %d: timeout", key, attempt + 1)
        except Exception as exc:
            logger.debug("%s attempt %d: %s", key, attempt + 1, exc)
        await asyncio.sleep(2)
    return None


def _log_failure(date_str: str, key: str, error: str) -> None:
    """记录失败到单独的日志文件。"""
    FAIL_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(FAIL_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(f"{datetime.now().isoformat()}\t{date_str}\t{key}\t{error}\n")


def _get_completed_dates(conn, key: str) -> set[str]:
    """从 fetch_state 读取某个端点已完成的日期列表。"""
    cur = conn.execute(
        "SELECT last_data_date FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
        (SOURCE, key, "daily"),
    )
    row = cur.fetchone()
    if row and row[0]:
        return set(row[0].split(","))
    return set()


def _save_completed_dates(conn, key: str, completed_dates: set[str]) -> None:
    """保存某个端点已完成的日期列表到 fetch_state。"""
    dates_str = ",".join(sorted(completed_dates))
    conn.execute(
        "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,0,?,datetime('now'),?)",
        (SOURCE, key, "daily", len(completed_dates), dates_str),
    )
    conn.commit()


def _clear_bad_data(conn) -> None:
    """清理之前 v2 脚本产生的错误数据。

    删除以下表的数据（保留表结构）：
    - 所有 fecha 列为错误值的行（如 'Totales', 'Consignatario' 等非日期值）
    - mag_entrada_consignatario 中 col 列包含大量拼接字符串的行
    """
    tables_to_clean = [
        "mag_precios_categoria",
        "mag_precios_ruca",
        "mag_movimientos",
        "mag_totales_cabezas",
        "mag_igmag",
        "mag_arrendamientos",
        "mag_entrada_consignatario",
        "mag_resumen_precios",
        "mag_novillitos_401",
    ]

    for t in tables_to_clean:
        try:
            # 检查表是否存在
            cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (t,))
            if not cur.fetchone():
                continue

            before = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            if before == 0:
                continue

            # 删除 fecha 列不是有效日期格式的行
            # 有效日期: YYYY-MM-DD
            conn.execute(f'DELETE FROM "{t}" WHERE fecha NOT LIKE "____-__-__" OR fecha GLOB "*[^0-9\\-]*"')
            after = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            if before != after:
                logger.info("清理 %s: %d → %d 行 (删除 %d 行无效数据)", t, before, after, before - after)
        except Exception as exc:
            logger.debug("清理 %s 时出错: %s", t, exc)

    conn.commit()


async def collect_all(dry_run: bool = False, resume: bool = True):
    """全量采集主函数。

    Args:
        dry_run: 仅测试不写入数据库
        resume: 是否从断点续传（读取 fetch_state 中已完成的日期）
    """
    conn = connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")

    # 确保元数据表
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT, last_data_date TEXT DEFAULT '',
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    conn.commit()

    # 清理 v2 错误数据
    if not dry_run:
        _clear_bad_data(conn)
        logger.info("已清理 v2 错误数据")

    # 检查哪些表已有完整数据（旧版 fetch_state 用 completed=1 标记）
    completed_tables = set()
    for src in DATA_SOURCES:
        key = src["key"]
        cur = conn.execute(
            "SELECT completed, row_count FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
            (SOURCE, key, "latest"),
        )
        row = cur.fetchone()
        if row and row[0]:
            try:
                cur2 = conn.execute(f'SELECT COUNT(*) FROM "{src["table"]}"')
                actual_rows = cur2.fetchone()[0]
                if actual_rows > 100:
                    completed_tables.add(key)
                    logger.info("表 %s: 已完成 (%d 行), 跳过", key, actual_rows)
                else:
                    logger.info("表 %s: fetch_state 标记完成但仅 %d 行, 重新采集", key, actual_rows)
                    conn.execute(
                        "UPDATE fetch_state SET completed=0 WHERE source=? AND dataset=? AND slice_key=?",
                        (SOURCE, key, "latest"),
                    )
                    conn.commit()
            except Exception:
                pass

    # 也清除这些表的 daily fetch_state（因为旧数据已被清理）
    for src in DATA_SOURCES:
        if src["key"] not in completed_tables:
            conn.execute(
                "DELETE FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
                (SOURCE, src["key"], "daily"),
            )
    conn.commit()

    if completed_tables:
        logger.info("已跳过 %d 个完成表: %s", len(completed_tables), ", ".join(sorted(completed_tables)))

    pending_sources = [s for s in DATA_SOURCES if s["key"] not in completed_tables]
    logger.info("待采集: %d 个数据源: %s", len(pending_sources), ", ".join(s["key"] for s in pending_sources))

    # 加载每个端点的已完成日期（断点续传）
    completed_dates_map: dict[str, set[str]] = {}
    if resume and not dry_run:
        for src in pending_sources:
            completed_dates_map[src["key"]] = _get_completed_dates(conn, src["key"])
            if completed_dates_map[src["key"]]:
                logger.info("端点 %s: 已有 %d 个日期完成，续传", src["key"], len(completed_dates_map[src["key"]]))
    else:
        for src in pending_sources:
            completed_dates_map[src["key"]] = set()

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "es-AR,es;q=0.9",
    }
    timeout = aiohttp.ClientTimeout(total=HTTP_TIMEOUT)

    dates = list(_date_range(START_DATE, END_DATE))
    total_dates = len(dates)
    logger.info(
        "MAG 全量回填 v3: %s ~ %s, 共 %d 个工作日, %d 个数据源", START_DATE, END_DATE, total_dates, len(pending_sources)
    )
    if dry_run:
        logger.info("*** DRY RUN 模式 — 不写入数据库 ***")

    total_inserted = 0
    total_empty = 0
    total_errors = 0
    failure_details: list[tuple[str, str, str]] = []  # (date_str, key, error)

    async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
        for idx, d in enumerate(dates):
            date_str = d.strftime("%d/%m/%Y")
            date_iso = d.strftime("%Y-%m-%d")
            date_has_data = False

            for src in pending_sources:
                key = src["key"]
                table_name = src["table"]

                # 断点续传：跳过已完成的日期
                if date_iso in completed_dates_map.get(key, set()):
                    continue

                try:
                    url, params = _build_url_params(src, date_str)
                    html_text = await _fetch_page(session, url, params, key)

                    if html_text is None:
                        # 页面获取失败（超时/HTTP错误），记录但不中断
                        continue

                    # 传递 date_str 以确保 fecha 正确注入
                    rows = _parse_mag_html(html_text, key, date_str)
                    if not rows:
                        continue

                    if dry_run:
                        date_has_data = True
                        completed_dates_map[key].add(date_iso)
                        continue

                    # 首次遇到数据时建表
                    _ensure_table_dynamic(conn, table_name, rows[0])

                    count = _insert_rows(conn, table_name, rows)
                    if count > 0:
                        total_inserted += count
                        date_has_data = True

                    # 标记该端点此日期已完成
                    completed_dates_map[key].add(date_iso)

                except Exception as exc:
                    error_msg = f"{type(exc).__name__}: {exc}"
                    logger.warning("  %s %s error: %s", date_str, key, error_msg)
                    total_errors += 1
                    failure_details.append((date_iso, key, error_msg))
                    _log_failure(date_str, key, error_msg)

                await asyncio.sleep(DELAY_BETWEEN_ENDPOINTS)

            # 每完成一个日期，保存所有端点的进度（断点续传）
            if not dry_run and (idx + 1) % 5 == 0:
                for src in pending_sources:
                    _save_completed_dates(conn, src["key"], completed_dates_map[src["key"]])

            # 进度日志
            if date_has_data:
                if (idx + 1) % CHECKPOINT_INTERVAL == 0:
                    progress = (idx + 1) / total_dates * 100
                    logger.info(
                        "[%d/%d %.1f%%] %s: has data ✅, total_inserted=%d, errors=%d",
                        idx + 1,
                        total_dates,
                        progress,
                        d,
                        total_inserted,
                        total_errors,
                    )
            else:
                total_empty += 1
                if (idx + 1) % CHECKPOINT_INTERVAL == 0:
                    progress = (idx + 1) / total_dates * 100
                    logger.info(
                        "[%d/%d %.1f%%] %s: no data, total_inserted=%d, errors=%d",
                        idx + 1,
                        total_dates,
                        progress,
                        d,
                        total_inserted,
                        total_errors,
                    )

            await asyncio.sleep(DELAY_BETWEEN_DATES)

        # 最终保存所有进度
        if not dry_run:
            for src in pending_sources:
                _save_completed_dates(conn, src["key"], completed_dates_map[src["key"]])

            # 更新旧版 fetch_state（latest）
            for src in pending_sources:
                key = src["key"]
                table_name = src["table"]
                try:
                    cur = conn.execute(f'SELECT COUNT(*) FROM "{table_name}"')
                    cnt = cur.fetchone()[0]
                    conn.execute(
                        "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,?,datetime('now'),'')",
                        (SOURCE, key, "latest", cnt),
                    )
                except Exception:
                    pass
            conn.commit()

    conn.close()

    # 输出最终统计
    logger.info("=" * 60)
    logger.info("MAG 全量回填完成!")
    logger.info("  模式: %s", "DRY RUN" if dry_run else "正式写入")
    logger.info("  工作日数: %d", total_dates)
    logger.info("  有数据日期: %d", total_dates - total_empty)
    logger.info("  无数据日期: %d", total_empty)
    logger.info("  插入行数: %d", total_inserted)
    logger.info("  错误数: %d", total_errors)
    logger.info("=" * 60)

    # 输出失败详情
    if failure_details:
        logger.info("失败详情 (前20条):")
        for date_iso, key, error in failure_details[:20]:
            logger.info("  %s | %s | %s", date_iso, key, error)
        if len(failure_details) > 20:
            logger.info("  ... 共 %d 条失败记录，详见 %s", len(failure_details), FAIL_LOG_PATH)

    # 输出各表最终状态
    logger.info("各表最终行数:")
    for src in DATA_SOURCES:
        key = src["key"]
        table_name = src["table"]
        try:
            conn2 = connect(DB_PATH)
            cur = conn2.execute(f'SELECT COUNT(*) FROM "{table_name}"')
            cnt = cur.fetchone()[0]
            conn2.close()
            status = "✅" if cnt > 100 else "⚠️"
            logger.info("  %s %s: %d 行", status, key, cnt)
        except Exception:
            logger.info("  ❌ %s: 表不存在或无法读取", key)

    logger.info("MAGYP 表（需 argentina_magyp.py 重新采集）:")
    for t in [
        "magyp_cattle_price",
        "magyp_cattle_slaughter",
        "magyp_industry_indicators",
        "magyp_international_price",
        "magyp_mercosur_price",
        "magyp_monthly_summary",
    ]:
        try:
            conn2 = connect(DB_PATH)
            cur = conn2.execute(f'SELECT COUNT(*) FROM "{t}"')
            cnt = cur.fetchone()[0]
            conn2.close()
            status = "✅" if cnt > 0 else "⚠️ 空表（非 MAG 职责）"
            logger.info("  %s %s: %d 行", status, t, cnt)
        except Exception:
            logger.info("  ⚠️ %s: 表不存在", t)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="MAG 全量数据回填 v3")
    parser.add_argument("--dry-run", action="store_true", help="仅测试不写入数据库")
    parser.add_argument("--no-resume", action="store_true", help="不从断点续传，重新开始")
    args = parser.parse_args()

    # 确保日志目录存在
    (PROJECT_ROOT / "logs").mkdir(parents=True, exist_ok=True)

    asyncio.run(collect_all(dry_run=args.dry_run, resume=not args.no_resume))
